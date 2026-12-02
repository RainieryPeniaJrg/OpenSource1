"""Owned v2 runtime. Selection is staged before migration and promoted only after TLS readback."""
import copy,hashlib,ipaddress,json,os,ssl,stat,tarfile,time,urllib.request,urllib.error
from pathlib import Path
from . import runtime
from .config import ConfigError,instance_dir,private_write,validate_instance
from .config_v2 import validate_v2,load_v2
from .release_v2 import validate_lock,resolve,ROLES,HEX
from . import ingress_v2

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def prepare_images(lock,enabled,source):
    if source not in ('registry','local-id'):raise ConfigError('V2 requires explicit local-id or registry, never build fallback.')
    refs=resolve(lock,enabled,registry=source=='registry');ids={}
    for role,ref in refs.items():
        if source=='registry':runtime.docker(['pull',ref])
        result=runtime.docker(['image','inspect',ref])
        image=json.loads(result.stdout)[0]
        if image['Id']!=lock['images'][role]['localImageId'] or image.get('Architecture','amd64')!='amd64':raise ConfigError('Selected image config ID/platform mismatch; selection unchanged.')
        ids[role]=ref
    return ids

def _owned(path,directory=False):
    path=Path(path)
    info=path.lstat()
    if any(p.is_symlink() for p in (path,*path.parents)) or info.st_uid!=os.getuid() or info.st_mode&0o077 or not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)):
        raise ConfigError('Owned private non-symlink state required; no adoption or repair.')
    return path

def restore_lifecycle(instance,data_dir):
    """Read the owned restore journal fail-closed, including pre-config failures.

    No journal preserves non-restore/v1 compatibility. A malformed or unsafe
    journal is NOT absence. Generation verification uses the same instance root.
    """
    root=instance_dir(data_dir,instance)
    if len(root.parents)>2 and root.parents[1].name=='generations' and root.parents[2].name==instance:root=root.parents[2]
    path=root/'restore-state.json'
    try:path.lstat()
    except FileNotFoundError:return None
    except OSError:return {'state':'invalid','phase':'restore','postDDL':None}
    try:
        _owned(root,True);j=json.loads(_owned(path).read_text())
        required={'schemaVersion','state','phase','archive','source','started','postDDL'}
        if not isinstance(j,dict) or not required<=set(j) or set(j)-required-{'ended'}:raise ValueError()
        if type(j['schemaVersion']) is not int or j['schemaVersion']!=2 or j['phase']!='restore' or j['state'] not in ('transitioning','failed','installed','disabled') or type(j['postDDL']) is not bool:raise ValueError()
        if type(j['started']) is not int or j['started']<0 or not isinstance(j['archive'],str) or not Path(j['archive']).is_absolute():raise ValueError()
        if j['state']!='transitioning' and (type(j.get('ended')) is not int or j['ended']<j['started']):raise ValueError()
        s=j['source'];fields={'instance','schema','transport','configSha256','lockSha256','selectionSha256','releaseId'}
        if not isinstance(s,dict) or set(s)!=fields or type(s['schema']) is not int or s['schema']!=2 or s['transport'] not in ('local-id','registry'):raise ValueError()
        validate_instance(s['instance'])
        if not isinstance(s['releaseId'],str) or not s['releaseId'].startswith('p3c-') or any(not isinstance(s[k],str) or not HEX.fullmatch(s[k]) for k in ('configSha256','lockSha256','selectionSha256')):raise ValueError()
        if j['state'] in ('installed','disabled'):
            c=validate_v2(json.loads(_owned(root/'instance.json').read_text()))
            selection=json.loads(_owned(root/'selection.json').read_text())
            if not j['postDDL'] or c['instance']!=instance or selection['state']!=('installed' if c['cliente']['enabled'] else 'disabled'):raise ValueError()
            if selection['state']!=j['state'] or s['releaseId']!=c['release']['id']:
                # A later legitimate activation/upgrade has its own exact binding;
                # do not rewrite restore history or bless an arbitrary new state.
                transition=json.loads(_owned(root/'transition.json').read_text())
                if transition['state'] in ('preparing','transitioning','failed'):
                    source={n:sha(_owned(root/n)) for n in ('instance.json','images.lock.json','selection.json','compose.json')}
                    if transition.get('restoreSourceBinding')!=source:raise ValueError()
                elif transition['state']!=selection['state'] or transition['targetConfigSha256']!=sha(root/'instance.json') or transition['targetLockSha256']!=sha(root/'images.lock.json'):raise ValueError()
            validate_selection(c,root.parent)
        return {'state':j['state'],'phase':'restore','postDDL':j['postDDL']}
    except (ConfigError,OSError,ValueError,KeyError,TypeError,AttributeError):return {'state':'invalid','phase':'restore','postDDL':None}

def require_complete_restore(instance,data_dir):
    lifecycle=restore_lifecycle(instance,data_dir)
    if lifecycle and lifecycle['state'] not in ('installed','disabled'):
        raise ConfigError('Restore failed/incomplete/invalid; ordinary mutation or verification refused. Preserve target and recover verified backup to a strictly NEW target.')

def restore_observation(instance,data_dir):
    lifecycle=restore_lifecycle(instance,data_dir)
    if not lifecycle or lifecycle['state'] in ('installed','disabled'):return None
    infos=runtime.container_infos(instance)
    return {'instance':instance,'status':'restoring' if lifecycle['state']=='transitioning' else 'failed','ready':False,'restore':lifecycle,'services':[{'service':x['Config']['Labels'].get('com.docker.compose.service'),'id':x['Id'],'state':x['State']['Status'],'pid':x['State'].get('Pid',0)} for x in infos]}

def stop_incomplete_restore(instance,data_dir):
    if not restore_observation(instance,data_dir):raise ConfigError('Incomplete restore state required for safe stop.')
    _owned(instance_dir(data_dir,instance),True);runtime.validate_resources(instance)
    infos=runtime.container_infos(instance)
    if any(not runtime.owned_container(x,instance) or not HEX.fullmatch(x['Id']) for x in infos):raise ConfigError('Owned full-ID restore stop required; no adoption.')
    ids=[x['Id'] for x in infos if x['State']['Running']]
    if ids:_checked(['stop',*ids])
    if any(x['State']['Running'] or x['State'].get('Pid',0) for x in runtime.container_infos(instance)):raise ConfigError('Restore safe stop readback failed; preserve failed journal/data.')
    return restore_observation(instance,data_dir)

def _generation(root):
    """Create each new ancestor privately; never adopt or repair old state."""
    root=_owned(root,True);generations=root/'generations'
    try:generations.mkdir(mode=0o700)
    except FileExistsError:_owned(generations,True)
    _owned(generations,True)
    parent=generations/str(time.time_ns());parent.mkdir(mode=0o700)
    _owned(parent,True)
    stage=parent/root.name;stage.mkdir(mode=0o700)
    return _owned(stage,True)

def _pending(root):
    _owned(root,True);journal=json.loads(_owned(root/'transition.json').read_text());stage=Path(journal['stage'])
    relative=stage.relative_to(root)
    if len(relative.parts)!=3 or relative.parts[0]!='generations' or not relative.parts[1].isdigit() or relative.parts[2]!=root.name:raise ConfigError('Pending stage ownership mismatch.')
    for p in (root/'generations',stage.parent,stage):_owned(p,True)
    for name,key in [('instance.json','targetConfigSha256'),('images.lock.json','targetLockSha256')]:
        if sha(_owned(stage/name))!=journal[key]:raise ConfigError('Pending preparation binding mismatch.')
    target=validate_v2(json.loads((stage/'instance.json').read_text()))
    if target['instance']!=root.name:raise ConfigError('Pending instance mismatch.')
    return journal,stage,target

def validate_selection(config,data_dir,storage_root=None):
    """Reject stored Compose drift before pull/up/run/stop or other mutation."""
    try:
        c=validate_v2(config);path=instance_dir(data_dir,c['instance'])
        generation_root=path.parents[2] if path.parents[1].name=='generations' and path.parents[2].name==c['instance'] else path
        root=Path(storage_root or generation_root)
        _owned(path,True);_owned(root,True)
        lock=installed(c,data_dir);images=resolve(lock,c['cliente']['enabled'],registry=c['source']=='registry')
        if json.loads(_owned(path/'instance.json').read_text())!=c:raise ValueError()
        selection=json.loads(_owned(path/'selection.json').read_text())
        expected={'releaseId':c['release']['id'],'lockSha256':c['release']['lockSha256'],'enabled':c['cliente']['enabled'],'roles':list(images)}
        if any(selection.get(k)!=v for k,v in expected.items()) or selection.get('state') not in ('transitioning','installed','disabled'):raise ValueError()
        if _owned(path/'compose.env').read_bytes()!=b'':raise ValueError()
        actual=json.loads(_owned(path/'compose.json').read_text())
        subnet=actual['networks']['local']['ipam']['config'][0]['subnet'] if c['ingress']['mode']=='local-https' else None
        if subnet:
            net=ipaddress.ip_network(subnet)
            if net.version!=4 or not net.is_private or net.prefixlen!=24 or net.overlaps(ipaddress.ip_network(c['subnet'])):raise ValueError()
        description=ingress_v2.compose_description(c,path,images,root,subnet)
        payloads=ingress_v2.private_payloads(c)
        # Activation retains immutable mount sources for unchanged services.
        # Only owned private files in this instance or its exact generations
        # are legal; topology, destinations and all service settings stay exact.
        for service,wanted in description['services'].items():
            observed=actual['services'][service]
            mounts=observed.get('volumes',[]);normalized=[]
            for mount in mounts:
                source,sep,rest=mount.partition(':')
                candidate=Path(source)
                if sep and candidate.is_absolute() and candidate.name in payloads and candidate.parent.name=='private':
                    relative=candidate.relative_to(root)
                    valid=relative.parts==('private',candidate.name) or (len(relative.parts)==5 and relative.parts[0]=='generations' and relative.parts[1].isdigit() and relative.parts[2]==c['instance'] and relative.parts[3]=='private')
                    if not valid:raise ValueError()
                    for parent in candidate.parents:
                        if parent==root:break
                        _owned(parent,True)
                    if _owned(candidate).read_text()!=payloads[candidate.name]:raise ValueError()
                    normalized.append(str(path/'private'/candidate.name)+':'+rest)
                else:normalized.append(mount)
            observed={**observed,'volumes':normalized} if 'volumes' in observed else observed
            if observed!=wanted:raise ValueError()
        if set(actual['services'])!=set(description['services']) or {k:v for k,v in actual.items() if k!='services'}!={k:v for k,v in description.items() if k!='services'}:raise ValueError()
    except (OSError,ValueError,KeyError,TypeError,AttributeError):raise ConfigError('Installed/staged Compose selection/config/ownership drift; no runtime mutation or silent repair.') from None
    return images

def installed(config,data_dir):
    c=validate_v2(config);path=instance_dir(data_dir,c['instance']);p=path/'images.lock.json'
    if not p.exists() and (path/'transition.json').exists():
        j,stage,target=_pending(path)
        if j['state'] not in ('preparing','failed','transitioning') or target!=c:raise ConfigError('Pending lock stage ownership mismatch.')
        p=stage/'images.lock.json'
    _owned(p)
    if sha(p)!=c['release']['lockSha256']:raise ConfigError('Installed lock SHA/config mismatch; external releases are not consulted.')
    lock=validate_lock(json.loads(p.read_text()))
    if lock['releaseId']!=c['release']['id']:raise ConfigError('Installed release/config mismatch.')
    return lock

def preflight(c,data_dir,fresh=False):
    root=instance_dir(data_dir,c['instance'])
    tail=c.get('tailnet')
    if tail and fresh:raise ConfigError('Tailnet requires an installed source; no enrollment or fresh adoption.')
    runtime.preflight(c['instance'],[] if tail else [c['web_port'],c['api_port']],c['subnet'],fresh=fresh,tailnet=tail)
    # Legacy checks do not know the additional client role. Check exact identity too.
    name='axion-parte3-'+c['instance']+'-cliente-1'
    result=runtime.docker(['container','inspect',name],check=False)
    if result.returncode==0:
        info=json.loads(result.stdout)[0]
        if fresh or not runtime.owned_container(info,c['instance']) or info['Config']['Labels'].get('com.docker.compose.service')!='cliente':raise ConfigError('Client container collision; no adoption.')
    if tail:
        infos=runtime.container_infos(c['instance']);_mounts(c,root,infos)
        desc=json.loads(_owned(root/'compose.json').read_text())
        journal=None
        if (root/'transition.json').exists():
            pending=json.loads(_owned(root/'transition.json').read_text())
            if pending.get('state') in ('failed','transitioning') and pending.get('phase')!='preparing':
                journal,stage,target=_pending(root)
                if target['tailnet']!=tail:raise ConfigError('Pending Tailnet identity changed.')
                validate_selection(target,stage.parent,root)
                desc=_source_resources(target,root,stage,journal)
        if journal is None and any(ep.get('NetworkID')=='' for x in infos for ep in x['NetworkSettings']['Networks'].values()):
            installed_config=load_v2(data_dir,c['instance']);validate_selection(installed_config,data_dir)
        _resources(c,desc,infos,journal=journal)
    else:ingress_v2.validate_tls(c['ingress'])
    password=root/'private/db-password'
    if password.exists() and password.read_text()!=c['secrets']['database']:raise ConfigError('Database configuration mismatch before mutation.')

def request(c,path,api=False,data=None,token=None,headers=None):
    origin=c['ingress']['apiOrigin' if api else 'webOrigin'];url=origin.rstrip('/')+path
    if c.get('tailnet'):
        from .tailnet import request as tail_request
        try:r=tail_request(url,c['tailnet'],data=data,token=token,headers=headers,details=True)
        except (OSError,ValueError):raise ConfigError('Strict TLS/public gateway request failed.') from None
        return r['status'],r['body'],r['headers']
    h=dict(headers or {})
    if data is not None:h['Content-Type']='application/json'
    if token:h['Authorization']='Bearer '+token
    req=urllib.request.Request(url,data=data,headers=h)
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=ingress_v2.validate_tls(c['ingress'])),NoRedirect())
    try:
        with opener.open(req,timeout=15) as r:return r.status,r.read(),dict(r.headers)
    except urllib.error.HTTPError as r:return r.code,r.read(),dict(r.headers)
    except (OSError,ValueError):raise ConfigError('Strict TLS/public gateway request failed.') from None

def public_readiness(c):
    code,_,_=request(c,'/health/live')
    if code!=200:raise ConfigError('ERP gateway readback failed.')
    code,_,_=request(c,'/cliente/acceso')
    if c['cliente']['enabled'] and code!=200:raise ConfigError('Client gateway readiness failed; TCP liveness is not readiness.')
    if not c['cliente']['enabled'] and code!=404:raise ConfigError('Disabled client route still exposed.')
    code,_,_=request(c,'/health/ready',api=True)
    if code!=200:raise ConfigError('API authenticated database health failed.')
    return True

def wait_public(c,timeout=45):
    deadline=time.monotonic()+timeout
    while True:
        try:return public_readiness(c)
        except ConfigError:
            if time.monotonic()>=deadline:raise
            time.sleep(0.5)

def status(config,data_dir):
    blocked=restore_observation(config['instance'],data_dir)
    return blocked if blocked is not None else _runtime_status(config,data_dir)

def _runtime_status(config,data_dir):
    c=validate_v2(config);lock=installed(c,data_dir);path=instance_dir(data_dir,c['instance'])
    journal=json.loads((path/'transition.json').read_text()) if (path/'transition.json').exists() else {}
    infos=runtime.container_infos(c['instance']);states=[];wanted=set(runtime.SERVICES)|{'gateway'}|({'cliente'} if c['cliente']['enabled'] else set())
    for x in infos:
        role=x['Config']['Labels'].get('com.docker.compose.service')
        if role in wanted:
            image_role='worker' if role in ('relay','consumer') else role
            if image_role in ROLES and x['Image']!=lock['images'][image_role]['localImageId']:raise ConfigError('Runtime selected image drift.')
            states.append({'service':role,'id':x['Id'],'image':x['Image'],'state':x['State']['Status'],'pid':x['State'].get('Pid',0),'health':x['State'].get('Health',{}).get('Status')})
    ready=journal.get('state') not in ('preparing','failed','transitioning') and {s['service'] for s in states if s['state']=='running' and s['health'] not in ('starting','unhealthy')}==wanted
    if ready:
        try:public_readiness(c)
        except ConfigError:ready=False
    state=journal['state'] if journal.get('state') in ('preparing','failed','transitioning') else ('enabled' if c['cliente']['enabled'] else 'disabled') if ready else 'stopped' if states and all(s['state']!='running' for s in states) else 'degraded'
    return {'instance':c['instance'],'status':state,'ready':ready,'cliente':c['cliente'],'release':c['release'],'services':states,'registry':'local-unpublished' if c['source']=='local-id' else 'registry'}

def verify(config,data_dir):
    require_complete_restore(config['instance'],data_dir)
    return _verify(config,data_dir)

def _verify_restoring(config,data_dir):
    """Private restore-only validation; no public bypass flag/config/env input."""
    lifecycle=restore_lifecycle(config['instance'],data_dir)
    if not lifecycle or lifecycle['state']!='transitioning' or not lifecycle['postDDL']:raise ConfigError('Internal validation requires the actual in-progress post-DDL restore.')
    return _verify(config,data_dir)

def _verify(config,data_dir):
    c=validate_v2(config);validate_selection(c,data_dir);result=_runtime_status(c,data_dir)
    if not result['ready']:raise ConfigError('V2 runtime not ready; preserve journal/data and inspect owned diagnostics.')
    runtime.bootstrap(c,data_dir,'verify')
    credentials=c.get('verificationCredentials',{'userNameOrEmail':'admin','password':c['secrets']['seed']})
    code,raw,_=request(c,'/api/auth/login',api=True,data=json.dumps(credentials).encode())
    if code!=200:raise ConfigError('API login verification failed; no seed/password reset.')
    auth=json.loads(raw);token=auth.get('token') or auth.get('accessToken')
    if not token:raise ConfigError('API login returned no token.')
    code,raw,_=request(c,'/api/productos?pagina=1&tamanoPagina=10',api=True,token=token)
    if code!=200 or not isinstance(json.loads(raw),(dict,list)):raise ConfigError('Authenticated catalog readback failed.')
    result.update(login='verified',catalog='verified',tls='strict-system-ca' if c.get('tailnet') else 'strict-explicit-ca',publicUrls={'web':c['ingress']['webOrigin'],'api':c['ingress']['apiOrigin'],'cliente':c['ingress']['webOrigin']+'cliente/'})
    runtime.write_json(instance_dir(data_dir,c['instance'])/('verify-v2-'+str(time.time_ns())+'.json'),result)
    return result

def _promote(root,stage):
    require_complete_restore(root.name,root.parent)
    for name in ('images.lock.json','instance.json','selection.json','compose.json','compose.env'):
        target=root/(name+'.pending');private_write(target,(stage/name).read_text());os.replace(target,root/name)
    # stable private pointer for explicit legacy SQL/bootstrap primitives
    private=root/'private'
    if not private.exists():private.mkdir(mode=0o700)
    private_write(private/'db-password',(stage/'private/db-password').read_text())

def _transition(c,data_dir,raw,images,*,fresh=False,migrate=True):
    require_complete_restore(c['instance'],data_dir)
    root=instance_dir(data_dir,c['instance']);root.mkdir(parents=True,exist_ok=True,mode=0o700)
    stage=_generation(root)
    private_write(stage/'images.lock.json',raw.decode());runtime.write_json(stage/'instance.json',c)
    selection={'releaseId':c['release']['id'],'lockSha256':c['release']['lockSha256'],'enabled':c['cliente']['enabled'],'roles':list(images),'state':'transitioning'}
    runtime.write_json(stage/'selection.json',selection)
    journal={'schemaVersion':2,'state':'preparing','phase':'preparing','stage':str(stage),'targetLockSha256':sha(stage/'images.lock.json'),'targetConfigSha256':sha(stage/'instance.json'),'migrate':migrate,'fresh':fresh,'started':time.time_ns()}
    source=root/'instance.json'
    if source.exists():journal['legacyUpgrade']=json.loads(_owned(source).read_text()).get('schema')==1
    if (root/'restore-state.json').exists():journal['restoreSourceBinding']={n:sha(_owned(root/n)) for n in ('instance.json','images.lock.json','selection.json','compose.json')}
    runtime.write_json(root/'transition.json',journal)
    return _prepare(c,data_dir,stage,journal,images)

def _prepare(c,data_dir,stage,journal,images):
    require_complete_restore(c['instance'],data_dir)
    root=instance_dir(data_dir,c['instance'])
    try:
        ingress_v2.render({**c,'_instanceRoot':str(root)},stage.parent,images)
        validate_selection(c,stage.parent,root)
        journal.update(state='transitioning',phase='executing');runtime.write_json(root/'transition.json',journal)
    except Exception:
        journal.update(state='failed',phase='preparing',ended=time.time_ns());runtime.write_json(root/'transition.json',journal)
        raise
    return _execute(c,data_dir,stage,journal)

def _checked(args):
    result=runtime.docker(args)
    if result.returncode:raise ConfigError('Endpoint operation failed; retain journal and closed traffic.')
    return result

def _source_resources(c,root,stage,journal):
    """Bind shared lifetime to validated INSTALLED source, never target flags."""
    target=json.loads(_owned(stage/'compose.json').read_text())
    if not journal.get('fresh'):
        source=json.loads(_owned(root/'instance.json').read_text())
        if source.get('schema')==2:validate_selection(source,root.parent)
        else:
            from .config import validate
            validate(source)
        if source['instance']!=c['instance'] or source['subnet']!=c['subnet'] or source.get('tailnet')!=c.get('tailnet'):raise ConfigError('Shared resources require the exact installed source identity.')
        installed_description=json.loads(_owned(root/'compose.json').read_text())
        local_subnet=None if c.get('tailnet') else installed_description['networks']['local']['ipam']['config'][0]['subnet']
        expected=ingress_v2.shared_resources(source,local_subnet)
        if c.get('tailnet'):expected['networks']['ingress']={'name':c['tailnet']['network'],'external':True}
        if any(installed_description.get(k)!=v or target.get(k)!=v for k,v in expected.items()):raise ConfigError('Installed shared description drift; no network/volume adoption or recreation.')
        binding={n:sha(_owned(root/n)) for n in ('instance.json','images.lock.json','compose.json')}
        if 'sourceBinding' in journal and journal['sourceBinding']!=binding:raise ConfigError('Pending installed source binding changed; preserve failed stage.')
        journal['sourceBinding']=binding
    return target

def _tailnet_reservations(c,description,infos,journal):
    """Derive stopped backend reservations from the bound plan or selection, never inspect."""
    j=journal or {}; ready=j.get('topologyReady',False); plan=j.get('endpointPlan')
    backend=description['networks']['backend']['name']; services=description.get('services',{})
    live={x['Config']['Labels']['com.docker.compose.service']:x for x in infos}
    error='Contradictory Tailnet endpoint reservation or recovery identity; no transition.'
    if type(ready) is not bool:raise ConfigError(error)
    prepared=j.get('preparedPostgres')
    if (prepared is not None or j.get('ddlStarted') or j.get('ddlComplete')) and (
        not isinstance(prepared,str) or not HEX.fullmatch(prepared) or live.get('postgres',{}).get('Id')!=prepared
    ):raise ConfigError(error)
    if j.get('ddlStarted') and not j.get('ddlComplete'):raise ConfigError('Interrupted DDL requires explicit diagnosis; no automatic replay or rollback.')
    if ready and j.get('legacyUpgrade') and not plan:raise ConfigError(error)
    by_role={}; ids=set();ips=set();net=ipaddress.ip_network(c['subnet'])
    pool={str(net.network_address+n) for n in range(128,254)}
    if plan is not None and not isinstance(plan,list):raise ConfigError(error)
    for m in plan or []:
        if (not isinstance(m,dict) or set(m)!={'id','role','ip','aliases','state'}
            or not isinstance(m['id'],str) or not HEX.fullmatch(m['id']) or m['id'] in ids
            or not isinstance(m['role'],str) or m['role'] not in set(runtime.SERVICES)|{'bootstrap','cliente'} or m['role'] in by_role
            or not isinstance(m['ip'],str) or m['ip'] not in pool or m['ip'] in ips
            or m['state'] not in ('pending','disconnected','connected') or ready and m['state']!='connected'
            or m['aliases']!=sorted({m['role'],f"axion-parte3-{c['instance']}-{m['role']}-1"})):raise ConfigError(error)
        by_role[m['role']]=m;ids.add(m['id']);ips.add(m['ip'])
    if plan and (set(by_role)-live.keys() or not ready and set(by_role)!=set(live)-{'gateway'}):raise ConfigError(error)
    reservations={}
    for role,x in live.items():
        if role=='gateway':continue
        ident=x['Id']; labels=x['Config']['Labels'];m=by_role.get(role);ep=x['NetworkSettings']['Networks'].get(backend)
        ipam=(ep or {}).get('IPAMConfig') or {}; observed=ipam.get('IPv4Address') if isinstance(ipam,dict) else None
        if m and m['id']==ident:
            if m['state']=='connected' or ep is not None and ep.get('NetworkID')=='':
                if ep is None or observed!=m['ip'] or sorted(set(ep.get('Aliases') or []))!=m['aliases'] or x['State']['Running'] and ep.get('IPAddress')!=m['ip']:raise ConfigError(error)
                reservations[ident]=m['ip']
            continue
        if ident in ids or (m and not ready):raise ConfigError(error)
        replacement=ready and (bool(plan) or j.get('legacyUpgrade'))
        if replacement or ep is not None and ep.get('NetworkID')=='':
            spec=services.get(role,{})
            ip=spec.get('networks',{}).get('backend',{}).get('ipv4_address')
            source=spec.get('labels',{})
            if (not ip or observed!=ip or not spec.get('image') or x['Config'].get('Image')!=spec['image']
                or not source.get('axion.parte3.source') or any(labels.get(k)!=v for k,v in source.items())
                or replacement and (not j.get('stage') or labels.get('com.docker.compose.project.config_files')!=str(Path(j['stage'])/'compose.json'))
                or x['State']['Running'] and ep.get('IPAddress')!=ip):raise ConfigError(error)
            reservations[ident]=ip
    return reservations

def _resources(c,description,infos,prior=None,allow_missing_local=False,*,journal=None):
    """Selected live metadata, not credential-bearing inspect/config dumps."""
    from .tailnet import attest_ingress, attest_bridge, shell_networks
    project='axion-parte3-'+c['instance'];out={};ids={x['Id'] for x in infos};shells=None
    if c.get('tailnet'):
        tail=c['tailnet'];expected=ingress_v2.shared_resources(c,None)
        expected['networks']['ingress']={'name':tail['network'],'external':True}
        if any(description.get(k)!=v for k,v in expected.items()):raise ConfigError('Tailnet shared description drift; no adoption.')
        reservations=_tailnet_reservations(c,description,infos,journal)
        shells=shell_networks()
        out['ingress']=attest_ingress(tail,infos,shells)
    for key,wanted in description['networks'].items():
        if key=='ingress' and c.get('tailnet'):continue
        probe=runtime.docker(['network','inspect',wanted['name']],check=False)
        if probe.returncode:
            if key=='local' and allow_missing_local and key not in (prior or {}):continue
            raise ConfigError('Shared network absent; no recreation recovery.')
        value=json.loads(probe.stdout)[0];labels=value.get('Labels') or {}
        custom={k:v for k,v in labels.items() if not k.startswith('com.docker.compose.')}
        subnets=[x.get('Subnet') for x in value.get('IPAM',{}).get('Config',[])]
        if value['Name']!=wanted['name'] or value.get('Driver')!='bridge' or value.get('Internal',False)!=wanted.get('internal',False) or value.get('EnableIPv6',False) or value.get('Options') or subnets!=[wanted['ipam']['config'][0]['subnet']] or custom!=wanted['labels'] or labels.get('com.docker.compose.project')!=project or labels.get('com.docker.compose.network')!=key or set(value.get('Containers',{}))-ids:raise ConfigError('Foreign/drifted shared network; stop before effects.')
        if shells is not None:attest_bridge(value,infos,shells,reservations=reservations)
        out[key]={'id':value['Id'],'labels':labels,'subnets':subnets,'internal':value.get('Internal',False)}
    wanted=description['volumes']['postgres'];value=json.loads(_checked(['volume','inspect',wanted['name']]).stdout)[0];labels=value.get('Labels') or {}
    if value['Name']!=wanted['name'] or value.get('Driver')!='local' or value.get('Options') or {k:v for k,v in labels.items() if not k.startswith('com.docker.compose.')}!=wanted['labels'] or labels.get('com.docker.compose.project')!=project or labels.get('com.docker.compose.volume')!='postgres':raise ConfigError('Foreign/drifted persistent volume; no replacement permitted.')
    out['postgresVolume']={'name':value['Name'],'mountpoint':value['Mountpoint'],'labels':labels}
    if prior and any(out.get(k)!=v for k,v in prior.items()):raise ConfigError('Shared resource identity changed during transition.')
    return out

def _mounts(c,root,infos):
    project='axion-parte3-'+c['instance'];roles=set();allowed={project+'-'+k for k in ('backend','local')}
    tail=c.get('tailnet');ids=set()
    for x in infos:
        role=x['Config']['Labels'].get('com.docker.compose.service')
        networks=x.get('NetworkSettings',{}).get('Networks',{});cid=x.get('Id','')
        admitted=allowed
        if tail:
            admitted={project+'-backend'}|({tail['network']} if role in ('web','api','cliente') else set())
            mode=x.get('HostConfig',{}).get('NetworkMode')
            if role=='gateway':
                if mode!='container:'+tail['container'] or networks:raise ConfigError('Tailnet gateway namespace drift.')
            elif mode!=project+'-backend' or (x.get('State',{}).get('Running') and set(networks)!=admitted):raise ConfigError('Tailnet endpoint topology drift.')
        if not runtime.owned_container(x,c['instance']) or role in roles or role not in set(runtime.SERVICES)|{'bootstrap','gateway','cliente'} or set(networks)-admitted:raise ConfigError('Foreign/duplicate endpoint ownership or network; no adoption.')
        if tail and (not HEX.fullmatch(cid) or cid in ids or cid==tail['container']):raise ConfigError('Exact Tailnet service identity required.')
        ids.add(cid)
        roles.add(role)
        for dest,kind,source in ([('/var/lib/postgresql/data','volume',project+'_postgres')] if role=='postgres' else [('/var/lib/rabbitmq','bind',str(root/'broker'))] if role=='rabbitmq' else []):
            matches=[m for m in x.get('Mounts',[]) if m['Destination']==dest]
            if len(matches)!=1 or matches[0]['Type']!=kind or not matches[0].get('RW') or matches[0].get('Name' if kind=='volume' else 'Source')!=source:raise ConfigError('Persistent mount/single-writer safety unknown; no shell replacement.')
    for source,role in ((project+'_postgres','postgres'),(str(root/'broker'),'rabbitmq')):
        consumers=set(_checked(['ps','-aq','--no-trunc','--filter','volume='+source]).stdout.decode().split())
        own={x['Id'] for x in infos if x['Config']['Labels'].get('com.docker.compose.service')==role}
        if consumers-own:raise ConfigError('Foreign persistent store consumer; no concurrent writers or adoption.')
    storage=root/'storage'
    if storage.exists() and any(p.name not in ('keys','uploads','cliente-keys') or p.is_symlink() or not p.is_dir() for p in storage.iterdir()):raise ConfigError('Unexpected persistent storage outside known preserved mounts.')

def _handoff(c,root,description,journal):
    """One journaled endpoint owner; Compose sees stable shared descriptions.

    Move stopped legacy endpoints outside ALL fixed reservations, restoring
    explicit IPAM and aliases. Never leave a deliberately disconnected shell
    for a competing network-recreation reconciler. No resource removal.
    """
    infos=runtime.container_infos(c['instance']);_mounts(c,root,infos)
    prior=journal.get('sharedResources');journal['sharedResources']=_resources(c,description,infos,prior,journal=journal)
    network=description['networks']['backend']['name']
    if 'endpointPlan' not in journal:
        used={ep.get('IPAddress') or (ep.get('IPAMConfig') or {}).get('IPv4Address') for x in infos for ep in x.get('NetworkSettings',{}).get('Networks',{}).values()}
        net=ipaddress.ip_network(c['subnet']);available=[str(net.network_address+n) for n in range(128,254) if str(net.network_address+n) not in used]
        plan=[]
        for x in infos:
            if c.get('tailnet') and x['Config']['Labels']['com.docker.compose.service']=='gateway':continue
            ep=x.get('NetworkSettings',{}).get('Networks',{}).get(network)
            if ep is None:raise ConfigError('Legacy source endpoint absent before handoff; explicit recovery plan required.')
            if not available:raise ConfigError('No unreserved endpoint handoff space.')
            role=x['Config']['Labels']['com.docker.compose.service'];canonical={role,x.get('Name','').lstrip('/')}
            aliases=sorted(canonical if c.get('tailnet') else set(ep.get('Aliases') or [])|canonical)
            plan.append({'id':x['Id'],'role':role,'ip':available.pop(0),'aliases':[a for a in aliases if a],'state':'pending'})
        journal['endpointPlan']=plan;runtime.write_json(root/'transition.json',journal)

    live=[x['Id'] for x in infos if x['State']['Running']]
    if live:_checked(['stop',*live])
    infos=runtime.container_infos(c['instance'])
    if any(x['State']['Running'] or x['State'].get('Pid',0) for x in infos):raise ConfigError('Endpoint owners failed quiescence readback.')
    if c.get('tailnet'):_mounts(c,root,infos);_resources(c,description,infos,journal['sharedResources'],journal=journal)
    if journal.get('topologyReady'):return
    for move in journal['endpointPlan']:
        x=next((x for x in runtime.container_infos(c['instance']) if x['Id']==move['id']),None)
        if x is None:raise ConfigError('Planned endpoint shell missing; no blind topology recovery.')
        ep=x['NetworkSettings']['Networks'].get(network)
        def aliases_match(endpoint):
            wanted=set(move['aliases']);observed=set(endpoint.get('Aliases') or [])
            return wanted==observed if c.get('tailnet') else wanted<=observed
        if ep and (ep.get('IPAMConfig') or {}).get('IPv4Address')==move['ip'] and aliases_match(ep):move['state']='connected';continue
        if ep:
            _checked(['network','disconnect','-f',network,x['Id']]);move['state']='disconnected';runtime.write_json(root/'transition.json',journal)
        elif move['state']!='disconnected':raise ConfigError('Unexpected disconnected source endpoint; no blind reconnect.')
        _checked(['network','connect','--ip',move['ip'],*[v for a in move['aliases'] for v in ('--alias',a)],network,x['Id']])
        observed=next(x for x in runtime.container_infos(c['instance']) if x['Id']==move['id'])['NetworkSettings']['Networks'].get(network,{})
        if (observed.get('IPAMConfig') or {}).get('IPv4Address')!=move['ip'] or not aliases_match(observed):raise ConfigError('Endpoint IPAM/aliases handoff readback failed.')
        move['state']='connected';runtime.write_json(root/'transition.json',journal)
    if c.get('tailnet'):
        infos=runtime.container_infos(c['instance']);_mounts(c,root,infos);_resources(c,description,infos,journal['sharedResources'],journal=journal)
    journal['topologyReady']=True;runtime.write_json(root/'transition.json',journal)

def _graph(c,root,description,roles,journal):
    infos=runtime.container_infos(c['instance']);_mounts(c,root,infos)
    journal['sharedResources']=_resources(c,description,infos,journal.get('sharedResources'),allow_missing_local=True,journal=journal)
    found={x['Config']['Labels']['com.docker.compose.service']:x for x in infos}
    for role in roles:
        x=found.get(role)
        if not x or not x['State']['Running']:raise ConfigError('Selected graph service missing/not running.')
        wanted=description['services'][role];actual=x['NetworkSettings']['Networks']
        if c.get('tailnet') and role=='gateway':
            if actual or wanted.get('network_mode')!='container:'+c['tailnet']['container']:raise ConfigError('Tailnet gateway namespace drift.')
            continue
        wanted=wanted['networks']
        if set(actual)!={description['networks'][k]['name'] for k in wanted}:raise ConfigError('Selected graph membership drift.')
        for key,opts in wanted.items():
            ep=actual[description['networks'][key]['name']];ip=opts.get('ipv4_address')
            if ep.get('NetworkID')!=journal['sharedResources'][key]['id'] or role not in (ep.get('Aliases') or []) or (ip and (ep.get('IPAddress')!=ip or (ep.get('IPAMConfig') or {}).get('IPv4Address')!=ip)):raise ConfigError('Selected graph IPAM/address/alias readback failed.')
    pg=found['postgres']['Id']
    if journal.get('preparedPostgres') and pg!=journal['preparedPostgres']:raise ConfigError('Prepared PostgreSQL was incidentally replaced.')
    journal['preparedPostgres']=pg;journal.setdefault('graphReadbacks',[]).append({'roles':roles,'postgres':pg,'epoch':time.time_ns()});runtime.write_json(root/'transition.json',journal)

def _execute(c,data_dir,stage,journal):
    require_complete_restore(c['instance'],data_dir)
    root=instance_dir(data_dir,c['instance']);stage_parent=stage.parent
    validate_selection(c,stage_parent,root)
    if c.get('tailnet'):
        if journal.get('topologyReady') and journal.get('stage')!=str(stage):raise ConfigError('Tailnet recovery stage mismatch; no transition.')
        description=_source_resources(c,root,stage,journal)
        infos=runtime.container_infos(c['instance']);_mounts(c,root,infos)
        _resources(c,description,infos,journal.get('sharedResources'),journal=journal)
    try:
        description=_source_resources(c,root,stage,journal)
        if journal.get('legacyUpgrade'):_handoff(c,root,description,journal)
        else:
            infos=runtime.container_infos(c['instance']);_mounts(c,root,infos)
            if c.get('tailnet'):journal['sharedResources']=_resources(c,description,infos,journal.get('sharedResources'),journal=journal)
            gate=[x['Id'] for x in infos if x['State']['Running'] and x['Config']['Labels'].get('com.docker.compose.service')=='gateway']
            if gate:_checked(['stop',*gate])
        recreate=['--force-recreate'] if journal.get('legacyUpgrade') and not journal.get('preparedPostgres') else []
        if c.get('tailnet') and journal.get('preparedPostgres'):
            # A normal up can still replace the admitted ID on config drift.
            recreate=['--no-recreate']
        runtime.compose(c,stage_parent,['up','-d','--no-deps','--no-build',*recreate,'--wait','--wait-timeout','120','postgres'])
        _graph(c,root,description,['postgres'],journal)
        if journal['migrate'] and not journal.get('ddlComplete'):
            if journal.get('ddlStarted'):raise ConfigError('Interrupted DDL requires explicit diagnosis; no automatic replay or rollback.')
            journal['ddlStarted']=True;runtime.write_json(root/'transition.json',journal)
            runtime.bootstrap(c,stage_parent,'migrate');runtime.grant_runtime(c,stage_parent)
            if journal['fresh']:runtime.bootstrap(c,stage_parent,'seed')
            journal['ddlComplete']=True;runtime.write_json(root/'transition.json',journal)
        runtime.bootstrap(c,stage_parent,'verify')
        services=[s for s in runtime.SERVICES if s!='postgres']+(['cliente'] if c['cliente']['enabled'] else [])
        runtime.compose(c,stage_parent,['up','-d','--no-deps','--no-build','--wait','--wait-timeout','240',*services])
        _graph(c,root,description,['postgres',*services],journal)
        runtime.compose(c,stage_parent,['up','-d','--no-deps','--no-build','--wait','--wait-timeout','60','gateway'])
        _graph(c,root,description,['postgres',*services,'gateway'],journal)
        # Verify real TLS and authenticated API before promoting any active selection files.
        wait_public(c)
        prior=journal['state'];journal['state']='installed' if c['cliente']['enabled'] else 'disabled'
        runtime.write_json(stage/'selection.json',{**json.loads((stage/'selection.json').read_text()),'state':journal['state']})
        # verify expects installed paths, but stage contains the exact candidate selection.
        result=verify(c,stage_parent)
        if not c['cliente']['enabled']:
            clients=[x['Id'] for x in runtime.container_infos(c['instance']) if x['State']['Running'] and x['Config']['Labels'].get('com.docker.compose.service')=='cliente']
            if clients:runtime.docker(['stop',*clients])
        _promote(root,stage);journal['ended']=time.time_ns();runtime.write_json(root/'transition.json',journal)
        return result
    except Exception:
        journal['state']='failed';journal['ended']=time.time_ns();runtime.write_json(root/'transition.json',journal)
        gates=[x['Id'] for x in runtime.container_infos(c['instance']) if x['State']['Running'] and x['Config']['Labels'].get('com.docker.compose.service')=='gateway']
        if gates:runtime.docker(['stop',*gates],check=False)
        raise

def install(config,data_dir,release_lock):
    c=validate_v2(config);root=instance_dir(data_dir,c['instance'])
    if root.exists():raise ConfigError('Fresh target exists; recover matching private config, never regenerate.')
    preflight(c,data_dir,True);raw=Path(release_lock).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=c['release']['lockSha256']:raise ConfigError('Fresh selected lock binding mismatch.')
    images=prepare_images(json.loads(raw),c['cliente']['enabled'],c['source'])
    return _transition(c,data_dir,raw,images,fresh=True)

def up(config,data_dir):
    require_complete_restore(config['instance'],data_dir)
    c=validate_v2(config);root=instance_dir(data_dir,c['instance']);preflight(c,data_dir)
    journal=json.loads((root/'transition.json').read_text()) if (root/'transition.json').exists() else {}
    if journal.get('state') in ('preparing','transitioning','failed'):
        journal,stage,target=_pending(root);preflight(target,data_dir)
        if journal.get('phase')=='preparing':
            images=prepare_images(json.loads((stage/'images.lock.json').read_text()),target['cliente']['enabled'],target['source'])
            return _prepare(target,data_dir,stage,journal,images)
        validate_selection(target,stage.parent,root)
        prepare_images(json.loads((stage/'images.lock.json').read_text()),target['cliente']['enabled'],target['source'])
        if journal.get('activationOnly'):return _activate(target,data_dir,stage,journal)
        return _execute(target,data_dir,stage,journal)
    lock=installed(c,data_dir);validate_selection(c,data_dir);prepare_images(lock,c['cliente']['enabled'],c['source'])
    runtime.compose(c,data_dir,['up','-d','--no-build','--wait','--wait-timeout','240',*runtime.SERVICES,*(['cliente'] if c['cliente']['enabled'] else []),'gateway'])
    wait_public(c)
    return verify(c,data_dir)

def validate_backup(config,data_dir,receipt):
    require_complete_restore(config['instance'],data_dir)
    root=instance_dir(data_dir,config['instance'])
    scope='two-databases+uploads+keys+config+cold-broker-messages'
    try:
        _owned(root,True)
        # Bind to the installed SOURCE, never to CLI-adjusted TARGET flags.
        source_raw=_owned(root/'instance.json').read_bytes();lock_raw=_owned(root/'images.lock.json').read_bytes()
        source=json.loads(source_raw);source_lock=json.loads(lock_raw)
        if source['instance']!=config['instance']:raise ValueError()
        if source['schema']==2:installed(source,data_dir)
        elif source['schema']==1:
            from .config import validate
            validate(source)
            if source_lock['schemaVersion']!=1 or source_lock['platform']!='linux/amd64' or set(source_lock['images'])!=set(runtime.IMAGE_SERVICES):raise ValueError()
            runtime.image_references(source_lock,registry=source['source']=='registry')
        else:raise ValueError()
        receipt=_owned(Path(receipt).absolute())
        if root/'backups' not in receipt.parents:raise ValueError()
        r=json.loads(receipt.read_text());archive=_owned(Path(r['archive']));key=_owned(Path(r['keyFile']))
        manifest2=r.get('schemaVersion')==2 and r.get('producer')=='parte3.backup_v2'
        if manifest2:
            from .backup_v2 import SCOPE
            expected_scope=SCOPE
        else:
            if 'schemaVersion' in r or 'producer' in r:raise ValueError()
            expected_scope=scope
        if not archive.is_absolute() or root/'backups' not in archive.parents or sha(archive)!=r['sha256'] or key!=Path(data_dir).resolve()/'.backup-key' or r['scope']!=expected_scope:raise ValueError()
        for handle in (receipt,archive):
            for parent in handle.parents:
                if parent==root:break
                _owned(parent,True)
        _owned(key.parent,True)
        from .backup import run_cipher
        plain=root/('backup-check-'+str(time.time_ns())+'.tar')
        fd=os.open(plain,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.close(fd)
        try:
            run_cipher(['-d','-pass','file:'+str(key),'-in',str(archive),'-out',str(plain)])
            with tarfile.open(plain) as tar:
                if manifest2:
                    from .backup_v2 import validate_tar
                    if source['schema']!=2:raise ValueError()
                    selection_raw=_owned(root/'selection.json').read_bytes()
                    manifest=validate_tar(tar,source_raw,lock_raw,selection_raw)
                    if r.get('source')!=manifest['source'] or r.get('activation')!=manifest['activation']:raise ValueError()
                    return True
                members={}
                for member in tar.getmembers():
                    p=Path(member.name)
                    if not member.name or p.is_absolute() or '..' in p.parts or str(p)!=member.name or member.name in members or not(member.isfile() or member.isdir()):raise ValueError()
                    members[member.name]=member
                if not members.get('manifest.json') or not members['manifest.json'].isfile():raise ValueError()
                manifest=json.load(tar.extractfile('manifest.json'))
                contract={'schemaVersion':1,'scope':scope,'tailnetIdentity':'EXCLUDED','platform':'linux/amd64','brokerNodeName':'rabbit@axion-broker'}
                if set(manifest)!=set(contract)|{'files'} or any(manifest.get(k)!=v for k,v in contract.items()):raise ValueError()
                hashes=manifest['files']
                regular={n for n,m in members.items() if m.isfile() and n!='manifest.json'}
                if not isinstance(hashes,dict) or set(hashes)!=regular:raise ValueError()
                required={'axion_app.dump','axion_identity.dump','instance.json','images.lock.json','private/db-password','private/bootstrap.json','private/api.json','private/web.json','private/relay.json','private/consumer.json','private/rabbitmq.conf','private/definitions.json','broker/.erlang.cookie'}
                directories={'storage','storage/keys','storage/uploads','broker','private'}
                if source['schema']==2:required|={'private/cliente.json','private/Caddyfile'};directories.add('storage/cliente-keys')
                if not required<=regular or any(n not in members or not members[n].isdir() for n in directories):raise ValueError()
                # Only the producer's supported payload trees and fixed files.
                top={'axion_app.dump','axion_identity.dump','instance.json','images.lock.json','manifest.json'}
                if any(n not in top and Path(n).parts[0] not in ('storage','broker','private') for n in members):raise ValueError()
                for name,digest in hashes.items():
                    if not isinstance(digest,str) or len(digest)!=64 or any(ch not in '0123456789abcdef' for ch in digest):raise ValueError()
                    if hashlib.sha256(tar.extractfile(name).read()).hexdigest()!=digest:raise ValueError()
                for name in ('axion_app.dump','axion_identity.dump'):
                    if members[name].size<=5 or tar.extractfile(name).read(5)!=b'PGDMP':raise ValueError()
                if tar.extractfile('instance.json').read()!=source_raw or tar.extractfile('images.lock.json').read()!=lock_raw:raise ValueError()
                if tar.extractfile('private/db-password').read()!=source['secrets']['database'].encode():raise ValueError()
                for name in required:
                    if name.startswith('private/') and name.endswith('.json') and not isinstance(json.load(tar.extractfile(name)),dict):raise ValueError()
        finally:
            plain.unlink()
    except (OSError,ValueError,KeyError,TypeError,AttributeError,tarfile.TarError):raise ConfigError('Upgrade requires a real verified matching private backup archive and receipt.') from None
    return True

def upgrade(config,data_dir,release_lock,enabled,backup_receipt):
    require_complete_restore(config['instance'],data_dir)
    if type(enabled) is not bool:raise ConfigError('Upgrade requires explicit cliente enabled/disabled.')
    validate_backup(config,data_dir,backup_receipt)
    c=copy.deepcopy(config);raw=Path(release_lock).read_bytes();lock=validate_lock(json.loads(raw))
    # v1 local upgrades must supply their explicit HTTPS ingress before entering this API.
    c['schema']=2;c['release']={'id':lock['releaseId'],'lockSha256':hashlib.sha256(raw).hexdigest()};c['cliente']={'enabled':enabled,'pathBase':'/cliente'}
    validate_v2(c);preflight(c,data_dir)
    prior=json.loads((instance_dir(data_dir,c['instance'])/'instance.json').read_text())
    if prior.get('tailnet')!=c.get('tailnet'):raise ConfigError('Upgrade may not replace or attach a Tailnet identity.')
    if c==prior:return {**verify(c,data_dir),'noop':True}
    images=prepare_images(lock,enabled,c['source'])
    root=instance_dir(data_dir,c['instance'])
    if (root/'transition.json').exists():
        pending=json.loads(_owned(root/'transition.json').read_text())
        if pending.get('state') in ('preparing','transitioning','failed'):
            journal,stage,target=_pending(root)
            if target!=c or journal.get('activationOnly'):raise ConfigError('Recovery must match the original bound target; no new transition over failed state.')
            if journal.get('phase')=='preparing':return _prepare(c,data_dir,stage,journal,images)
            return _execute(c,data_dir,stage,journal)
    return _transition(c,data_dir,raw,images,migrate=True)

def set_cliente(config,data_dir,enabled):
    require_complete_restore(config['instance'],data_dir)
    c=copy.deepcopy(validate_v2(config));lock=installed(c,data_dir);preflight(c,data_dir);validate_selection(c,data_dir)
    if type(enabled) is not bool:raise ConfigError('Explicit activation boolean required.')
    if c['cliente']['enabled']==enabled:return {**status(c,data_dir),'noop':True}
    c['cliente']['enabled']=enabled;images=prepare_images(lock,enabled,c['source'])
    root=instance_dir(data_dir,c['instance']);stage=_generation(root);stage_parent=stage.parent
    ingress_v2.render({**c,'_instanceRoot':str(root)},stage_parent,images)
    effective=json.loads((stage/'compose.json').read_text());prior=json.loads((root/'compose.json').read_text())
    for service,value in prior['services'].items():
        if service not in ('gateway','cliente'):effective['services'][service]=value
    runtime.write_json(stage/'compose.json',effective)
    for name in ('images.lock.json','compose.env'):private_write(stage/name,(root/name).read_text())
    runtime.write_json(stage/'instance.json',c)
    runtime.write_json(stage/'selection.json',{'releaseId':c['release']['id'],'lockSha256':c['release']['lockSha256'],'enabled':enabled,'roles':list(images),'state':'transitioning'})
    journal={'schemaVersion':2,'state':'transitioning','activationOnly':True,'stage':str(stage),'targetLockSha256':sha(stage/'images.lock.json'),'targetConfigSha256':sha(stage/'instance.json'),'started':time.time_ns()}
    if (root/'restore-state.json').exists():journal['restoreSourceBinding']={n:sha(_owned(root/n)) for n in ('instance.json','images.lock.json','selection.json','compose.json')}
    runtime.write_json(root/'transition.json',journal)
    return _activate(c,data_dir,stage,journal)

def _activate(c,data_dir,stage,journal):
    require_complete_restore(c['instance'],data_dir)
    root=instance_dir(data_dir,c['instance']);enabled=c['cliente']['enabled']
    validate_selection(c,stage.parent,root)
    try:
        # Enabled candidate first passes process liveness, then the gateway/public route.
        if enabled:runtime.compose(c,stage.parent,['up','-d','--no-deps','--no-build','--wait','--wait-timeout','120','cliente'])
        runtime.compose(c,stage.parent,['up','-d','--no-deps','--no-build','--wait','--wait-timeout','60','gateway'])
        wait_public(c)
        if not enabled:
            clients=[x['Id'] for x in runtime.container_infos(c['instance']) if x['State']['Running'] and x['Config']['Labels'].get('com.docker.compose.service')=='cliente']
            if clients:runtime.docker(['stop',*clients])
        result=verify(c,stage.parent)
        journal['state']='installed' if enabled else 'disabled';journal['ended']=time.time_ns()
        runtime.write_json(stage/'selection.json',{**json.loads((stage/'selection.json').read_text()),'state':journal['state']})
        _promote(root,stage);runtime.write_json(root/'transition.json',journal)
        return result
    except Exception:
        journal['state']='failed';journal['ended']=time.time_ns();runtime.write_json(root/'transition.json',journal)
        gates=[x['Id'] for x in runtime.container_infos(c['instance']) if x['State']['Running'] and x['Config']['Labels'].get('com.docker.compose.service')=='gateway']
        if gates:runtime.docker(['stop',*gates],check=False)
        raise

def stop(config,data_dir):
    if restore_observation(config['instance'],data_dir):return stop_incomplete_restore(config['instance'],data_dir)
    installed(config,data_dir);runtime.validate_resources(config['instance'])
    if config.get('tailnet'):preflight(config,data_dir)
    ids=[x['Id'] for x in runtime.container_infos(config['instance']) if x['State']['Running']]
    if ids:runtime.docker(['stop',*ids])
    return status(config,data_dir)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
