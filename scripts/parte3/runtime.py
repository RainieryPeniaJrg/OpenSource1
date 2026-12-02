"""Scoped Docker orchestration. Registry/runtime path needs Python + Docker only."""
import base64
import copy
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import time
from .config import ConfigError, validate, private_write, instance_dir
from .release import create_context

ROOT=Path(__file__).resolve().parents[2]
SERVICES=['postgres','api','web','rabbitmq','relay','consumer']

def clean_environment():
    # AXION_* are generated interpolation inputs, not operator overrides. Keep
    # Docker transport options intact; CLI-only options (e.g. AXION_BUILDER)
    # are consumed by axion.py before crossing this subprocess boundary.
    prefixes=('AXION_','COMPOSE_','ASPNETCORE_','DOTNET_FORWARDEDHEADERS','ConnectionStrings__','Jwt__','UserSeed__','Database__','ReverseProxy__','PublicUrls__','RabbitMq__','Api__')
    return {k:v for k,v in os.environ.items() if not k.startswith(prefixes)}

def check_ports(ports, owned=()):
    for port in ports:
        if port in owned:continue
        with socket.socket() as s:
            try:s.bind(('127.0.0.1',port))
            except OSError:raise ConfigError(f'Port {port} is occupied; no foreign process stopped.') from None

def owned_container(info,instance):
    labels=info.get('Config',{}).get('Labels',{}) or {}
    return labels.get('com.docker.compose.project')=='axion-parte3-'+instance and labels.get('axion.parte3.owner')==instance

def docker(args, *, stdin=None, check=True):
    p=subprocess.run(['docker',*args],input=stdin,capture_output=True,env=clean_environment())
    if check and p.returncode:
        folder=ROOT/'.local/parte3/runtime-errors';folder.mkdir(parents=True,exist_ok=True,mode=0o700)
        log=folder/(str(time.time_ns())+'.log')
        private_write(log,p.stderr.decode(errors='replace'))
        raise ConfigError('Docker operation failed: '+args[0]+'; private diagnostic '+str(log)+'. No credentials changed.')
    return p

def container_infos(instance):
    ids=docker(['ps','-aq','--filter','label=com.docker.compose.project=axion-parte3-'+instance]).stdout.decode().split()
    if not ids:return []
    values=json.loads(docker(['inspect',*ids]).stdout)
    # Existing dedicated TS carries its earlier immutable bootstrap labels and is adopted separately.
    for x in values:
        if not owned_container(x,instance) and x['Config'].get('Labels',{}).get('axion.parte3.scope')!='tailnet':
            raise ConfigError('Project name collision with non-owned container.')
    return [x for x in values if owned_container(x,instance)]

def network_inventory():
    ids=docker(['network','ls','-q']).stdout.decode().split()
    values=json.loads(docker(['network','inspect',*ids]).stdout) if ids else []
    nets=[]
    for x in values:
        for cfg in x.get('IPAM',{}).get('Config',[]) or []:
            if cfg.get('Subnet'):nets.append((x['Name'],ipaddress.ip_network(cfg['Subnet'])))
    if shutil.which('ip'):
        p=subprocess.run(['ip','-j','-4','route','show'],capture_output=True)
        if p.returncode==0:
            for row in json.loads(p.stdout):
                if row.get('dst') not in (None,'default'):
                    nets.append(('route',ipaddress.ip_network(row['dst'],strict=False)))
    return nets

def choose_subnet(instance, exclude=()):
    nets=network_inventory()+[('reserved',ipaddress.ip_network(value)) for value in exclude]
    # Retained install/restore labs must not force global Docker pool changes or
    # deletion after the preferred small pool is full. Every candidate still
    # passes the same live route/network/reservation overlap check.
    candidates=(ipaddress.ip_network(f'172.16.{i}.0/24') for i in range(231,256))
    fallback=ipaddress.ip_network('10.240.0.0/12').subnets(new_prefix=24)
    import itertools
    for value in itertools.chain(candidates,fallback):
        if not any(value.overlaps(x) for _,x in nets if x.version==4):return str(value)
    raise ConfigError('No non-overlapping owned subnet available.')

def validate_resources(instance, *, fresh=False, tailnet=None):
    """Check exact effective names, not just project-filtered discovery.

    Existing data is never adopted or relabelled. A fresh install/restore has no
    private config proving compatibility, so even a correctly labelled volume
    must be recovered explicitly rather than initialized with new credentials.
    """
    project='axion-parte3-'+instance
    volumes=set(docker(['volume','ls','-q']).stdout.decode().split())
    name=project+'_postgres'
    if name in volumes:
        info=json.loads(docker(['volume','inspect',name]).stdout)[0]
        labels=info.get('Labels') or {}
        expected={'axion.parte3.owner':instance,'com.docker.compose.project':project,'com.docker.compose.volume':'postgres'}
        if any(labels.get(k)!=v for k,v in expected.items()):
            raise ConfigError('Volume name collision with non-owned resource; no data adopted.')
        if fresh:raise ConfigError('Existing volume without matching configuration; restore private config first.')
    if fresh:
        labelled=docker(['volume','ls','-q','--filter','label=com.docker.compose.project='+project]).stdout.decode().split()
        if any(v!=(tailnet or {}).get('state_volume') for v in labelled):
            raise ConfigError('Existing volume without matching configuration; restore private config first.')
    networks=set(docker(['network','ls','--format','{{.Name}}']).stdout.decode().split())
    for key in ('backend','local'):
        name=project+'-'+key
        if name not in networks:continue
        info=json.loads(docker(['network','inspect',name]).stdout)[0]
        labels=info.get('Labels') or {}
        expected={'axion.parte3.owner':instance,'com.docker.compose.project':project,'com.docker.compose.network':key}
        if any(labels.get(k)!=v for k,v in expected.items()):
            raise ConfigError('Network name collision with non-owned resource; no adoption.')
        if fresh:raise ConfigError('Fresh target already has an owned network; matching configuration required.')
    names=set(docker(['ps','-a','--format','{{.Names}}']).stdout.decode().split())
    for service in SERVICES+['bootstrap','gateway']:
        name=project+'-'+service+'-1'
        if name not in names:continue
        info=json.loads(docker(['inspect',name]).stdout)[0]
        if not owned_container(info,instance) or info['Config']['Labels'].get('com.docker.compose.service')!=service:
            raise ConfigError('Container name collision with non-owned resource; no adoption.')
        if fresh:raise ConfigError('Fresh target already has owned containers; matching configuration required.')

def preflight(instance,ports,subnet=None,*,fresh=False,tailnet=None):
    docker(['version','--format','{{.Server.Version}}']);docker(['compose','version'])
    validate_resources(instance,fresh=fresh,tailnet=tailnet)
    infos=container_infos(instance)
    if fresh and infos:raise ConfigError('Fresh target already has Docker containers; matching configuration required.')
    owned=[]
    for x in infos:
        for bindings in (x.get('NetworkSettings',{}).get('Ports',{}) or {}).values():
            for b in bindings or []:
                if b['HostIp']=='127.0.0.1':owned.append(int(b['HostPort']))
    check_ports(ports,owned)
    if subnet:
        net=ipaddress.ip_network(subnet);nets=network_inventory();own_name='axion-parte3-'+instance+'-backend'
        own=any(name==own_name and other==net for name,other in nets)
        if any(name==own_name for name,_ in nets):
            info=json.loads(docker(['network','inspect',own_name]).stdout)[0]
            if info.get('Labels',{}).get('axion.parte3.owner')!=instance:
                raise ConfigError('Network name collision with non-owned resource.')
        for name,other in nets:
            if name==own_name and own:continue
            if name=='route' and own and net==other:continue
            if net.version==other.version and net.overlaps(other):raise ConfigError('Subnet overlaps existing network/route: '+name)
    return {'docker':True,'compose':True,'ports':'available_or_owned','platform':docker(['info','--format','{{.OSType}}/{{.Architecture}}']).stdout.decode().strip()}

def write_json(path,value):private_write(path,json.dumps(value,indent=2)+'\n')

def render(config,data_dir,images):
    c=validate(config);path=instance_dir(data_dir,c['instance']);private=path/'private';private.mkdir(exist_ok=True,mode=0o700)
    for name in ('storage','storage/keys','storage/uploads','broker'):(path/name).mkdir(parents=True,exist_ok=True,mode=0o700)
    s=c['secrets'];tail=c.get('tailnet');pub=bool(tail)
    local_network='axion-parte3-'+c['instance']+'-local'
    local_subnet=None
    if not pub:
        existing=[net for name,net in network_inventory() if name==local_network]
        if existing:
            info=json.loads(docker(['network','inspect',local_network]).stdout)[0]
            if info.get('Labels',{}).get('axion.parte3.owner')!=c['instance']:
                raise ConfigError('Local ingress network collision; no adoption.')
            local_subnet=str(existing[0])
        else:local_subnet=choose_subnet(c['instance'],[c['subnet']])
    weburl='https://'+tail['fqdn']+'/' if pub else f"http://localhost:{c['web_port']}/"
    apiurl='https://'+tail['fqdn']+':8443/' if pub else f"http://localhost:{c['api_port']}/"
    def conn(db,user,password):return f'Host=postgres;Port=5432;Database={db};Username={user};Password={password};Timeout=3;Command Timeout=15;Include Error Detail=false'
    for service in ('bootstrap','api','relay','consumer'):
        role='axion_owner' if service=='bootstrap' else 'axion_'+service
        password=s['database'] if service=='bootstrap' else s[service]
        settings={'ConnectionStrings':{'DefaultConnection':conn('axion_app',role,password),'IdentityConnection':conn('axion_identity',role,password)},
            'Database':{'ApplyMigrationsOnStartup':False,'RecreateOnPendingModelChangesInDevelopment':False},
            'Bootstrap':{'Profile':c['profile']},'UserSeed':{'Enabled':service=='bootstrap','ResetPasswords':False,'DefaultPassword':s['seed'] if service=='bootstrap' else None},
            'Jwt':{'Issuer':'AxionERP','Audience':'AxionERP','SigningKey':s['jwt']},
            'AllowedHosts':tail['fqdn']+';api' if pub else 'localhost;127.0.0.1;api',
            'Runtime':{'Published':pub,'PrivateApi':True},
            'PublicUrls':{'PublicWebUrl':weburl,'PublicApiUrl':apiurl},
            'ReverseProxy':{'KnownProxies':[tail['proxy_ip']] if pub else []},
            'Cors':{'AllowedOrigins':[weburl.rstrip('/')]},'OpenApi':{'Enabled':True}}
        if service in ('relay','consumer','api'):
            settings['RabbitMq']={'Host':'rabbitmq','VirtualHost':'axion','Username':'relay' if service=='api' else service,'Password':s['rabbit']}
        if service in ('relay','consumer'):settings['Worker']={'Role':service}
        write_json(private/(service+'.json'),settings)
    web={'Api':{'BaseAddress':'http://api:8080/'},'AllowedHosts':tail['fqdn'] if pub else 'localhost;127.0.0.1;web',
         'Runtime':{'Published':pub},'PublicUrls':{'PublicWebUrl':weburl,'PublicApiUrl':apiurl},
         'ReverseProxy':{'KnownProxies':[tail['proxy_ip']] if pub else []},'Storage':{'KeysPath':'/app/storage/keys'}}
    write_json(private/'web.json',web);private_write(private/'db-password',s['database'])
    cookie=path/'broker/.erlang.cookie'
    if not cookie.exists():private_write(cookie,s['cookie'])
    users=[]
    for user in ('relay','consumer'):
        salt=hashlib.sha256((s['cookie']+user).encode()).digest()[:4]
        hashed=base64.b64encode(salt+hashlib.sha256(salt+s['rabbit'].encode()).digest()).decode()
        users.append({'name':user,'password_hash':hashed,'hashing_algorithm':'rabbit_password_hashing_sha256','tags':[]})
    pattern=r'^(axion\.ventas|axion\.ventas\.dlx|axion\.ventas\.notificaciones(?:\.dlq|\.retry\.[123])?|amq\.default)?$'
    write_json(private/'definitions.json',{'users':users,'vhosts':[{'name':'axion'}],
        'permissions':[{'user':u,'vhost':'axion','configure':pattern,'write':pattern,'read':pattern} for u in ('relay','consumer')]})
    private_write(private/'rabbitmq.conf','listeners.tcp.default = 5672\nmanagement.tcp.ip = 127.0.0.1\nmanagement.load_definitions = /etc/rabbitmq/definitions.json\ndefault_vhost = axion\ndefault_user = relay\ndefault_pass = '+s['rabbit']+'\nvm_memory_high_watermark.absolute = 180MiB\ndisk_free_limit.absolute = 100MB\nmax_message_size = 1048576\n')
    uid=os.getuid() if hasattr(os,'getuid') else 1000;gid=os.getgid() if hasattr(os,'getgid') else 1000
    env={'AXION_INSTANCE':c['instance'],'AXION_PROJECT':'axion-parte3-'+c['instance'],'AXION_PRIVATE':str(private),'AXION_STORAGE':str(path/'storage'),
         'AXION_BROKER':str(path/'broker'),'AXION_UID':str(uid),'AXION_GID':str(gid),'AXION_SUBNET':c['subnet'],'AXION_PROFILE':c['profile'],
         'AXION_ENVIRONMENT':'Production' if pub else 'Development','AXION_API_PORT':str(c['api_port']),'AXION_WEB_PORT':str(c['web_port']),
         **{'AXION_'+key.upper()+'_IMAGE':images[key] for key in ('api','web','worker','bootstrap')}}
    private_write(path/'compose.env',''.join(f'{k}={v}\n' for k,v in env.items()))
    p=docker(['compose','--env-file',str(path/'compose.env'),'-p',env['AXION_PROJECT'],'-f',str(ROOT/'docker-compose.parte3.yml'),'--profile','admin','config','--format','json'])
    effective=json.loads(p.stdout)
    if pub:
        from .tailnet import add_gateway
        effective=add_gateway(effective,tail,path)
        effective['services']['gateway']['image']=images['gateway']
    else:
        # Docker does not publish ports on an internal-only network. Only API/web
        # join this bounded local ingress; DB/broker/workers remain internal-only.
        effective['networks']['local']={'name':local_network,'internal':False,'ipam':{'config':[{'subnet':local_subnet}]},'labels':{'axion.parte3.owner':c['instance']}}
        for service in ('api','web'):effective['services'][service]['networks']['local']=None
    write_json(path/'compose.json',effective)
    return path

def compose(config,data_dir,args,*,check=True):
    path=instance_dir(data_dir,config['instance'])
    return docker(['compose','--env-file',str(path/'compose.env'),'-p','axion-parte3-'+config['instance'],'-f',str(path/'compose.json'),*args],check=check)

IMAGE_SERVICES=('api','web','worker','bootstrap','gateway')

def image_references(lock, *, registry=False):
    """Resolve only immutable identities; legacy build locks use image IDs, never tags."""
    import re
    images={}
    for service in IMAGE_SERVICES:
        entry=lock.get('images',{}).get(service,{})
        digest=entry.get('registryDigest');repository=entry.get('repository')
        published=repository+'@'+digest if isinstance(repository,str) and isinstance(digest,str) else None
        ref=published if registry else entry.get('effectiveReference') or published or entry.get('localImageId')
        if not isinstance(ref,str) or not re.fullmatch(r'(?:[^\s@]+@)?sha256:[0-9a-f]{64}',ref):
            raise ConfigError('Immutable image identity unavailable; no build or historical tag fallback.')
        if registry and not re.fullmatch(r'sha256:[0-9a-f]{64}',digest or ''):
            raise ConfigError('Registry release digests pending; no build or historical tag fallback.')
        images[service]=ref
    return images

def locked_image_ids(lock):
    """Fail closed on missing IDs or tag drift; never bless another binary.

    The returned ID, not the mutable tag, is used for all subsequent operations.
    A removed tag is harmless if its exact locked config ID remains available.
    """
    import re
    result={}
    for service in IMAGE_SERVICES:
        entry=lock.get('images',{}).get(service,{})
        expected=entry.get('localImageId')
        if not isinstance(expected,str) or not re.fullmatch(r'sha256:[0-9a-f]{64}',expected):
            raise ConfigError('Locked image ID unavailable for '+service+'; explicit rebuild required.')
        probe=docker(['image','inspect',expected],check=False)
        if probe.returncode or json.loads(probe.stdout)[0]['Id']!=expected:
            raise ConfigError('Locked image ID missing for '+service+'; explicit rebuild required.')
        tag=entry.get('localTag')
        if tag:
            tagged=docker(['image','inspect',tag],check=False)
            if not tagged.returncode and json.loads(tagged.stdout)[0]['Id']!=expected:
                raise ConfigError('Local image tag drift for '+service+'; release lock preserved, explicit rebuild required.')
        result[service]=expected
    return result


def images_for(config,data_dir,source,builder=None):
    path=instance_dir(data_dir,config['instance']);lockpath=ROOT/'deploy/parte3/images.lock.json'
    lock=json.loads(lockpath.read_text()) if lockpath.exists() else {}
    if source=='registry':
        images=image_references(lock,registry=True)
        for ref in images.values():docker(['pull',ref])
        installed=copy.deepcopy(lock)
        for service,ref in images.items():installed['images'][service]['effectiveReference']=ref
        write_json(path/'images.lock.json',installed)
        return images
    context=path/'build-context.tar';manifest=create_context(ROOT,context);write_json(path/'build-context-manifest.json',manifest)
    release='p3-'+manifest['sourceManifestSha256'][:16]
    if lock.get('sourceManifestSha256')==manifest['sourceManifestSha256']:
        images=locked_image_ids(lock)
        installed=copy.deepcopy(lock)
        for service,identity in images.items():installed['images'][service]['effectiveReference']=identity
        # Preserve publication/digest/audit metadata and the release file bytes.
        write_json(path/'images.lock.json',installed)
        return images
    if builder is None:
        builder='axion-parte3-'+config['instance']+'-builder'
        if docker(['buildx','inspect',builder],check=False).returncode:
            docker(['buildx','create','--name',builder,'--driver','docker-container','--driver-opt','memory=2g,memory-swap=3g,cpu-quota=150000,cpu-period=100000'])
    images={}
    for service,file in [('bootstrap','bootstrap'),('api','api'),('web','blazor'),('worker','worker'),('gateway','gateway')]:
        image='axionerp-'+file+':'+release;images[service]=image
        log=path/(f'build-{file}-{time.time_ns()}.log')
        context_dir=path/('context-'+manifest['sourceManifestSha256'][:16])
        if not context_dir.exists():
            import tarfile
            context_dir.mkdir(mode=0o700)
            with tarfile.open(context) as archive:archive.extractall(context_dir,filter='data')
        with log.open('wb') as out:
            p=subprocess.run(['docker','buildx','build','--builder',builder,'--progress','plain','--load','--platform','linux/amd64','-t',image,'-f',str(context_dir/('Dockerfile.'+file)),str(context_dir)],stdout=out,stderr=subprocess.STDOUT,env=clean_environment())
        log.chmod(0o600)
        if p.returncode:raise ConfigError('Image build failed; private log: '+str(log))
    import re
    lock={'schemaVersion':1,'releaseId':release,'sourceManifestSha256':manifest['sourceManifestSha256'],'platform':'linux/amd64','images':{},
          'baseImages':sorted({ref for p in ROOT.glob('Dockerfile.*') for ref in re.findall(r'^FROM (\S+)',p.read_text(),re.M) if '@sha256:' in ref}),
          'infrastructureImages':['postgres:17@sha256:ff87138949ad9a46f32ff23bd6852b52ce024a13dffe9b4087be98292cdd3b4f','rabbitmq:4.3.7-management@sha256:8e913a7748f808be4ce117c3df11817935775bcd83934d4de92441a7e93e9899','tailscale/tailscale:v1.104.7@sha256:91b7c58cbce2f1273f1d76046892fcd45b8cdd5efe70a45c8ede53d041e89688']}
    for service,ref in images.items():
        image=json.loads(docker(['image','inspect',ref]).stdout)[0]
        name='blazor' if service=='web' else service
        lock['images'][service]={'localTag':ref,'localImageId':image['Id'],'effectiveReference':image['Id'],'repository':'ghcr.io/rainierypeniajrg/axionerp-'+name,'registryDigest':None}
    lockpath.parent.mkdir(exist_ok=True,parents=True);lockpath.write_text(json.dumps(lock,indent=2)+'\n')
    write_json(path/'images.lock.json',lock)
    return image_references(lock)

def bootstrap(config,data_dir,mode):
    p=compose(config,data_dir,['run','--rm','--no-deps','bootstrap',mode,config['profile']],check=False)
    path=instance_dir(data_dir,config['instance']);private_write(path/(mode+'-'+str(time.time_ns())+'.log'),p.stdout.decode()+p.stderr.decode())
    try:report=json.loads(p.stdout)
    except ValueError:raise ConfigError('Bootstrap report invalid; inspect private log.') from None
    if p.returncode or not report.get('success'):raise ConfigError('Bootstrap '+mode+' failed; preserve matching config and data, inspect private stage report.')
    return report

def sql(config,data_dir,database,query):
    path=instance_dir(data_dir,config['instance'])
    # Credentials stay in a private mounted file; SQL sent on stdin is never logged.
    return compose_sql(config,data_dir,database,query)

def compose_sql(config,data_dir,database,query):
    ids=compose(config,data_dir,['ps','-q','postgres']).stdout.decode().strip()
    if not ids:raise ConfigError('Owned PostgreSQL not running.')
    return docker(['exec','-i',ids,'sh','-c','export PGPASSWORD="$(cat /run/secrets/db-password)"; exec psql -h 127.0.0.1 -U axion_owner -v ON_ERROR_STOP=1 -At -d "$1"','sh',database],stdin=query.encode()).stdout.decode()

def grant_runtime(config,data_dir):
    s=config['secrets']
    for role,key in [('axion_api','api'),('axion_relay','relay'),('axion_consumer','consumer')]:
        # Never ALTER a preexisting credential. Mismatches fail authenticated runtime checks.
        password=s[key].replace("'","''")
        sql(config,data_dir,'postgres',f"DO $x$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='{role}') THEN CREATE ROLE {role} LOGIN PASSWORD '{password}'; END IF; END $x$;")
    for db in ('axion_app','axion_identity'):
        sql(config,data_dir,db,'REVOKE CREATE ON SCHEMA public FROM PUBLIC; GRANT CONNECT ON DATABASE '+db+' TO axion_api; REVOKE CONNECT ON DATABASE '+db+' FROM PUBLIC; GRANT USAGE ON SCHEMA public TO axion_api; GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA public TO axion_api; GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA public TO axion_api;')
    sql(config,data_dir,'axion_app','GRANT CONNECT ON DATABASE axion_app TO axion_relay,axion_consumer; GRANT USAGE ON SCHEMA public TO axion_relay,axion_consumer; GRANT SELECT,UPDATE ON "IntegrationOutbox" TO axion_relay; GRANT SELECT ON "IntegrationOutbox" TO axion_consumer; GRANT SELECT,INSERT ON "IntegrationInbox","NotificacionesVenta" TO axion_consumer; GRANT SELECT,INSERT,UPDATE ON "IntegrationOperations" TO axion_consumer;')

def up(config,data_dir,source,builder=None):
    password_file=instance_dir(data_dir,config['instance'])/'private/db-password'
    if password_file.exists() and password_file.read_text()!=config['secrets']['database']:
        raise ConfigError('Database credential/config mismatch before mutation; restore the matching private configuration, do not rotate.')
    if config.get('tailnet'):
        from .tailnet import discover
        actual=discover()
        if any(config['tailnet'].get(k)!=v for k,v in actual.items()):
            raise ConfigError('Dedicated tailnet identity/config mismatch before mutation; no re-enrollment.')
    for info in container_infos(config['instance']):
        if info['Config']['Labels'].get('com.docker.compose.service')=='postgres' and info['State']['Running']:
            sql(config,data_dir,'postgres','SELECT 1;')
    preflight(config['instance'],[] if config.get('tailnet') else [config['web_port'],config['api_port']],config['subnet'])
    images=images_for(config,data_dir,source,builder);render(config,data_dir,images)
    compose(config,data_dir,['up','-d','--wait','--wait-timeout','120','postgres'])
    bootstrap(config,data_dir,'migrate');bootstrap(config,data_dir,'seed');bootstrap(config,data_dir,'verify');grant_runtime(config,data_dir)
    compose(config,data_dir,['up','-d','--no-build','--wait','--wait-timeout','240',*SERVICES])
    if config.get('tailnet'):
        compose(config,data_dir,['up','-d','--no-build','--wait','gateway'])
        from .tailnet import ensure_serve
        ensure_serve(config['tailnet'])
    return verify(config,data_dir)

def status(config,data_dir):
    infos=container_infos(config['instance']);states=[]
    for x in infos:
        service=x['Config']['Labels'].get('com.docker.compose.service')
        if service not in SERVICES+['gateway']:continue
        states.append({'service':service,'id':x['Id'],'state':x['State']['Status'],'health':x['State'].get('Health',{}).get('Status'),'image':x['Image']})
    ready=len([s for s in states if s['service'] in SERVICES and s['state']=='running' and s['health'] not in ('unhealthy','starting')])==len(SERVICES)
    if config.get('tailnet'):
        ready=ready and any(s['service']=='gateway' and s['state']=='running' for s in states)
    if ready:
        broker=next((s['id'] for s in states if s['service']=='rabbitmq'),None)
        probe=docker(['exec',broker,'rabbitmqctl','-q','list_consumers','-p','axion','queue_name','active'],check=False)
        ready=probe.returncode==0 and 'axion.ventas.notificaciones\ttrue' in probe.stdout.decode()
    return {'instance':config['instance'],'status':'ready' if ready else 'degraded' if states else 'not-installed','services':states,'registry':'pending-unpublished'}

def verify(config,data_dir):
    bootstrap(config,data_dir,'verify')
    result=status(config,data_dir)
    if result['status']!='ready':raise ConfigError('Runtime degraded; inspect owned services, no data reset.')
    # Authenticated application-level read-back; token stays only in memory.
    from .tailnet import request
    api=config.get('tailnet');url='https://'+api['fqdn']+':8443' if api else f"http://127.0.0.1:{config['api_port']}"
    credentials=config.get('verificationCredentials',{'userNameOrEmail':'admin','password':config['secrets']['seed']})
    raw=request(url+'/api/auth/login',api,json.dumps(credentials).encode(),host=None if api else 'api:8080')
    auth=json.loads(raw);token=auth.get('token') or auth.get('accessToken')
    if not token:raise ConfigError('Login returned no API token.')
    products=json.loads(request(url+'/api/productos?page=1&pageSize=10',api,token=token,host=None if api else 'api:8080'))
    result['login']='verified';result['catalog']='verified';result['publicUrls']={'web':'https://'+api['fqdn']+'/' if api else f"http://localhost:{config['web_port']}/",'api':url}
    write_json(instance_dir(data_dir,config['instance'])/('verify-'+str(time.time_ns())+'.json'),result)
    return result

def stop(config,data_dir):
    infos=container_infos(config['instance']);ids=[x['Id'] for x in infos if x['State']['Running']]
    if ids:docker(['stop',*ids])
    return status(config,data_dir)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
