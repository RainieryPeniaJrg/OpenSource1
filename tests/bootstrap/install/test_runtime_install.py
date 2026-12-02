"""Opt-in actual Compose acceptance. Every resource belongs to a newly created lab."""
import copy,hashlib,json,os
from pathlib import Path
import socket,subprocess,sys,time,unittest
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts'))
from parte3 import runtime
from parte3.config import load,ConfigError,instance_dir
from parte3.tailnet import request

class RuntimeInstallTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.instance='rt-'+format(time.time_ns(),'x');cls.data=ROOT/'.local/parte3/instances'
        cls.out=ROOT/'.local/parte3/recovery-20261117'/cls.instance;cls.out.mkdir(mode=0o700)
        cls.cli('doctor');cls.cli('up','--profile','demo','--source','build','--builder',os.environ['AXION_BUILDER'])
        cls.config=load(cls.data,cls.instance)
    @classmethod
    def cli(cls,action,*args,instance=None):
        cmd=[sys.executable,str(ROOT/'scripts/axion.py'),action,'--instance',instance or cls.instance,'--data-dir',str(cls.data),*args]
        p=subprocess.run(cmd,env=runtime.clean_environment(),capture_output=True,text=True)
        target=cls.out/(action+'-'+str(time.time_ns())+'.log');target.write_text(p.stdout+p.stderr);target.chmod(0o600)
        if p.returncode:raise AssertionError('CLI '+action+' failed; private log '+str(target))
        return json.loads(p.stdout)
    def snapshot(self,c=None):
        c=c or self.config;result={}
        for db in ('axion_app','axion_identity'):
            tables=runtime.sql(c,self.data,db,"SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename;").splitlines()
            for table in tables:
                if table.startswith(('Bootstrap','Integration','Notificaciones')):continue
                quoted='"'+table.replace('"','""')+'"'
                result[db+'/'+table]=runtime.sql(c,self.data,db,f"SELECT count(*)::text||':'||md5(coalesce(jsonb_agg(to_jsonb(t) ORDER BY to_jsonb(t)::text)::text,'')) FROM {quoted} t;").strip()
        return result
    def sale(self):
        c=self.config;url='http://127.0.0.1:'+str(c['api_port']);host='api:8080'
        auth=json.loads(request(url+'/api/auth/login',data=json.dumps({'userNameOrEmail':'admin','password':c['secrets']['seed']}).encode(),host=host))
        token=auth['accessToken']
        products=json.loads(request(url+'/api/productos?pageSize=100',token=token,host=host))['items']
        clients=json.loads(request(url+'/api/socios-negocio?tamanoPagina=100',token=token,host=host))['items']
        product=next(p for p in products if p['precioVenta']>0 and p['existencia']>0 and not p['bloqueado'])
        return json.loads(request(url+'/api/ventas',data=json.dumps({'clienteId':clients[0]['id'],'lineas':[{'productoId':product['id'],'cantidad':1}]}).encode(),token=token,host=host,headers={'Idempotency-Key':'runtime-'+str(time.time_ns())}))
    def wait_effect(self,event,c=None):
        c=c or self.config;deadline=time.monotonic()+75
        while time.monotonic()<deadline:
            count=runtime.sql(c,self.data,'axion_app',f'''SELECT count(*) FROM "NotificacionesVenta" WHERE "EventId"='{event}';''').strip()
            if count=='1':return
            time.sleep(1)
        self.fail('No durable consumer effect within bound for '+event)
    def smoke(self,c):
        output=self.out/('browser-'+c['instance'])
        cmd=['systemd-run','--user','--quiet','--wait','--pipe','-p','MemoryHigh=1400M','-p','MemoryMax=2200M','-p','CPUQuota=120%','-p','TasksMax=256','-p','WorkingDirectory='+str(ROOT),'node',str(ROOT/'tests/e2e/parte3-local-runtime-smoke.mjs'),str(instance_dir(self.data,c['instance'])/'instance.json'),str(output)]
        p=subprocess.run(cmd,capture_output=True,text=True,env=runtime.clean_environment());(self.out/('browser-'+c['instance']+'.log')).write_text(p.stdout+p.stderr)
        self.assertEqual(0,p.returncode,'Real browser login failed; inspect private log')
    def test_01_fresh_tcp_two_db_schema_profile_and_real_web(self):
        self.assertEqual('ready',self.cli('verify')['status'])
        for db in ('axion_app','axion_identity'):
            self.assertEqual('127.0.0.1',runtime.sql(self.config,self.data,db,'SELECT inet_client_addr();').strip())
            self.assertGreater(int(runtime.sql(self.config,self.data,db,'SELECT count(*) FROM "__EFMigrationsHistory";').strip()),0)
        self.smoke(self.config)
        self.assertTrue(any((instance_dir(self.data,self.instance)/'storage/keys').glob('*.xml')))
    def test_02_repeat_seed_warm_start_no_duplicates_or_credentials_rotation(self):
        before=self.snapshot();path=instance_dir(self.data,self.instance)/'instance.json';digest=hashlib.sha256(path.read_bytes()).hexdigest()
        self.cli('seed','--profile','demo');self.cli('up','--profile','demo','--source','build','--builder',os.environ['AXION_BUILDER'])
        self.assertEqual(before,self.snapshot());self.assertEqual(digest,hashlib.sha256(path.read_bytes()).hexdigest())
    def test_03_incompatible_password_refused_before_mutation(self):
        before=self.snapshot();ids=[x['Id'] for x in runtime.container_infos(self.instance)]
        c=copy.deepcopy(self.config);c['secrets']['database']='Different-Strong-Password9!xx'
        with self.assertRaises(ConfigError):runtime.up(c,self.data,'build',os.environ['AXION_BUILDER'])
        self.assertEqual(ids,[x['Id'] for x in runtime.container_infos(self.instance)]);self.assertEqual(before,self.snapshot())
    def test_04_owned_reboot_keeps_data_volumes_and_credentials(self):
        before=self.snapshot();ids=[x['Id'] for x in runtime.container_infos(self.instance)]
        self.cli('stop');self.cli('stop');self.cli('up','--profile','demo','--source','build','--builder',os.environ['AXION_BUILDER'])
        self.assertEqual(before,self.snapshot());self.assertEqual(ids,[x['Id'] for x in runtime.container_infos(self.instance)])
        self.assertEqual('verified',self.cli('verify')['login'])
    def test_05_broker_down_sale_then_actual_reconnection_unique_effect(self):
        runtime.compose(self.config,self.data,['stop','rabbitmq'])
        try:
            url='http://127.0.0.1:'+str(self.config['api_port'])
            self.assertEqual(b'Healthy',request(url+'/health/ready',host='api:8080'))
            self.assertEqual('degraded',runtime.status(self.config,self.data)['status'])
            sale=self.sale();event=sale['eventoId']
            self.assertEqual('0',runtime.sql(self.config,self.data,'axion_app',f'''SELECT count(*) FROM "NotificacionesVenta" WHERE "EventId"='{event}';''').strip())
        finally:runtime.compose(self.config,self.data,['start','--wait','rabbitmq'])
        self.wait_effect(event)
        self.assertEqual('1',runtime.sql(self.config,self.data,'axion_app',f'''SELECT count(*) FROM "IntegrationInbox" WHERE "EventId"='{event}';''').strip())
    def test_06_restricted_workers_and_private_db_broker(self):
        rows=runtime.sql(self.config,self.data,'axion_app',"SELECT rolname||':'||rolsuper::text||':'||rolcreatedb::text||':'||rolcreaterole::text FROM pg_roles WHERE rolname IN ('axion_api','axion_relay','axion_consumer') ORDER BY rolname;")
        self.assertEqual(3,len(rows.splitlines()));self.assertTrue(all(x.endswith(':false:false:false') for x in rows.splitlines()))
        self.assertEqual('f|f',runtime.sql(self.config,self.data,'axion_app',"SELECT has_table_privilege('axion_consumer','\"Productos\"','UPDATE'),has_table_privilege('axion_relay','\"Productos\"','UPDATE');").strip())
        self.assertEqual('f',runtime.sql(self.config,self.data,'axion_app',"SELECT has_database_privilege('axion_consumer','axion_identity','CONNECT');").strip())
        for x in runtime.container_infos(self.instance):
            service=x['Config']['Labels']['com.docker.compose.service']
            if service in ('postgres','rabbitmq','relay','consumer'):self.assertFalse(any(x.get('NetworkSettings',{}).get('Ports',{}).values()))
            self.assertGreater(x['HostConfig']['Memory'],0);self.assertGreater(x['HostConfig']['NanoCpus'],0);self.assertGreater(x['HostConfig']['PidsLimit'],0)
        broker=runtime.compose(self.config,self.data,['ps','-q','rabbitmq']).stdout.decode().strip()
        permissions=runtime.docker(['exec',broker,'rabbitmqctl','-q','list_user_permissions','consumer']).stdout.decode()
        self.assertIn('axion',permissions);self.assertNotIn('\n/\t',permissions)
    def test_07_encrypted_backup_actual_new_restore_pending_message_login_data(self):
        root=instance_dir(self.data,self.instance);sentinel=root/'storage/uploads/backup-sentinel.txt';sentinel.write_bytes(b'owned synthetic upload backup sentinel')
        self.smoke(self.config)
        runtime.compose(self.config,self.data,['stop','consumer'])
        sale=self.sale();event=sale['eventoId'];deadline=time.monotonic()+40
        while time.monotonic()<deadline:
            state=runtime.sql(self.config,self.data,'axion_app',f'''SELECT CASE WHEN "PublishedAtUtc" IS NOT NULL THEN 'published' ELSE 'pending' END FROM "IntegrationOutbox" WHERE "Id"='{event}';''').strip()
            if state=='published':break
            time.sleep(1)
        self.assertEqual('published',state)
        before=self.snapshot();saved=self.cli('backup');self.assertFalse(saved['restoreTested']);self.assertTrue(Path(saved['archive']).exists())
        # Consumer was stopped before backup and must remain stopped until we explicitly resume it.
        target='rs-'+format(time.time_ns(),'x')
        result=self.cli('backup','--restore-to',target,'--archive',saved['archive'])
        self.assertTrue(result['restoreTested']);restored=load(self.data,target)
        self.assertIsNone(restored['tailnet']);self.assertEqual(before,self.snapshot(restored));self.wait_effect(event,restored)
        self.assertEqual(sentinel.read_bytes(),(instance_dir(self.data,target)/'storage/uploads/backup-sentinel.txt').read_bytes())
        self.smoke(restored)
        denied=subprocess.run([sys.executable,str(ROOT/'scripts/axion.py'),'backup','--instance',self.instance,'--restore-to',target,'--archive',saved['archive']],capture_output=True,env=runtime.clean_environment())
        self.assertNotEqual(0,denied.returncode)
        self.cli('stop',instance=target);runtime.compose(self.config,self.data,['start','--wait','consumer']);self.wait_effect(event)
    @classmethod
    def tearDownClass(cls):
        if hasattr(cls,'config'):cls.cli('stop')
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
