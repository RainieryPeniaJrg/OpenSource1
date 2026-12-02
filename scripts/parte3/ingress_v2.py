"""Explicit TLS validation and separate schema2 rendering; no legacy loader."""
import base64,hashlib,ipaddress,json,os,ssl,subprocess
from pathlib import Path
from urllib.parse import urlsplit
from . import runtime
from .config import ConfigError,private_write,instance_dir
from .config_v2 import validate_v2

def validate_tls(i):
    paths=[]
    for key in ('tlsCertFile','tlsKeyFile','tlsCaFile'):
        p=Path(i[key])
        try:
            if not p.is_absolute() or any(x.is_symlink() for x in (p,*p.parents)) or not p.is_file() or p.stat().st_uid!=os.getuid() or p.stat().st_mode&0o077:raise OSError()
        except OSError:raise ConfigError('TLS files must be uid-owned private0600 regular non-symlink files.') from None
        paths.append(str(p))
    cert,key,ca=paths
    try:
        context=ssl.create_default_context(cafile=ca);context.load_cert_chain(cert,key)
        decoded=ssl._ssl._test_decode_cert(cert)
        sans=set(decoded.get('subjectAltName',[]))
        if ('DNS','localhost') not in sans or ('IP Address','127.0.0.1') not in sans:raise ValueError()
        check=subprocess.run(['openssl','verify','-x509_strict','-CAfile',ca,'-purpose','sslserver','-verify_hostname','localhost',cert],capture_output=True,timeout=15)
        if check.returncode:raise ValueError()
    except (OSError,ValueError,ssl.SSLError,subprocess.SubprocessError):raise ConfigError('TLS chain/key/SAN/date validation failed; no insecure fallback.') from None
    return context

def gateway_text(ingress,enabled):
    mode=ingress['mode'];local=mode=='local-https'
    template=runtime.ROOT/'deploy/parte3'/('Caddyfile.cliente.local.template' if local else 'Caddyfile.cliente.tailnet.template')
    route='reverse_proxy cliente:8080 {\n            import proxy_headers\n        }' if enabled else 'respond 404'
    text=template.read_text()
    web=urlsplit(ingress['webOrigin']);api=urlsplit(ingress['apiOrigin'])
    return text.replace('@WEB_AUTHORITY@',web.netloc).replace('@API_AUTHORITY@',api.netloc).replace('@CLIENTE_ROUTE@',route)

def private_payloads(config):
    """Pure expected mounted configuration; callers must never log the values."""
    c=validate_v2(config);s=c['secrets'];i=c['ingress'];local=i['mode']=='local-https';payloads={}
    def conn(db,role,password):return f'Host=postgres;Port=5432;Database={db};Username={role};Password={password};Timeout=3;Command Timeout=15;Include Error Detail=false'
    def write(name,obj):payloads[name]=json.dumps(obj,indent=2)+'\n'
    for service in ('bootstrap','api','relay','consumer'):
        key='database' if service=='bootstrap' else service;role='axion_owner' if service=='bootstrap' else 'axion_'+service
        dbs={'DefaultConnection':conn('axion_app',role,s[key])}
        if service in ('api','bootstrap'):dbs['IdentityConnection']=conn('axion_identity',role,s[key])
        settings={'ConnectionStrings':dbs,'Database':{'ApplyMigrationsOnStartup':False,'RecreateOnPendingModelChangesInDevelopment':False},'Bootstrap':{'Profile':c['profile']},'UserSeed':{'Enabled':service=='bootstrap','ResetPasswords':False,'DefaultPassword':s['seed'] if service=='bootstrap' else None},'Jwt':{'Issuer':'AxionERP','Audience':'AxionERP','SigningKey':s['jwt']},'Runtime':{'Published':not local,'LocalHttps':local,'PrivateApi':True},'PublicUrls':{'PublicWebUrl':i['webOrigin'],'PublicApiUrl':i['apiOrigin']},'ReverseProxy':{'KnownProxies':[i['proxyIp']]},'AllowedHosts':urlsplit(i['apiOrigin']).hostname+';api','Cors':{'AllowedOrigins':[i['webOrigin'].rstrip('/')]},'OpenApi':{'Enabled':True}}
        if service!='bootstrap':settings['RabbitMq']={'Host':'rabbitmq','VirtualHost':'axion','Username':'relay' if service=='api' else service,'Password':s['rabbit']}
        if service in ('relay','consumer'):settings['Worker']={'Role':service}
        write(service+'.json',settings)
    for service in ('web','cliente'):
        write(service+'.json',{'Api':{'BaseAddress':'http://api:8080/'},'Runtime':{'Published':not local,'LocalHttps':local},'PublicUrls':{'PublicWebUrl':i['webOrigin'],'PublicApiUrl':i['apiOrigin']},'ReverseProxy':{'KnownProxies':[i['proxyIp']]},'AllowedHosts':urlsplit(i['webOrigin']).hostname,'Storage':{'KeysPath':'/app/storage/cliente-keys' if service=='cliente' else '/app/storage/keys'}})
    payloads['db-password']=s['database']
    users=[]
    for user in ('relay','consumer'):
        salt=hashlib.sha256((s['cookie']+user).encode()).digest()[:4]
        users.append({'name':user,'password_hash':base64.b64encode(salt+hashlib.sha256(salt+s['rabbit'].encode()).digest()).decode(),'hashing_algorithm':'rabbit_password_hashing_sha256','tags':[]})
    pattern=r'^(axion\.ventas|axion\.ventas\.dlx|axion\.ventas\.notificaciones(?:\.dlq|\.retry\.[123])?|amq\.default)?$'
    write('definitions.json',{'users':users,'vhosts':[{'name':'axion'}],'permissions':[{'user':u,'vhost':'axion','configure':pattern,'write':pattern,'read':pattern} for u in ('relay','consumer')]})
    payloads['rabbitmq.conf']='listeners.tcp.default = 5672\nmanagement.tcp.ip = 127.0.0.1\nmanagement.load_definitions = /etc/rabbitmq/definitions.json\ndefault_vhost = axion\ndefault_user = relay\ndefault_pass = '+s['rabbit']+'\nvm_memory_high_watermark.absolute = 180MiB\ndisk_free_limit.absolute = 100MB\nmax_message_size = 1048576\n'
    payloads['Caddyfile']=gateway_text(i,c['cliente']['enabled'])
    return payloads

def shared_resources(config,local_subnet):
    """Stable instance/subnet identity, identical to the installed legacy producer.

    Release/run provenance belongs to shells, never shared resource lifetime.
    Callers must validate the installed source, not adopt observed descriptions.
    """
    owner=config['instance'];project='axion-parte3-'+owner;labels={'axion.parte3.owner':owner}
    networks={'backend':{'name':project+'-backend','internal':True,'ipam':{'config':[{'subnet':config['subnet']}]},'labels':labels}}
    if local_subnet is not None:networks['local']={'name':project+'-local','internal':False,'ipam':{'config':[{'subnet':local_subnet}]},'labels':labels}
    return {'networks':networks,'volumes':{'postgres':{'name':project+'_postgres','labels':labels}}}

def compose_description(config,path,images,storage_root,local_subnet):
    """Pure Compose selection, shared by renderer and pre-mutation guard."""
    c=validate_v2(config);path=Path(path);private=path/'private';i=c['ingress'];local=i['mode']=='local-https'
    owner=c['instance'];project='axion-parte3-'+owner;storage_root=Path(storage_root)
    effective=json.loads((runtime.ROOT/'docker-compose.parte3.cliente.yml').read_text())
    services=effective['services'];labels={'axion.parte3.owner':owner,'axion.parte3.run':str(c.get('executionRun','unknown')),'axion.parte3.source':c['release']['id']}
    uid=f'{os.getuid()}:{os.getgid()}'
    apps=['bootstrap','api','web','relay','consumer']+(['cliente'] if c['cliente']['enabled'] else [])
    if not c['cliente']['enabled']:services.pop('cliente')
    for service in apps:
        role='worker' if service in ('relay','consumer') else service
        svc=services[service];svc.update(image=images[role],user=uid,labels=labels,networks={'backend':{}},volumes=[f'{private}/{service}.json:/app/appsettings.Production.json:ro'])
        if service in ('web','cliente'):svc['volumes']+=[f'{storage_root}/storage/{"cliente-keys" if service=="cliente" else "keys"}:/app/storage/{"cliente-keys" if service=="cliente" else "keys"}']
    services['web']['volumes']+=[f'{storage_root}/storage/uploads:/app/storage/uploads']
    services['postgres'].update(labels=labels,volumes=['postgres:/var/lib/postgresql/data',f'{private}/db-password:/run/secrets/db-password:ro'])
    services['rabbitmq'].update(labels=labels,user=uid,volumes=[f'{storage_root}/broker:/var/lib/rabbitmq',f'{private}/rabbitmq.conf:/etc/rabbitmq/rabbitmq.conf:ro',f'{private}/definitions.json:/etc/rabbitmq/definitions.json:ro'])
    gateway=services['gateway'];gateway.update(image=images['gateway'],user=uid,labels=labels,volumes=[f'{private}/Caddyfile:/etc/caddy/Caddyfile:ro'],networks={'backend':{'ipv4_address':i['proxyIp']},'local':{}},ports=[f'127.0.0.1:{c["web_port"]}:18443',f'127.0.0.1:{c["api_port"]}:18444'])
    # No automatic backend endpoint may consume the trusted gateway .2 before it starts.
    fixed_roles=('postgres','bootstrap','api','web','rabbitmq','relay','consumer','cliente')
    network=ipaddress.ip_network(c['subnet'])
    for offset,service in enumerate(fixed_roles,3):
        if service in services:services[service]['networks']={'backend':{'ipv4_address':str(network.network_address+offset)}}
    if local:gateway['volumes'] += [f'{i[k]}:/tls/{name}:ro' for k,name in [('tlsCertFile','leaf.pem'),('tlsKeyFile','leaf.key'),('tlsCaFile','ca.pem')]]
    else:
        from .tailnet import validate_tailnet
        tail=validate_tailnet(c['tailnet'])
        gateway.pop('ports',None);gateway.pop('networks',None)
        gateway['network_mode']='container:'+tail['container']
        for service in ('api','web','cliente'):
            if service in services:services[service]['networks']['ingress']={}
    for service in services.values():service['restart']='no' if c.get('disposable',False) else service.get('restart','unless-stopped')
    effective.update(shared_resources(c,local_subnet if local else None))
    if not local:effective['networks']['ingress']={'name':c['tailnet']['network'],'external':True}
    return effective

def render(config,data_dir,images):
    c=validate_v2(config);path=instance_dir(data_dir,c['instance']);path.mkdir(parents=True,exist_ok=True,mode=0o700)
    private=path/'private';private.mkdir(exist_ok=True,mode=0o700)
    local=c['ingress']['mode']=='local-https'
    if local:validate_tls(c['ingress'])
    storage_root=Path(c.get('_instanceRoot',path))
    for name in ('storage/keys','storage/uploads','storage/cliente-keys','broker'):(storage_root/name).mkdir(parents=True,exist_ok=True,mode=0o700)
    for name,value in private_payloads(c).items():private_write(private/name,value)
    cookie=storage_root/'broker/.erlang.cookie'
    if not cookie.exists():private_write(cookie,c['secrets']['cookie'])
    local_subnet=None
    if local:
        existing=[net for name,net in runtime.network_inventory() if name=='axion-parte3-'+c['instance']+'-local']
        local_subnet=str(existing[0]) if existing else runtime.choose_subnet(c['instance'],[c['subnet']])
    effective=compose_description(c,path,images,storage_root,local_subnet)
    runtime.write_json(path/'compose.json',effective);private_write(path/'compose.env','')
    runtime.compose(c,data_dir,['--profile','admin','config','-q'])
    return path
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
