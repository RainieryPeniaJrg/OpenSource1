"""Owned Docker laboratory. Test dependencies and fault barriers never ship."""
import contextlib,hashlib,json,os,socket,subprocess,sys,time,uuid
from http.client import HTTPConnection
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'.local/parte3/integral-deps')]
import pika,psycopg
from psycopg import sql as q
from parte3 import runtime
from parte3.config import load,private_write,instance_dir

QUEUE='axion.ventas.notificaciones';EXCHANGE='axion.ventas';KEY='venta.realizada.v1'
DATA=ROOT/'.local/parte3/instances';BASE=ROOT/'.local/parte3/recovery-20261117'

def wait(predicate,seconds=40,description='condition'):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        value=predicate()
        if value:return value
        time.sleep(.1)
    raise AssertionError('Timeout: '+description)

def http(port,method,path,data=None,token=None,headers=None):
    h={'Host':'api:8080',**(headers or {})}
    if token:h['Authorization']='Bearer '+token
    if data is not None:
        h['Content-Type']='application/json'
        data=data if isinstance(data,(str,bytes)) else json.dumps(data)
    c=HTTPConnection('127.0.0.1',port,timeout=45)
    try:
        c.request(method,path,data,h);r=c.getresponse();body=r.read()
        return r.status,body,dict(r.getheaders())
    finally:c.close()

class DockerBarrier:
    def __init__(self,lab,mode):
        self.lab=lab;self.folder=lab.out/('proxy-'+uuid.uuid4().hex[:8]);self.folder.mkdir(mode=0o700)
        self.id=runtime.docker(['run','-d','--pull=never','--network','axion-parte3-'+lab.instance+'-backend','--memory','64m','--cpus','0.25','--pids-limit','64','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges:true','--user',str(os.getuid())+':'+str(os.getgid()),'--label','axion.parte3.owner='+lab.instance,'--label','axion.parte3.scope=integral-proxy','--mount','type=bind,src='+str(ROOT/'tests/integral')+',dst=/probe,readonly','--mount','type=bind,src='+str(self.folder)+',dst=/state','sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df','python3','-B','/probe/amqp_proxy_service.py',lab.ip('rabbitmq'),mode]).stdout.decode().strip()
        wait(lambda:(self.folder/'ready.json').exists(),10,'proxy ready')
        x=json.loads(runtime.docker(['inspect',self.id]).stdout)[0]
        self.host=x['NetworkSettings']['Networks']['axion-parte3-'+lab.instance+'-backend']['IPAddress'];self.port=json.loads((self.folder/'ready.json').read_text())['port']
    @property
    def records(self):return json.loads((self.folder/'frames.json').read_text())['records'] if (self.folder/'frames.json').exists() else []
    def held(self):return (self.folder/'frames.json').exists() and json.loads((self.folder/'frames.json').read_text())['held']
    def close(self):
        x=json.loads(runtime.docker(['inspect',self.id]).stdout)[0];assert x['Config']['Labels']['axion.parte3.owner']==self.lab.instance
        runtime.docker(['stop','-t','1',self.id]);p=runtime.docker(['logs',self.id],check=False);(self.folder/'proxy.log').write_bytes(p.stdout+p.stderr)
    def __enter__(self):return self
    def __exit__(self,*args):self.close()

class Lab:
    def __init__(self,instance=None):
        os.umask(0o077);self.instance=instance or 'it-'+uuid.uuid4().hex[:12]
        if not self.instance.startswith(('it-','ug-')):raise ValueError('owned integral instance required')
        self.out=BASE/(self.instance+'-'+str(time.time_ns()));self.out.mkdir(mode=0o700)
        self.events=[];self.tokens={};self.c=None
    def cli(self,action,*args):
        cmd=[sys.executable,str(ROOT/'scripts/axion.py'),action,'--instance',self.instance,'--data-dir',str(DATA),*args]
        env=dict(os.environ);env.pop('PYTHONPATH',None)
        p=subprocess.run(cmd,cwd=ROOT,env=env,capture_output=True)
        log=self.out/(action+'-'+str(time.time_ns())+'.log');log.write_bytes(p.stdout+p.stderr)
        assert p.returncode==0,f'{action} failed, private log {log}'
        return json.loads(p.stdout)
    def start(self):
        # Separate free ports per lab avoid racing a prior lab's fixed-port teardown.
        # Preflight still rechecks both and refuses any intervening foreign owner.
        with socket.socket() as web, socket.socket() as api:
            web.bind(('127.0.0.1',0));api.bind(('127.0.0.1',0))
            webport=web.getsockname()[1];apiport=api.getsockname()[1]
        self.cli('up','--profile','demo','--source','build','--web-port',str(webport),'--api-port',str(apiport),'--builder',os.environ.get('AXION_BUILDER','axion-parte3-owned-build-20261117'))
        self.c=load(DATA,self.instance);self.root=instance_dir(DATA,self.instance)
        self.refresh();self.record('ready',images={k:v['Image'] for k,v in self.infos.items()})
        return self
    def refresh(self):
        self.infos={x['Config']['Labels']['com.docker.compose.service']:x for x in runtime.container_infos(self.instance)}
    def info(self,s):
        x=json.loads(runtime.docker(['inspect',self.infos[s]['Id']]).stdout)[0]
        assert runtime.owned_container(x,self.instance)
        assert x['Config']['Labels']['com.docker.compose.service']==s
        return x
    def ip(self,s):
        x=self.info(s);return x['NetworkSettings']['Networks']['axion-parte3-'+self.instance+'-backend']['IPAddress']
    def record(self,name,**data):
        self.events.append(dict(name=name,monotonic=time.monotonic(),**data))
        private_write(self.out/'events.json',json.dumps(self.events,indent=2,default=str))
    def control(self,action,*services):
        for s in services:self.info(s)
        runtime.compose(self.c,DATA,[action,*services]);self.refresh()
    def kill(self,s):
        before=self.info(s);assert before['State']['Running'] and before['State']['Pid']>0
        assert before['HostConfig']['Memory']>0 and before['HostConfig']['PidsLimit']>0
        # Disable restart ONLY on this exact owned lab container before intentional SIGKILL.
        runtime.docker(['update','--restart=no',before['Id']]);check=self.info(s)
        assert check['State']['Pid']==before['State']['Pid'] and check['State']['StartedAt']==before['State']['StartedAt']
        runtime.docker(['kill','--signal=KILL',before['Id']]);after=self.info(s)
        assert not after['State']['Running'] and after['State']['ExitCode']==137
        self.record('SIGKILL',service=s,id=before['Id'],pid=before['State']['Pid'],birth=before['State']['StartedAt'],exit_code=after['State']['ExitCode'],image=before['Image'])
    def restart_same(self,s):
        old=self.info(s)
        if old['State']['Running']:runtime.docker(['restart',old['Id']]);self.refresh()
        else:self.control('start',s)
        new=self.info(s)
        assert new['Id']==old['Id'] and new['Image']==old['Image']
        if s=='api':
            def ready():
                try:return http(self.c['api_port'],'GET','/health/ready')[0]==200
                except OSError:return False
            wait(ready,30,'API restart ready')
    def connect(self,role='owner',db='axion_app'):
        user='axion_'+role;key='database' if role=='owner' else role
        return psycopg.connect(host=self.ip('postgres'),dbname=db,user=user,password=self.c['secrets'][key],autocommit=True,connect_timeout=3,options='-c statement_timeout=15000',application_name='integral-verifier-'+self.instance)
    def sql(self,query,params=None,role='owner',db='axion_app'):
        with self.connect(role,db) as c:
            cur=c.execute(query,params);return cur.fetchall() if cur.description else []
    def scalar(self,query,params=None,**kw):return self.sql(query,params,**kw)[0][0]
    def snapshot(self,integration=False):
        with self.connect() as c:
            names=[r[0] for r in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")]
            records={}
            for t in names:
                if t.startswith(('Bootstrap','__')) or not integration and t.startswith(('Integration','VentaIdempotency','Notificaciones')):continue
                text=c.execute(q.SQL("SELECT coalesce(jsonb_agg(to_jsonb(t) ORDER BY to_jsonb(t)::text)::text,'[]') FROM {} t").format(q.Identifier(t))).fetchone()[0]
                records[t]={'count':len(json.loads(text)),'sha256':hashlib.sha256(text.encode()).hexdigest()}
            return records
    def auth(self,user='admin'):
        if user not in self.tokens:
            s,b,_=http(self.c['api_port'],'POST','/api/auth/login',{'userNameOrEmail':user,'password':self.c['secrets']['seed']});assert s==200,(s,b)
            self.tokens[user]=json.loads(b)['accessToken']
        return self.tokens[user]
    def api(self,method,path,data=None,user='admin',headers=None):return http(self.c['api_port'],method,path,data,self.auth(user) if user else None,headers)
    def json(self,method,path,data=None,**kw):
        s,b,_=self.api(method,path,data,**kw);assert 200<=s<300,(s,b[:500]);return json.loads(b) if b else None
    def request(self,quantity=1,client=None,product=None,**extra):
        return dict(clienteId=client or 'c6fef6a8-22d0-4ad0-8a62-c1633f73a3aa',lineas=[dict(productoId=product or self.product['id'],cantidad=quantity)],**extra)
    def masters(self):
        clients=self.json('GET','/api/socios-negocio?tamanoPagina=100')['items']
        products=self.json('GET','/api/productos?pageSize=100')['items']
        self.client=clients[0];self.product=next(p for p in products if p['precioVenta']>0 and p['existencia']>0 and not p['bloqueado'])
    def sale(self,quantity=1,key=None,request=None,user='admin'):
        body=request or dict(clienteId=self.client['id'],lineas=[dict(productoId=self.product['id'],cantidad=quantity)])
        s,b,h=self.api('POST','/api/ventas',body,user=user,headers={'Idempotency-Key':key or 'it-'+uuid.uuid4().hex})
        assert s==201,(s,b[:800]);return json.loads(b),(s,b,h.get('Location') or h.get('location'))
    def effect(self,event,count=1):return self.scalar('SELECT count(*) FROM "NotificacionesVenta" WHERE "EventId"=%s',(event,))==count
    def wait_effect(self,event):wait(lambda:self.effect(event),75,'durable effect '+event)
    @contextlib.contextmanager
    def amqp(self,user='consumer',vhost='axion'):
        conn=pika.BlockingConnection(pika.ConnectionParameters(self.ip('rabbitmq'),5672,vhost,pika.PlainCredentials(user,self.c['secrets']['rabbit']),heartbeat=30,socket_timeout=3,stack_timeout=5,blocked_connection_timeout=5))
        try:yield conn.channel()
        finally:
            if conn.is_open:conn.close()
    def publish(self,body,event=None,headers=None):
        raw=body if isinstance(body,bytes) else json.dumps(body).encode()
        with self.amqp() as ch:
            ch.confirm_delivery();ch.basic_publish(EXCHANGE,KEY,raw,pika.BasicProperties(content_type='application/json',delivery_mode=2,message_id=event,headers=headers),mandatory=True)
    def depth(self):
        with self.amqp() as ch:return ch.queue_declare(QUEUE,passive=True).method.message_count
    def queues(self):
        raw=runtime.docker(['exec',self.info('rabbitmq')['Id'],'rabbitmqctl','-q','--formatter','json','list_queues','-p','axion','name','messages_ready','messages_unacknowledged','consumers','arguments']).stdout
        return {x['name']:x for x in json.loads(raw)}
    @contextlib.contextmanager
    def barrier(self,table,timing,event,condition=None):
        lockkey=int(uuid.uuid4().hex[:7],16);lock=self.connect();lock.execute('SELECT pg_advisory_lock(105,%s)',(lockkey,))
        name='lab_'+uuid.uuid4().hex[:12]
        cond=condition or ('NEW."Id"' if table=='IntegrationOutbox' else 'NEW."EventId"')+"='"+event+"'::uuid"
        self.sql(f'''CREATE FUNCTION {name}() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF {cond} THEN PERFORM pg_advisory_xact_lock(105,{lockkey}); END IF; RETURN NEW; END $$; CREATE TRIGGER {name} BEFORE {timing} ON "{table}" FOR EACH ROW EXECUTE FUNCTION {name}();''')
        try:
            def blocked():return self.scalar("SELECT count(*) FROM pg_locks WHERE locktype='advisory' AND classid=105 AND objid=%s AND NOT granted",(lockkey,))>0
            def abort_waiters():
                rows=self.sql("SELECT a.pid,a.usename FROM pg_stat_activity a JOIN pg_locks l ON l.pid=a.pid WHERE l.locktype='advisory' AND l.classid=105 AND l.objid=%s AND NOT l.granted AND a.datname='axion_app'",(lockkey,))
                assert rows,'exact blocked backend required'
                for pid,user in rows:
                    assert user in ('axion_api','axion_relay','axion_consumer')
                    self.scalar('SELECT pg_terminate_backend(%s)',(pid,))
                self.record('orphan_lab_db_backend_aborted_before_barrier_release',backends=[r[0] for r in rows])
            blocked.abort=abort_waiters
            yield blocked
        finally:
            lock.close();self.sql(f'DROP TRIGGER {name} ON "{table}"; DROP FUNCTION {name}();')
    def close(self):
        if self.c:
            for s in ('api','relay','consumer','web','postgres','rabbitmq'):
                try:
                    p=runtime.docker(['logs',self.info(s)['Id']],check=False);(self.out/(s+'.log')).write_bytes(p.stdout+p.stderr)
                except Exception:pass
            runtime.stop(self.c,DATA)
        self.record('closed_data_retained')
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
