#!/usr/bin/env python3
"""Serial private install and separately admitted T6 journey/regression campaigns."""
import argparse,fcntl,hashlib,importlib.util,json,os,sys,time,unittest
from pathlib import Path
from parte3 import runtime
from parte3.config import ConfigError,private_write
from parte3.installation_provenance_v2 import capture_binding_v2

def validate_lab(path):
    from parte3.runtime_v2 import _owned
    from parte3.release_v2 import validate_lock,ROLES,context_files_v2
    from parte3 import ingress_v2
    from parte3.installation_provenance_v2 import input_paths_v2
    try:
        path=_owned(Path(path).absolute());lab=json.loads(path.read_text())
        if lab['schemaVersion']!=2 or lab['phase']!='install' or lab['owner']!=os.environ.get('AXION_LAB_OWNER') or lab['runId']!=os.environ.get('AXION_RUN_ID'):raise ValueError()
        workspace=_owned(Path(lab['workspace']),True)
        if workspace not in path.parents or not workspace.is_relative_to(runtime.ROOT/'.local/parte3/ampliacion-r1/T5'):raise ValueError()
        for key in ('dataDir','legacyWorkspace'):
            p=_owned(Path(lab[key]),True)
            if workspace not in p.parents:raise ValueError()
        if len(set(lab['instances'].values()))!=6:raise ValueError()
        from parte3.config import validate_instance
        for name in lab['instances'].values():
            validate_instance(name)
            if not name.startswith(lab['owner']+'-') or (Path(lab['dataDir'])/name).exists():raise ValueError()
            runtime.preflight(name,[],fresh=True)
        source=lab['sourceManifest'];sourcepath=_owned(Path(source['path']))
        if workspace not in sourcepath.parents or hashlib.sha256(sourcepath.read_bytes()).hexdigest()!=source['sha256']:raise ValueError()
        records=json.loads(sourcepath.read_text())['files'];paths=input_paths_v2(runtime.ROOT)
        if set(records)!=set(paths) or any(records[n]['sha256']!=hashlib.sha256((runtime.ROOT/n).read_bytes()).hexdigest() for n in paths):raise ValueError()
        for key in ('releaseLock','registryLock','applicationContext'):
            handle=_owned(Path(lab[key]))
            if workspace not in handle.parents:raise ValueError()
        selected=validate_lock(json.loads(Path(lab['releaseLock']).read_text()))
        registry_lock=validate_lock(json.loads(Path(lab['registryLock']).read_text()))
        if hashlib.sha256(Path(lab['registryLock']).read_bytes()).hexdigest()!=lab['registryLockSha256'] or any(registry_lock[k]!=selected[k] for k in ('releaseId','sourceManifestSha256','platform')):raise ValueError()
        for role,e in registry_lock['images'].items():
            if e['localImageId']!=selected['images'][role]['localImageId'] or e['repository']!=f'127.0.0.1:{lab["registry"]["port"]}/{lab["owner"]}/{role}' or e['registryDigest'] is None:raise ValueError()
        legacy=Path(lab['legacyWorkspace'])
        for name in ('scripts/axion.py',*[str(p.relative_to(runtime.ROOT)) for p in (runtime.ROOT/'scripts/parte3').glob('*.py')]):
            if _owned(legacy/name).read_bytes()!=(runtime.ROOT/name).read_bytes():raise ValueError()
        five=json.loads(_owned(legacy/'deploy/parte3/images.lock.json').read_text())
        if five!={**registry_lock,'schemaVersion':1,'images':{k:v for k,v in registry_lock['images'].items() if k!='cliente'}}:raise ValueError()
        if _owned(legacy/'docker-compose.parte3.yml').read_bytes()!=(runtime.ROOT/'docker-compose.parte3.yml').read_bytes():raise ValueError()
        if lab['imageIds']!={s:selected['images'][s]['localImageId'] for s in ROLES}:raise ValueError()
        if lab['selection']!={'lockSha256':hashlib.sha256(Path(lab['releaseLock']).read_bytes()).hexdigest(),'enabled':True,'activeRoles':list(ROLES),'imageIds':lab['imageIds']}:raise ValueError()
        context=json.loads(_owned(Path(lab['applicationContext'])).read_text())
        current={str(p.relative_to(runtime.ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in context_files_v2(runtime.ROOT)}
        if current!=context['files'] or len(current)!=968 or selected['sourceManifestSha256']!=context['sourceManifestSha256']:raise ValueError()
        for role,identity in lab['imageIds'].items():
            image=json.loads(runtime.docker(['image','inspect',identity]).stdout)[0]
            if image['Id']!=identity or image['Os']!='linux' or image['Architecture']!='amd64':raise ValueError()
        for tls in ('tls','restoreTls'):
            for key in ('tlsCertFile','tlsKeyFile','tlsCaFile'):
                if workspace not in Path(lab[tls][key]).parents:raise ValueError()
            ingress_v2.validate_tls(lab[tls])
        registry=json.loads(runtime.docker(['inspect',lab['registry']['id']]).stdout)[0]
        if registry['Id']!=lab['registry']['id'] or not registry['State']['Running']:raise ValueError()
        labels=registry['Config']['Labels'];limits=registry['HostConfig']
        if labels.get('axion.t5.owner')!=lab['owner'] or labels.get('axion.t5.run')!=lab['runId'] or not all(limits[k]>0 for k in ('Memory','NanoCpus','PidsLimit')):raise ValueError()
        if any(b['HostIp']!='127.0.0.1' for bindings in registry['NetworkSettings']['Ports'].values() for b in bindings or []):raise ValueError()
        return lab
    except (OSError,KeyError,ValueError,TypeError,AttributeError):raise ConfigError('Incomplete/foreign/changed lab source, images, selection or ownership; no campaign effects.') from None

def numeric_terms(price,stock):
    from decimal import Decimal
    if any(not isinstance(x,Decimal) or not x.is_finite() or x<0 for x in (price,stock)):
        raise ConfigError('Owned finite nonnegative Decimal state required; no float conversion.')
    return {'productoPrecioVentaInvariant':format(price,'f'),'productoExistenciaMinimaInvariant':format(stock,'f')}

def journey_output_path(output,workspace):
    from parte3.runtime_v2 import _owned
    path=Path(output).absolute();workspace=_owned(Path(workspace),True)
    if workspace not in path.parents or path.exists() or path.is_symlink():raise ConfigError('Create-once private workspace output required')
    _owned(path.parent,True)
    if not path.resolve().is_relative_to(workspace.resolve()):raise ConfigError('Output escape rejected')
    return path

def playwright_cookie(cookie):
    attributes={key.casefold():value for key,value in cookie._rest.items()}
    same_site={'lax':'Lax','strict':'Strict','none':'None'}[str(attributes.get('samesite','Lax')).casefold()]
    return {'name':cookie.name,'value':cookie.value,'domain':'localhost' if cookie.domain=='localhost.local' and not cookie.domain_specified else cookie.domain,'path':cookie.path,'expires':cookie.expires or -1,'httpOnly':'httponly' in attributes,'secure':cookie.secure,'sameSite':same_site}

def retained_bootstrap_command(config,data_dir,mode,name):
    root=Path(data_dir)/config['instance']
    return ['compose','--env-file',str(root/'compose.env'),'-p','axion-parte3-'+config['instance'],'-f',str(root/'compose.json'),'run','--no-deps','--name',name,'bootstrap',mode,config['profile']]

def authorize_ephemeral_pg(meta,run,authorized_after_ns,preexisting):
    import re
    try:
        if not re.fullmatch('[a-f0-9]{64}',meta['id']) or meta['id'] in preexisting or type(meta['createdNs']) is not int or meta['createdNs']<=authorized_after_ns:raise ValueError()
        labels=meta['labels']
        if labels.get('axion-parte3')!='true' or labels.get('axion-parte3.run')!=run:raise ValueError()
        original=meta['name']=='/opensource1-tests-postgres'
        parte3=re.fullmatch('/axion-parte3-tests-[a-f0-9]{32}',meta['name']) and labels.get('axion-parte3.scope')=='postgres-tests'
        if not original and not parte3:raise ValueError()
        if not 0<meta['memory']<=1024**3 or not 0<meta['nanoCpus']<=1000000000 or not 0<meta['pids']<=128:raise ValueError()
        if meta['tmpfs']!={'/var/lib/postgresql/data':'rw,size=192m' if original else 'rw,size=384m'} or any(m['Type']!='tmpfs' for m in meta['mounts']):raise ValueError()
        if set(meta['ports'])-{'5432/tcp'} or any(p['HostIp'] not in ('127.0.0.1','::1') for bindings in meta['ports'].values() for p in bindings or []):raise ValueError()
        return True
    except (KeyError,TypeError,ValueError):raise ConfigError('Post-grant exact PostgreSQL lifecycle admission rejected') from None

def private_json(path):
    from parte3.runtime_v2 import _owned
    return json.loads(_owned(Path(path).absolute()).read_text())

def create_private_artifact(path,content):
    """Create-once private support producer; the native _owned guard is unchanged."""
    from parte3.runtime_v2 import _owned
    path=Path(path);_owned(path.parent,True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(content)
    _owned(path)
    return path

def expiry_minutes(lab):
    value=lab.get('absoluteExpiryMinutes')
    if value is not None and (type(value) is not int or value!=1):raise ConfigError('Only isolated one-minute fixture expiry is admitted')
    return value

def validate_journey_input(path):
    """New fixture admission, never reinterpret the install cases ARRAY as browser state."""
    from parte3.runtime_v2 import _owned
    from parte3.release_v2 import validate_lock,context_files_v2
    from parte3.installation_provenance_v2 import input_paths_v2
    import re
    try:
        lab=private_json(path);w=_owned(Path(lab['workspace']),True)
        if not w.is_relative_to(runtime.ROOT/'.local/parte3/ampliacion-r1/T5/t6-journey-r1') or w.name!=os.environ.get('HERMES_SESSION_ID'):raise ValueError()
        if lab['phase']!='journey-input' or lab['owner']!=os.environ.get('AXION_LAB_OWNER') or lab['runId']!=os.environ.get('AXION_RUN_ID'):raise ValueError()
        if not re.fullmatch(r't_[a-f0-9]{8}',lab['owner']) or not re.fullmatch(r'\d+',lab['runId']):raise ValueError()
        for key in ('sourceManifest','upstreamInstall'):
            ref=lab[key];p=_owned(Path(ref['path']))
            if hashlib.sha256(p.read_bytes()).hexdigest()!=ref['sha256']:raise ValueError()
        source=private_json(lab['sourceManifest']['path'])['files'];paths=input_paths_v2(runtime.ROOT)
        if set(source)!=set(paths) or any(source[n]['sha256']!=hashlib.sha256((runtime.ROOT/n).read_bytes()).hexdigest() for n in paths):raise ValueError()
        upstream=private_json(lab['upstreamInstall']['path'])
        if upstream['phase']!='install' or not isinstance(upstream['cases'],list) or len(upstream['cases'])!=7 or any(x['outcome']!='passed' for x in upstream['cases']):raise ValueError()
        selected=validate_lock(private_json(lab['releaseLock']))
        context=private_json(lab['applicationContext']);current={str(p.relative_to(runtime.ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in context_files_v2(runtime.ROOT)}
        if context['files']!=current or selected['sourceManifestSha256']!=context['sourceManifestSha256']:raise ValueError()
        actual_ids={k:v['localImageId'] for k,v in selected['images'].items()}
        if 'currentReleaseProof' in lab:
            ref=lab['currentReleaseProof'];proof=private_json(ref['path'])
            if w not in Path(ref['path']).parents or hashlib.sha256(Path(ref['path']).read_bytes()).hexdigest()!=ref['sha256']:raise ValueError()
            if proof['applicationContextSha256']!=hashlib.sha256(Path(lab['applicationContext']).read_bytes()).hexdigest() or proof['imageIds']!=actual_ids or set(proof['builds'])!=set(actual_ids):raise ValueError()
            for role,build in proof['builds'].items():
                if build['exit']!=0 or build['contextManifestSha256']!=selected['sourceManifestSha256'] or build['imageId']!=actual_ids[role]:raise ValueError()
        elif actual_ids!=upstream['imageIds']:raise ValueError()
        for entry in selected['images'].values():
            image=json.loads(runtime.docker(['image','inspect',entry['localImageId']]).stdout)[0]
            if image['Id']!=entry['localImageId'] or image['Os']!='linux' or image['Architecture']!='amd64':raise ValueError()
        for handle in [lab['releaseLock'],lab['applicationContext'],lab['sourceManifest']['path'],*[lab['tls'][k] for k in ('tlsCertFile','tlsKeyFile','tlsCaFile')]]:
            if w not in Path(handle).parents:raise ValueError()
        if 'browserHome' in lab:
            home=_owned(Path(lab['browserHome']),True)
            if w not in home.parents:raise ValueError()
        expiry_minutes(lab)
        if 'certificateNegative' in lab:
            negative=lab['certificateNegative']
            if negative['loopbackPort']!=19443:raise ValueError()
            for key in ('keyHandle','certHandle'):
                if w not in _owned(Path(negative[key])).parents:raise ValueError()
            runtime.check_ports([19443])
        return lab
    except (OSError,KeyError,TypeError,ValueError,AttributeError):raise ConfigError('New journey source/private/current-image admission rejected; no fixture effects.') from None

class JourneyFixture:
    """Owned test fixture, NOT an installer upgrade/recovery or a forged T5 receipt."""
    def __init__(self,lab,out):
        self.lab=lab;self.out=out;self.commands=[];self.c=None;self.tokens={}
        self.data=Path(lab['workspace'])/'instances';self.data.mkdir(mode=0o700,exist_ok=True)
    def command(self,args,cwd=None,env=None,timeout=480):
        import subprocess
        raw=self.out/('command-'+str(time.time_ns())+'.log');start=time.time_ns()
        with raw.open('xb') as stream:
            try:p=subprocess.run(args,cwd=cwd or runtime.ROOT,env=env or os.environ,stdout=stream,stderr=stream,timeout=timeout);code=p.returncode
            except subprocess.TimeoutExpired:code=124
        raw.chmod(0o600);row={'argv':list(map(str,args)),'cwd':str(cwd or runtime.ROOT),'exit':code,'raw':str(raw),'start':start,'end':time.time_ns()};self.commands.append(row);runtime.write_json(self.out/'commands.json',self.commands)
        return row
    def checkpoint(self,stage,**safe):
        events=getattr(self,'events',[]);events.append({'sequence':len(events),'epoch':time.time_ns(),'stage':stage,**safe});self.events=events
        runtime.write_json(self.out/'stepwise-evidence.json',events)
    def retained_bootstrap(self,mode):
        name=self.c['instance']+'-boot-'+mode
        args=retained_bootstrap_command(self.c,self.data,mode,name);start=time.time_ns()
        self.checkpoint('before-bootstrap-'+mode,command=['docker',*args])
        result=runtime.docker(args,check=False);raw=self.out/('bootstrap-'+mode+'.log');private_write(raw,(result.stdout+result.stderr).decode(errors='replace'))
        actual=json.loads(runtime.docker(['inspect',name]).stdout)[0]
        if not runtime.owned_container(actual,self.c['instance']) or actual['Config']['Labels'].get('axion.ampliacion.source')!=self.lab['sourceManifest']['sha256'] or actual['HostConfig']['AutoRemove'] or actual['State']['Running'] or actual['State']['Pid'] or any(actual['HostConfig'][k]<=0 for k in ('Memory','NanoCpus','PidsLimit')):raise ConfigError('Retained bootstrap ownership/lifetime/limits invalid')
        row={'argv':['docker',*args],'start':start,'end':time.time_ns(),'exit':result.returncode,'raw':str(raw),'retainedId':actual['Id'],'labels':actual['Config']['Labels'],'limits':{k:actual['HostConfig'][k] for k in ('Memory','NanoCpus','PidsLimit')},'autoRemove':False,'state':actual['State']['Status'],'pid':actual['State']['Pid']}
        self.commands.append(row);runtime.write_json(self.out/'commands.json',self.commands)
        try:success=json.loads(result.stdout)['success']
        except (ValueError,KeyError):success=False
        self.checkpoint('after-bootstrap-'+mode,id=actual['Id'],exit=result.returncode,success=success)
        if result.returncode or not success:raise ConfigError('Retained real bootstrap failed; inspect private raw')
    def configure_replay_observer(self,description,network):
        from parte3.cliente_replay_observer import IMAGE
        from parte3.runtime_v2 import _owned
        services=description['services']; consumer=services['consumer']
        peer=consumer['networks']['backend']['ipv4_address']
        source=runtime.ROOT/'scripts/parte3/cliente_replay_observer.py'
        expected=private_json(self.lab['sourceManifest']['path'])['files'][str(source.relative_to(runtime.ROOT))]['sha256']
        code=self.out/'replay-observer.py'; data=source.read_bytes()
        if hashlib.sha256(data).hexdigest()!=expected:raise ConfigError('Observer bytes not bound to source')
        create_private_artifact(code,data)
        self.replay_state=self.out/'replay-state'; self.replay_state.mkdir(mode=0o700)
        self.replay_epoch={'owner':self.lab['owner'],'run':self.lab['runId'],'source':self.lab['sourceManifest']['sha256']}
        if runtime.docker(['image','inspect','--format','{{.Id}}',IMAGE]).stdout.decode().strip()!='sha256:'+IMAGE.rsplit(':',1)[1]:raise ConfigError('Pinned observer image absent')
        consumer.setdefault('environment',{})['RabbitMq__Host']='replay-observer'
        services['replay-observer']={'image':IMAGE,'pull_policy':'never','restart':'no',
            'entrypoint':['python3','-B','/observer.py',*self.replay_epoch.values(),peer],
            'user':f'{os.getuid()}:{os.getgid()}','read_only':True,'cap_drop':['ALL'],
            'security_opt':['no-new-privileges:true'],'mem_limit':'64m','memswap_limit':'64m','cpus':0.25,'pids_limit':32,
            'networks':{'backend':{'ipv4_address':str(network.network_address+11)}},'labels':dict(consumer['labels']),
            'volumes':[f'{_owned(code)}:/observer.py:ro',f'{_owned(self.replay_state,True)}:/state:rw']}
    def replay_snapshot(self):
        from parte3.cliente_replay_observer import WireError
        state=private_json(self.replay_state/'snapshot.json')
        if (any(state[k]!=v for k,v in self.replay_epoch.items()) or not 0<=time.monotonic_ns()-state['at']<3_000_000_000):
            raise ConfigError('Observer epoch mismatch or inactive snapshot')
        if state['fault'] is not None:raise WireError('Observer fault: '+state['fault'])
        return state
    def journey_container(self,role,operation=None):
        identity=self.resources[role]; labels={'axion.ampliacion.'+k:v for k,v in self.replay_epoch.items()}
        def read():
            fields=['Id','State.Status','State.Pid','Config.Labels']
            row=runtime.docker(['inspect','--format','\n'.join('{{json .'+k+'}}' for k in fields),identity])
            actual,status,pid,tags=map(json.loads,row.stdout.splitlines())
            if (actual!=identity or tags.get('com.docker.compose.project')!='axion-parte3-'+self.c['instance']
                or tags.get('axion.parte3.owner')!=self.c['instance'] or tags.get('com.docker.compose.service')!=role
                or any(tags.get(k)!=v for k,v in labels.items())):raise ConfigError('Foreign replay resource')
            return {'id':actual,'status':status,'pid':pid}
        before=read()
        if operation:
            if role!='consumer' or operation not in ('start','stop'):raise ConfigError('Only the owned consumer replay transition is admitted')
            old,new=('running','exited') if operation=='stop' else ('exited','running')
            if before['status']!=old:raise ConfigError('Unexpected consumer state before transition')
            row=self.command(['docker',operation,*(['--time','10'] if operation=='stop' else []),identity],timeout=45)
            after=read()
            if row['exit'] or after['status']!=new or bool(after['pid'])!=(new=='running'):raise ConfigError('Consumer transition failed readback')
            self.checkpoint('owned-replay-consumer-'+operation,before=before,after=after,command=row)
            if operation=='stop':
                deadline=time.monotonic()+20
                while True:
                    queue=self.replay_queue()
                    if queue['consumers']==0:break
                    if time.monotonic()>=deadline:raise ConfigError('Broker still reports a consumer after owned stop')
                    time.sleep(.25)
                self.checkpoint('owned-broker-observes-consumer-disconnected',queue=queue)
            return after
        return before
    def replay_queue(self):
        identity=self.journey_container('rabbitmq')['id']
        args=['docker','exec',identity,'rabbitmqctl','--quiet','list_queues','-p','axion','--formatter','json','name','messages_ready','messages_unacknowledged','consumers']
        row=self.command(args,timeout=30)
        if row['exit']:raise ConfigError('Owned broker queue readback failed')
        queue=[x for x in private_json(row['raw']) if x['name']=='axion.ventas.notificaciones']
        if len(queue)!=1:raise ConfigError('Expected one observed queue')
        return queue[0]
    def start(self,*,observe_replay=False,profile='demo'):
        from parte3 import ingress_v2,runtime_v2,config_v2
        name=self.lab['owner'].replace('_','-')+'-t6-'+self.out.name
        runtime.preflight(name,[18443,18444,19443,19444],fresh=True)
        subnet=runtime.choose_subnet(name)
        import ipaddress
        ingress={'mode':'local-https','webOrigin':'https://localhost:18443/','apiOrigin':'https://localhost:18444/','proxyIp':str(ipaddress.ip_network(subnet).network_address+2),**self.lab['tls']}
        if profile not in ('base','demo'):raise ConfigError('Unsupported journey profile')
        self.c=config_v2.fresh_config(name,profile,'local-id',18443,18444,subnet,ingress,self.lab['releaseLock'],True)
        self.c.update(executionRun=self.lab['runId'],disposable=True)
        minutes=expiry_minutes(self.lab)
        if minutes is not None:self.c['t6IsolatedAbsoluteExpiryMinutes']=minutes
        root=self.data/name
        if root.exists():raise ConfigError('Fresh journey target already exists; retain state.')
        images=runtime_v2.prepare_images(private_json(self.lab['releaseLock']),True,'local-id')
        ingress_v2.render(self.c,self.data,images)
        runtime.write_json(root/'instance.json',self.c)
        description=private_json(root/'compose.json')
        if minutes is not None:description['services']['api']['environment']['Jwt__ExpirationMinutes']=str(minutes)
        for svc in description['services'].values():svc['labels']={**svc['labels'],'axion.ampliacion.owner':self.lab['owner'],'axion.ampliacion.run':self.lab['runId'],'axion.ampliacion.source':self.lab['sourceManifest']['sha256']}
        if observe_replay:self.configure_replay_observer(description,ipaddress.ip_network(subnet))
        runtime.write_json(root/'compose.json',description)
        # Exact rendered fixture held in private storage. No installed selection or guard is weakened.
        runtime.compose(self.c,self.data,['up','-d','--no-deps','--no-build','--wait','--wait-timeout','120','postgres'])
        self.retained_bootstrap('migrate');runtime.grant_runtime(self.c,self.data);self.retained_bootstrap('seed');self.retained_bootstrap('verify')
        if observe_replay:
            runtime.compose(self.c,self.data,['up','-d','--no-deps','--no-build','replay-observer'])
            deadline=time.monotonic()+15
            while not (self.replay_state/'snapshot.json').is_file():
                if time.monotonic()>deadline:raise ConfigError('Owned observer readiness deadline')
                time.sleep(.1)
            self.replay_snapshot()
        runtime.compose(self.c,self.data,['up','-d','--no-deps','--no-build','--wait','--wait-timeout','240',*list(runtime.SERVICES)[1:],'cliente'])
        runtime.compose(self.c,self.data,['up','-d','--no-deps','--no-build','--wait','--wait-timeout','60','gateway'])
        runtime_v2.wait_public(self.c)
        self.resources={x['Config']['Labels']['com.docker.compose.service']:x['Id'] for x in runtime.container_infos(name)}
        runtime.write_json(self.out/'resource-ids.json',self.resources)
        selection={'lockSha256':self.c['release']['lockSha256'],'configSha256':hashlib.sha256((root/'instance.json').read_bytes()).hexdigest(),'activationSha256':hashlib.sha256(b'T6-owned-enabled').hexdigest(),'enabled':True,'activeRoles':list(images),'imageIds':images}
        runtime.write_json(self.out/'binding2.json',capture_binding_v2(self.lab['sourceManifest'],runtime.ROOT,selection))
        return self
    def sql(self,query,db='axion_app'):
        return runtime.sql(self.c,self.data,db,query).strip()
    def api(self,path,data=None,user='admin',method=None,expected=200,headers=None):
        from parte3.runtime_v2 import request
        if user not in self.tokens:
            code,body,_=request(self.c,'/api/auth/login',api=True,data=json.dumps({'userNameOrEmail':user,'password':self.c['secrets']['seed']}).encode())
            if code!=200:raise AssertionError('Owned API login failed, values withheld.')
            self.tokens[user]=json.loads(body)['accessToken']
        # Runtime's TLS helper supports GET/POST. Use explicit method for PUT only here.
        if method and method not in ('GET','POST'):raise ConfigError('Unsupported journey method')
        code,body,h=request(self.c,path,api=True,data=json.dumps(data).encode() if data is not None else None,token=self.tokens[user],headers=headers)
        if code!=expected:raise AssertionError('Owned API status '+str(code)+' expected '+str(expected)+' at '+path.split('?')[0])
        from decimal import Decimal
        return json.loads(body,parse_float=Decimal) if body else None
    def stop(self):
        if self.c is None:return
        rows=[]
        for x in runtime.container_infos(self.c['instance']):
            if not runtime.owned_container(x,self.c['instance']):raise ConfigError('Foreign fixture resource')
            if x['State']['Running']:runtime.docker(['stop','--time','10',x['Id']])
        for x in runtime.container_infos(self.c['instance']):
            rows.append({'id':x['Id'],'role':x['Config']['Labels']['com.docker.compose.service'],'image':x['Image'],'state':x['State']['Status'],'pid':x['State']['Pid'],'labels':x['Config']['Labels'],'limits':{k:x['HostConfig'][k] for k in ('Memory','NanoCpus','PidsLimit')}})
        runtime.write_json(self.out/'stopped-owned-resources.json',rows)
        if any(x['state']!='exited' or x['pid']!=0 for x in rows):raise ConfigError('Fixture failed final stop readback')
    def erp_browser_state(self,destination):
        import http.cookiejar,urllib.request,urllib.parse,urllib.error,re,html
        from parte3 import ingress_v2
        if self.c is None:raise ConfigError('ERP state requires a started owned fixture')
        jar=http.cookiejar.CookieJar()
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self,*args,**kwargs):return None
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=ingress_v2.validate_tls(self.c['ingress'])),urllib.request.HTTPCookieProcessor(jar),NoRedirect())
        origin=self.c['ingress']['webOrigin']
        with opener.open(origin+'account/login',timeout=20) as response:body=response.read().decode()
        token=re.search(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"',body)
        if not token:raise AssertionError('Owned ERP CSRF token unavailable')
        data=urllib.parse.urlencode({'_handler':'login','Input.UserNameOrEmail':'admin','Input.Password':self.c['secrets']['seed'],'__RequestVerificationToken':html.unescape(token.group(1))}).encode()
        try:
            with opener.open(urllib.request.Request(origin+'account/login',data=data),timeout=30) as response:response.read()
        except urllib.error.HTTPError as response:
            if response.code!=302:raise AssertionError('Owned ERP login POST rejected') from None
            response.close()
        probes={}
        for route in ('account/profile','notificaciones'):
            try:
                with opener.open(origin+route,timeout=30) as response:probes[route]={'status':response.status,'hasNotificationRow':'data-ax-notificacion=' in response.read().decode()}
            except urllib.error.HTTPError as response:
                probes[route]={'status':response.code,'locationPath':urllib.parse.urlsplit(response.headers.get('Location','')).path};response.close()
        cookies=[playwright_cookie(x) for x in jar]
        if not {'OpenSource1.Auth','OpenSource1.Session'}.issubset({x['name'] for x in cookies}) or probes['account/profile']['status']!=200:raise AssertionError('Actual ERP login/session readback missing')
        session=next(x['value'] for x in cookies if x['name']=='OpenSource1.Session');previous=getattr(self,'previous_erp_session',None)
        if previous is not None and previous==session:raise AssertionError('Fresh ERP server session required for independent browser batch')
        self.previous_erp_session=session
        state=destination/'erp-state.json';runtime.write_json(state,{'cookies':cookies,'origins':[]})
        runtime.write_json(destination/'erp-fixture-safe-probes.json',{'freshServerSession':previous is None or previous!=session,'cookies':[{k:v for k,v in x.items() if k not in ('value','expires')} for x in cookies],'probes':probes})
        return state
    def produce_browser_receipt(self):
        from decimal import Decimal
        import urllib.parse
        origin=self.c['ingress']['webOrigin']
        # Genuine server seed is stock-bearing and first on the catalog page.
        product=self.api('/api/productos?pageSize=100')['items'][0]
        for i in range(21):self.api('/api/productos',{'codigo':'T6-'+self.lab['runId'][-8:]+'-'+str(i).zfill(2),'nombre':'T6 catalog '+str(i).zfill(2),'precioVenta':1},expected=201)
        full=self.api('/api/productos/'+product['id']);terms=numeric_terms(Decimal(str(full['precioVenta'])),Decimal(str(full['existencia'])))
        # Check independently against SQL text, never a localized display/JS Number.
        sqlprice=self.sql('SELECT "PrecioVenta"::text FROM "Productos" WHERE "Id"=\''+product['id']+'\';')
        sqlstock=self.sql('SELECT coalesce(sum("Cantidad"),0)::text FROM "MovimientosProducto" WHERE "ProductoId"=\''+product['id']+'\';')
        if Decimal(sqlprice)!=Decimal(terms['productoPrecioVentaInvariant']) or Decimal(sqlstock)<Decimal(terms['productoExistenciaMinimaInvariant']):raise AssertionError('API/SQL numeric provenance mismatch')
        accounts={k:{'userNameOrEmail':u,'password':self.c['secrets']['seed']} for k,u in [('administrador','admin'),('supervisor','supervisor'),('ejecutor','ejecutor'),('vendedor','vendedor')]}
        for key in ('sinConsulta','inactivo'):
            email='t6-'+key+'-'+self.lab['runId']+'@owned.invalid'
            self.api('/api/users',{'email':email,'fullName':'T6 own '+key,'password':self.c['secrets']['seed']},expected=201)
            users=self.api('/api/users?search='+urllib.parse.quote(email));found=[u for u in users if u['email']==email]
            if len(found)!=1:raise AssertionError('Owned new account identity missing')
            if key=='inactivo':self.api('/api/users/'+found[0]['id']+'/toggle-active',{},expected=204)
            accounts[key]={'userNameOrEmail':email,'password':self.c['secrets']['seed']}
        creds=self.out/'credentials.json';runtime.write_json(creds,{'owner':self.lab['owner'],'run':self.lab['runId'],'clienteId':self.resources['cliente'],'source':self.lab['sourceManifest']['sha256'],'accounts':accounts})
        state=self.erp_browser_state(self.out)
        # A real confirmed sale creates the initial unread event through API/outbox/Rabbit/consumer.
        customer=self.api('/api/socios-negocio?tamanoPagina=100')['items'][0]
        self.checkpoint('BEFORE_BROWSER_SEED_SALE',sqlCounts={t:self.sql('SELECT count(*) FROM "'+t+'";') for t in ('FacturasVenta','MovimientosCliente','MovimientosProducto','IntegrationOutbox','IntegrationInbox','NotificacionesVenta','NotificacionesVentaLecturas')},sqlPriceInvariant=sqlprice,sqlStockInvariant=sqlstock,productoId=product['id'])
        sale=self.api('/api/ventas',{'clienteId':customer['id'],'lineas':[{'productoId':product['id'],'cantidad':1}]},expected=201,headers={'Idempotency-Key':'T6-seed-'+self.lab['runId']})
        if sale is None:raise AssertionError('Confirmed real sale body missing')
        self.checkpoint('BROWSER_SEED_SALE_CONFIRMED',ventaId=sale['ventaId'],facturaIdLegal=sale['facturaId'],EventId=sale['eventoId'])
        end=time.monotonic()+90
        while self.sql('SELECT count(*) FROM "NotificacionesVenta" WHERE "EventId"=\''+sale['eventoId']+'\';')!='1':
            if time.monotonic()>end:raise AssertionError('Real seed consumer timeout')
            time.sleep(.2)
        current=self.api('/api/productos/'+product['id']);terms=numeric_terms(Decimal(str(current['precioVenta'])),Decimal(str(current['existencia'])))
        total=self.api('/api/productos?tamanoPagina=100')['total']
        receipt={'scope':'ampliacion-r1','owner':self.lab['owner'],'run':self.lab['runId'],'source':self.lab['sourceManifest'],'imageIds':private_json(self.lab['releaseLock'])['images'],'resources':{'erp':self.resources['web'],**{k:self.resources[k] for k in ('api','gateway','postgres','cliente')}},'urls':{'erp':origin,'api':self.c['ingress']['apiOrigin']},'cliente':{'enabled':True,'url':origin+'cliente/','allowOwnedApiOutage':True},'browser':{'storageState':str(state)},'cases':{'unreadEventId':sale['eventoId'],'invoiceNumero':sale['facturaId'],'productoId':product['id'],'productoCodigo':product['codigo'],'productoNombre':product['nombre'],'catalogTotal':total,**terms},'numericProvenance':{'apiEqualsSqlPrice':True,'minimumVerifiedAgainstOwnedStock':True,'sqlPriceInvariant':sqlprice,'sqlStockBeforeSeedInvariant':sqlstock,'lossless':True},'credentialsHandle':str(creds),'fixtureConfigHandle':str(self.data/self.c['instance']/'instance.json')}
        runtime.write_json(self.out/'browser-lab.json',receipt)
        if 'certificateNegative' in self.lab:
            receipt['certificateNegative']=self.lab['certificateNegative'];runtime.write_json(self.out/'browser-lab.json',receipt)
        if expiry_minutes(self.lab) is not None:
            receipt['isolatedAbsoluteExpiry']={'issuerMinutes':expiry_minutes(self.lab),'configuredBeforeAnyServiceStart':True}
            runtime.write_json(self.out/'browser-lab.json',receipt)
        return receipt

def native_browser_cases(document):
    rows=[]
    def walk(suites):
        for suite in suites:
            for spec in suite.get('specs',[]):
                for test in spec['tests']:
                    results=test.get('results',[])
                    rows.append({'id':spec['id'],'projectName':test.get('projectName',''),'name':spec['title'],'file':spec['file'],'line':spec['line'],'expectedStatus':test['expectedStatus'],'nativeResults':[{'status':r['status'],'retry':r['retry']} for r in results]})
            walk(suite.get('suites',[]))
    walk(document['suites'])
    if len({x['id'] for x in rows})!=len(rows):raise ConfigError('Duplicate native browser identity')
    return rows

EXPIRY_CASE='ClientRealAbsoluteExpiryOnlyKeepsFreshContextErpAndCurrentAuthority'

def reconcile_browser(comparison):
    expectedids={r['id'] for r in comparison['expected']};actualids=[r['id'] for r in comparison['actual']]
    comparison.update(missing=sorted(expectedids-set(actualids)),unexpected=sorted(set(actualids)-expectedids),duplicates=sorted(k for k in set(actualids) if actualids.count(k)>1))
    comparison['aggregateExit']=0 if not comparison['missing'] and not comparison['unexpected'] and not comparison['duplicates'] and all(not g.get('readerError') and g['command']['exit']==0 and all(r['nativeResults']==[{'status':'passed','retry':0}] for r in g['cases']) for g in comparison['groups']) else 1
    return comparison

def run_browser_serial(fixture,browser,env):
    import re
    base=['npx','--no-install','playwright','test','--config','playwright.ampliacion.config.mjs','--workers=1']
    listed=fixture.command([*base,'--list','--reporter=json'],runtime.ROOT/'tests/e2e',env=env,timeout=90)
    if listed['exit']:raise ConfigError('Native browser manifest discovery failed')
    raw=Path(listed['raw']).read_text();document,_=json.JSONDecoder().raw_decode(raw[raw.index('{'):]);expected=native_browser_cases(document)
    if not expected:raise ConfigError('Empty native browser manifest')
    runtime.write_json(fixture.out/'browser-native-expected.json',expected)
    from parte3.cliente_journey_stages import CASE
    deferred=[r for r in expected if r['name']==EXPIRY_CASE]
    catalogue=[r for r in expected if r['name']==CASE]
    if len(catalogue)!=1:raise ConfigError('Exactly one separately staged catalogue identity required')
    expected=[r for r in expected if r['name']!=CASE]
    if len(deferred)!=1:raise ConfigError('Exactly one separately isolated expiry identity required')
    groups=[];actual=[];directory=fixture.out/'browser-cases';directory.mkdir(mode=0o700)
    for index,row in enumerate(expected):
        if row['name']==EXPIRY_CASE:continue
        batch=directory/str(index).zfill(2);batch.mkdir(mode=0o700)
        # ERP logout clears its SERVER session. Cloning one cookie into every
        # context is not independent fixture custody; login genuinely for EACH
        # exhaustive native identity, without changing frozen assertions/config.
        state=fixture.erp_browser_state(batch)
        receipt={**browser,'browser':{'storageState':str(state)}};runtime.write_json(batch/'browser-lab.json',receipt)
        batchenv={**env,'AXION_LAB_RECEIPT':str(batch/'browser-lab.json'),'AXION_JOURNEY_DIR':str(batch)}
        command=fixture.command([*base,row['file']+':'+str(row['line']),'--grep',r'(^|\s)'+re.escape(row['name'])+'$'],runtime.ROOT/'tests/e2e',env=batchenv,timeout=180)
        group={'expectedId':row['id'],'command':command,'receipt':str(batch/'browser-lab.json')}
        try:
            observed=native_browser_cases(json.loads((batch/'T2-browser-report.json').read_text()));actual.extend(observed)
            if len(observed)!=1 or observed[0]['id']!=row['id']:raise ValueError('Native identity mismatch')
            group['cases']=observed
        except (OSError,ValueError,KeyError) as error:group['readerError']=type(error).__name__
        groups.append(group);runtime.write_json(fixture.out/'browser-native-groups.json',groups)
    comparison=reconcile_browser({'expected':expected,'actual':actual,'groups':groups,'deferred':deferred,'catalogue':catalogue[0],'exhaustiveSerialIsolation':True})
    runtime.write_json(fixture.out/'browser-native-comparison.json',comparison)
    return comparison

def complete_isolated_expiry(fixture,lab,env,comparison):
    """Stop the ordinary lab before creating a separate short-lived issuer fixture."""
    from parte3.installation_provenance_v2 import input_paths_v2
    import re
    row=comparison['deferred'][0];fixture.stop();run=str(time.time_ns());w=Path(lab['workspace'])
    source=w/('c2-expiry-source-'+run+'.json');runtime.write_json(source,{'epoch':int(run),'files':{n:{'sha256':hashlib.sha256((runtime.ROOT/n).read_bytes()).hexdigest()} for n in input_paths_v2(runtime.ROOT)}})
    isolated={**lab,'runId':run,'absoluteExpiryMinutes':1,'sourceManifest':{'path':str(source),'sha256':hashlib.sha256(source.read_bytes()).hexdigest()}}
    inputpath=w/('c2-expiry-input-'+run+'.json');runtime.write_json(inputpath,isolated)
    previous=os.environ['AXION_RUN_ID'];os.environ['AXION_RUN_ID']=run
    try:validate_journey_input(inputpath)
    finally:os.environ['AXION_RUN_ID']=previous
    output=journey_output_path(fixture.out/'expiry',w);output.mkdir(mode=0o700);child=JourneyFixture(isolated,output)
    group={'expectedId':row['id'],'separateRealFixture':True,'input':str(inputpath),'cases':[]}
    try:
        child.start();browser=child.produce_browser_receipt()
        childenv={**env,'AXION_RUN_ID':run,'AXION_LAB_RECEIPT':str(output/'browser-lab.json'),'AXION_LAB_CREDENTIALS_FILE':browser['credentialsHandle'],'AXION_JOURNEY_DIR':str(output)}
        group['receipt']=str(output/'browser-lab.json')
        group['command']=child.command(['npx','--no-install','playwright','test','--config','playwright.ampliacion.config.mjs','--workers=1',row['file']+':'+str(row['line']),'--grep',r'(^|\s)'+re.escape(row['name'])+'$'],runtime.ROOT/'tests/e2e',env=childenv,timeout=150)
        group['cases']=native_browser_cases(private_json(output/'T2-browser-report.json'))
        if len(group['cases'])!=1 or group['cases'][0]['id']!=row['id']:raise ConfigError('Isolated native expiry identity mismatch')
    except Exception as error:
        import traceback
        private_write(output/'exception-private.log',traceback.format_exc());group['readerError']=type(error).__name__
        group.setdefault('command',{'exit':2,'raw':str(output/'exception-private.log')})
    finally:child.stop()
    comparison['actual'].extend(group['cases']);comparison['groups'].append(group);comparison['deferred']=[];reconcile_browser(comparison)
    runtime.write_json(fixture.out/'browser-native-comparison.json',comparison)
    return group

def run_t6(a):
    import contextlib,subprocess,traceback
    lab=validate_journey_input(a.lab_receipt)
    out=journey_output_path(a.output_dir,lab['workspace'])
    out.mkdir(mode=0o700);fixture=JourneyFixture(lab,out)
    receipt={'phase':a.phase,'sourceManifest':lab['sourceManifest'],'upstreamInstall':lab['upstreamInstall'],'acceptance':'NOT_SELF_ACCEPTED','status':'INCOMPLETE',
        'pendingT6Gates':['separately executed full current-source original/Parte3/native/bootstrap regression','independent SpecCompliance and TaskQuality review']}
    try:
        if a.phase=='journey':
            from parte3.cliente_journey_stages import run_catalogue
            fixture.start(observe_replay=True);browser=fixture.produce_browser_receipt()
            handle=Path(browser['credentialsHandle']); creds=private_json(handle)
            roles=('administrador','supervisor','vendedor')
            creds['subjectPseudonyms']={role:hashlib.sha256(('AxionERP.Consulta:subject:v1:'+fixture.api('/api/auth/me',user=creds['accounts'][role]['userNameOrEmail'])['userId']).encode()).hexdigest()[:16].upper() for role in roles}
            if len(set(creds['subjectPseudonyms'].values()))!=3:raise ConfigError('Distinct synthetic subjects required')
            runtime.write_json(handle,creds);del creds
            env={**os.environ,'AXION_LAB_RECEIPT':str(out/'browser-lab.json'),'AXION_LAB_CREDENTIALS_FILE':browser['credentialsHandle'],'AXION_ERP_URL':browser['urls']['erp'],'AXION_API_URL':browser['urls']['api'],'AXION_CLIENTE_URL':browser['cliente']['url'],'AXION_JOURNEY_DIR':str(out),'NODE_EXTRA_CA_CERTS':lab['tls']['tlsCaFile'],'HOME':str(lab.get('browserHome',Path(lab['workspace'])/'browser-home'))}
            env.update(PLAYWRIGHT_BROWSERS_PATH='/home/ray/.cache/ms-playwright',XDG_CONFIG_HOME=str(Path(env['HOME'])/'.config'))
            browser_result=run_browser_serial(fixture,browser,env)
            spec=importlib.util.spec_from_file_location('t6_integral',runtime.ROOT/'tests/integral/test_cliente_notificaciones_journey.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
            cls=module.ClienteNotificacionesJourneyTests;cls.fixture=fixture
            with (out/'native-unittest-private.log').open('x') as stream:
                result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
            receipt['integration']={'methods':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'skips':len(result.skipped)}
            receipt['isolatedExpiry']=complete_isolated_expiry(fixture,lab,env,browser_result)
            catalogue_out=journey_output_path(out/'catalogue',lab['workspace']); catalogue_out.mkdir(mode=0o700)
            catalogue=JourneyFixture(lab,catalogue_out)
            try:receipt['catalogue']=run_catalogue(catalogue,native_browser_cases)
            finally:catalogue.stop()
            if receipt['catalogue']['nativeId']!=browser_result['catalogue']['id']:raise ConfigError('Catalogue identity differs from native discovery')
            receipt['browserExit']=browser_result['aggregateExit'];receipt['executedSubsetPassed']=result.wasSuccessful() and not result.skipped and browser_result['aggregateExit']==0
            receipt['criteria']={'uiGuardarLiberarPosting':any(Path(g.get('receipt','')).parent.joinpath('ui-journey-correlation.json').is_file() for g in browser_result['groups']),'realExpiryOnly':Path(receipt['isolatedExpiry'].get('receipt','')).parent.joinpath('real-expiry-only.json').is_file(),'browserExhaustive':browser_result['aggregateExit']==0,'restSqlRabbitReadReplay':result.wasSuccessful() and not result.skipped}
        else:
            receipt['groups']=run_regression(fixture,lab,out)
            from parte3.receipts import validate_execution
            original=[c for g in receipt['groups'] if g['project'].endswith('OpenSource1.SmokeTests.csproj') for c in g['cases']]
            required=json.loads((runtime.ROOT/'.superpowers/sdd/2026-11-12-parte3-implementacion-integral/original-cases.json').read_text())
            comparison={'required':required,'actual':original,'errors':validate_execution(0,original,required)}
            runtime.write_json(out/'original-native-comparison.json',comparison)
            receipt['executedSubsetPassed']=not comparison['errors'] and all(g['exit']==0 and not g.get('lifecycleError') and g.get('cases') and all(c['outcome']=='Passed' for c in g['cases']) for g in receipt['groups'])
            receipt['pendingT6Gates']=['separately executed current-source bootstrap and browser/integration criteria','independent SpecCompliance and TaskQuality review']
    except Exception as exc:
        private_write(out/'exception-private.log',traceback.format_exc());receipt['errorClass']=type(exc).__name__
    finally:
        fixture.stop();receipt['commands']=fixture.commands
        if receipt.get('executedSubsetPassed'):receipt['status']='EXECUTION_PASSED_NOT_ACCEPTED'
        runtime.write_json(out/(a.phase+'-receipt.json'),receipt)
    print(json.dumps({'receipt':str(out/(a.phase+'-receipt.json')),'status':receipt['status']}))
    return 0 if receipt.get('executedSubsetPassed') else 1

def run_regression(fixture,lab,out):
    from parte3.receipts import read_trx
    import shutil,shlex
    reference=lab.get('nativeLifecycleObserver')
    observer=None;authority=None
    if reference:
        from parte3.runtime_v2 import _owned
        handle=_owned(Path(reference['path']))
        allowed=runtime.ROOT/'.local/parte3/ampliacion-r1/T6'/os.environ['HERMES_SESSION_ID']/'continuation-2'
        if handle.parent!=allowed or hashlib.sha256(handle.read_bytes()).hexdigest()!=reference['sha256']:raise ConfigError('Private lifecycle observer source admission rejected')
        origin=private_json(allowed/'observer-origin.json')
        if handle.name!='native-lifecycle.py' or origin['target']!=str(handle) or origin['sha256']!=reference['sha256'] or origin['sourceSha256']!='2c43bfd8248cc4dbdcf2a8024042dd0da7617d222941c98f960cc91b2c1f3607' or origin['rulingSha256']!='4aac3e20f6cb3fea42ab4a42e3382cb1841928b6166f3391b61b15c3c0c0b087':raise ConfigError('New C2 observer origin/ruling mismatch')
        spec=importlib.util.spec_from_file_location('t6_native_lifecycle',handle)
        if spec is None or spec.loader is None:raise ConfigError('Private lifecycle module unavailable')
        observer=importlib.util.module_from_spec(spec);spec.loader.exec_module(observer)
        authority=observer.grant();runtime.write_json(out/'lifecycle-grant-consumed.json',authority)
        runtime.write_json(out/'fixed-window-consumed.json',observer.check_window())
    dotnet=str(Path(os.environ['DOTNET_ROOT'])/'dotnet');groups=[]
    for name in ('OpenSource1.SmokeTests','OpenSource1.Parte3Tests','OpenSource1.AmpliacionTests'):
        project='tests/'+name+'/'+name+'.csproj';folder=out/name;folder.mkdir(mode=0o700)
        env={**os.environ,'AXION_SCRATCH':str(folder),'DOTNET_PROCESSOR_COUNT':'1','TMPDIR':str(folder),'DOTNET_GCHeapHardLimit':'0x20000000'}
        build=fixture.command([dotnet,'build',project,'-m:1','/p:UseSharedCompilation=false'],env=env,timeout=480)
        if build['exit']!=0:groups.append({**build,'project':project,'phase':'build','cases':[]});continue
        assembly=runtime.ROOT/'tests'/name/'bin/Debug/net10.0'/(name+'.dll')
        discovery=fixture.command([dotnet,'vstest',str(assembly),'/ListTests'],env=env,timeout=120)
        runtime.write_json(folder/'native-discovery.json',{**discovery,'dllSha256':hashlib.sha256(assembly.read_bytes()).hexdigest()})
        if discovery['exit']!=0:groups.append({**discovery,'project':project,'phase':'native-discovery','cases':[]});continue
        if name in ('OpenSource1.SmokeTests','OpenSource1.Parte3Tests'):
            if observer is None or authority is None:
                groups.append({'project':project,'phase':'original-lifecycle-admission','exit':2,'cases':[],'error':'Exact post-grant lifecycle source not admitted; frozen fixtures unchanged'})
                continue
            if name=='OpenSource1.SmokeTests':
                occupied=observer.inspect('opensource1-tests-postgres')
                if occupied is not None:
                    groups.append({'project':project,'phase':'original-lifecycle-admission','exit':2,'cases':[],'blocker':occupied,'error':'Protected pre-existing fixed name occupied; no test/teardown/adoption/deletion attempted'})
                    runtime.write_json(out/'native-dotnet-identities.json',groups);continue
                required=json.loads((runtime.ROOT/'.superpowers/sdd/2026-11-12-parte3-implementacion-integral/original-cases.json').read_text())
                owners=sorted({c['name'].split('(',1)[0].rsplit('.',1)[0] for c in required})
                if len(owners)!=184:raise ConfigError('Original native class manifest mismatch')
                launcher=folder/'bin';launcher.mkdir(mode=0o700);wrapper=launcher/'docker'
                private_write(wrapper,'#!/bin/sh\nexec '+shlex.quote(sys.executable)+' '+shlex.quote(str(runtime.ROOT/'scripts/parte3/docker_guard.py'))+' "$@"\n');wrapper.chmod(0o700)
                real_docker=shutil.which('docker')
                if real_docker is None:raise ConfigError('Original Docker executable unavailable')
                originalenv={**env,'AXION_REAL_DOCKER':real_docker,'PATH':str(launcher)+os.pathsep+env['PATH']}
                for index,owner in enumerate(owners):
                    segment=folder/str(index).zfill(3);segment.mkdir(mode=0o700)
                    run=str(time.time_ns());command=observer.execute_native(fixture,[dotnet,'vstest',str(assembly),'/TestCaseFilter:FullyQualifiedName~'+owner+'.','/Logger:trx;LogFileName=native.trx','/ResultsDirectory:'+str(segment)],{**originalenv,'AXION_RUN_ID':run,'AXION_SCRATCH':str(segment)},segment,authority,required_pg=False)
                    trx=segment/'native.trx';cases=read_trx(trx) if trx.exists() else []
                    groups.append({**command,'project':project,'phase':'test','originalOwner':owner,'nativeRun':run,'cases':cases,'dllSha256':hashlib.sha256(assembly.read_bytes()).hexdigest()});runtime.write_json(out/'native-dotnet-identities.json',groups)
            else:
                run=str(time.time_ns());command=observer.execute_native(fixture,[dotnet,'vstest',str(assembly),'/Logger:trx;LogFileName=native.trx','/ResultsDirectory:'+str(folder)],{**env,'AXION_RUN_ID':run},folder,authority)
                trx=folder/'native.trx';cases=read_trx(trx) if trx.exists() else []
                groups.append({**command,'project':project,'phase':'test','nativeRun':run,'cases':cases,'dllSha256':hashlib.sha256(assembly.read_bytes()).hexdigest()});runtime.write_json(out/'native-dotnet-identities.json',groups)
            continue
        command=fixture.command([dotnet,'vstest',str(assembly),'/Logger:trx;LogFileName=native.trx','/ResultsDirectory:'+str(folder)],env=env,timeout=480)
        trx=folder/'native.trx';cases=read_trx(trx) if trx.exists() else []
        groups.append({**command,'project':project,'phase':'test','cases':cases,'dllSha256':hashlib.sha256((runtime.ROOT/'tests'/name/'bin/Debug/net10.0'/(name+'.dll')).read_bytes()).hexdigest()})
        runtime.write_json(out/'native-dotnet-identities.json',groups)
    return groups

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--phase',required=True,choices=('install','journey','regression'))
    p.add_argument('--lab-receipt',required=True,type=Path);p.add_argument('--output-dir',required=True,type=Path)
    p.add_argument('--evidence-sha256',help='Trusted SHA-256 of the private regression evidence index')
    a=p.parse_args(argv)
    # Exact existing serial lock, nonblocking; never a separate campaign lock.
    fd=os.open(runtime.ROOT/'.local/parte3/serial.lock',os.O_RDWR|os.O_CREAT,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if a.phase=='regression':
            from parte3.cliente_regression_evidence import compose
            if not a.evidence_sha256:raise ConfigError('Fresh regression is not admitted; supply pinned retained evidence')
            document=compose(runtime.ROOT,a.lab_receipt.absolute(),a.evidence_sha256)
            from parte3.runtime_v2 import _owned
            workspace=_owned(a.lab_receipt.absolute().parent,True)
            out=journey_output_path(a.output_dir,workspace);out.mkdir(mode=0o700)
            receipt=out/'regression-receipt.json';runtime.write_json(receipt,document)
            print(json.dumps({'receipt':str(receipt),'status':document['status']}))
            return 3 if document['requiredPending'] else 0
        if a.phase=='journey':return run_t6(a)
        lab=validate_lab(a.lab_receipt)
        if a.output_dir.exists():raise ConfigError('Campaign output is create-once; preserve previous raw attempts.')
        if Path(lab['workspace']) not in a.output_dir.absolute().parents:raise ConfigError('Output must remain in the admitted private workspace.')
        a.output_dir.mkdir(mode=0o700);lab['outputDir']=str(a.output_dir.absolute())
        spec=importlib.util.spec_from_file_location('axion_t5_install',runtime.ROOT/'tests/bootstrap/install/test_cliente_runtime_v2.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        cls=module.ClienteRuntimeV2InstallTests;cls.lab=lab
        class Result(unittest.TestResult):
            def __init__(self):super().__init__();self.cases=[]
            def startTest(self,test):super().startTest(test);self.start=time.time_ns()
            def addSuccess(self,test):super().addSuccess(test);self.record(test,'passed')
            def addFailure(self,test,err):super().addFailure(test,err);self.record(test,'failed')
            def addError(self,test,err):super().addError(test,err);self.record(test,'error')
            def addSkip(self,test,reason):super().addSkip(test,reason);self.record(test,'skipped')
            def record(self,test,outcome):
                self.cases.append({'id':test.id(),'name':test._testMethodName,'outcome':outcome,'raw':str(a.output_dir/'native-unittest-private.log'),'started':self.start,'ended':time.time_ns()})
        import contextlib,io
        result=Result();raw=a.output_dir/'native-unittest-private.log'
        with raw.open('x') as stream,contextlib.redirect_stdout(stream),contextlib.redirect_stderr(stream):
            unittest.TestSuite(cls(name) for name in module.METHODS).run(result)
            # Full native errors are private, never emitted through CLI summary.
            for name,error in result.failures+result.errors:stream.write(str(name)+'\n'+error+'\n')
        raw.chmod(0o600)
        receipt={'schemaVersion':2,'phase':'install','runId':lab['runId'],'owner':lab['owner'],'sourceManifest':lab['sourceManifest'],'imageIds':lab['imageIds'],'selection':lab['selection'],'commands':getattr(cls,'commands',[]),'cases':result.cases,'failures':len(result.failures),'errors':len(result.errors),'skipped':len(result.skipped),'limits':{'serialLock':str(runtime.ROOT/'.local/parte3/serial.lock'),'flock':'EX|NB','timeoutPerCLISeconds':480,'ports':[18443,18444,19443,19444]},'acceptance':'NOT_SELF_ACCEPTED','browser17':'PENDING_T6'}
        runtime.write_json(a.output_dir/'install-receipt.json',receipt)
        print(json.dumps({'receipt':str(a.output_dir/'install-receipt.json'),'methods':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'skipped':len(result.skipped)}))
        return 0 if result.wasSuccessful() and result.testsRun==7 and len(result.cases)==7 and not result.skipped else 1
    except BlockingIOError:raise ConfigError('Serial lab busy; no overlapping mutable campaign.') from None
    finally:os.close(fd)
if __name__=='__main__':
    try:sys.exit(main())
    except (ConfigError,OSError,ValueError):print('Campaign rejected; private lab/source/selection validation required.',file=sys.stderr);sys.exit(2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
