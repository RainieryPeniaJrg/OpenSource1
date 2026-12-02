"""Private schema2. Never route a v2 configuration through schema1 validation."""
import copy,hashlib,ipaddress,json,os,secrets,stat
from pathlib import Path
from urllib.parse import urlsplit
from .config import ConfigError,SECRET_KEYS,valid_secret,validate_instance,instance_dir
from .release_v2 import HEX

def root_origin(value,local):
    try:
        p=urlsplit(value)
        if p.scheme!='https' or p.path!='/' or p.query or p.fragment or p.username or p.password or value!=f'https://{p.netloc}/':raise ValueError()
        if local and (p.hostname!='localhost' or p.port is None or not 1024<=p.port<=65535):raise ValueError()
        if not local and (p.hostname!='axionerp.tail6fbe70.ts.net' or p.port not in (None,8443)):raise ValueError()
        return p
    except (TypeError,ValueError):raise ConfigError('Explicit approved root HTTPS origin required.') from None

def tailnet_ingress(tail):
    from .tailnet import validate_tailnet
    t=validate_tailnet(tail)
    if not HEX.fullmatch(t['container']):raise ConfigError('Tailnet requires an exact full container ID.')
    origin='https://'+t['fqdn']
    root_origin(origin+'/',False)
    return {'mode':'tailnet','webOrigin':origin+'/','apiOrigin':origin+':8443/','proxyIp':t['proxy_ip']}

def validate_v2(c):
    try:
        if c['schema']!=2:raise ValueError()
        validate_instance(c['instance'])
        if c['profile'] not in ('base','demo') or c['source'] not in ('local-id','registry'):raise ValueError()
        if type(c['cliente']['enabled']) is not bool or c['cliente']['pathBase']!='/cliente':raise ValueError()
        if not HEX.fullmatch(c['release']['lockSha256']) or not c['release']['id'].startswith('p3c-'):raise ValueError()
        for k in SECRET_KEYS:
            if not valid_secret(c['secrets'][k],k,k=='seed' and c.get('allowDemoTestPassword') is True):raise ValueError()
        net=ipaddress.ip_network(c['subnet'])
        if net.version!=4 or not net.is_private or net.prefixlen!=24:raise ValueError()
        i=c['ingress'];local=i['mode']=='local-https'
        if i['mode'] not in ('local-https','tailnet'):raise ValueError()
        web=root_origin(i['webOrigin'],local);api=root_origin(i['apiOrigin'],local)
        if web.netloc==api.netloc or (local and (web.port!=c['web_port'] or api.port!=c['api_port'])):raise ValueError()
        if i['proxyIp']!=str(net.network_address+2) and local:raise ValueError()
        if not ipaddress.ip_address(i['proxyIp']).is_private:raise ValueError()
        if local:
            if c.get('tailnet'):raise ValueError()
            for k in ('tlsCertFile','tlsKeyFile','tlsCaFile'):
                if not Path(i[k]).is_absolute():raise ValueError()
        elif not isinstance(c.get('tailnet'),dict) or i!=tailnet_ingress(c['tailnet']):raise ValueError()
    except (KeyError,TypeError,ValueError):raise ConfigError('Incomplete/incompatible schema2 configuration; no implicit migration or credential rotation.') from None
    return c

def load_v2(data_dir,instance):
    p=instance_dir(data_dir,instance)/'instance.json'
    try:
        if not p.exists():
            from .runtime_v2 import _pending
            j,stage,_=_pending(p.parent)
            if j['state'] not in ('preparing','failed','transitioning'):raise ConfigError('Failed transition requires its exact owned stage, not regenerated configuration.')
            p=stage/'instance.json'
        if p.is_symlink() or p.stat().st_uid!=os.getuid() or p.stat().st_mode&0o077:raise ConfigError('Private config must be uid-owned0600, not a symlink.')
        c=validate_v2(json.loads(p.read_text()))
    except (OSError,ValueError):raise ConfigError('Matching private schema2 configuration unavailable.') from None
    if c['instance']!=instance:raise ConfigError('Instance/config mismatch.')
    return c

def fresh_config(instance,profile,source,web_port,api_port,subnet,ingress,release_lock,enabled):
    from .release_v2 import validate_lock
    raw=Path(release_lock).read_bytes();release=validate_lock(json.loads(raw))
    return validate_v2(dict(schema=2,instance=instance,profile=profile,source=source,web_port=web_port,api_port=api_port,subnet=subnet,tailnet=None,secrets={k:'Aa9!'+secrets.token_urlsafe(36) for k in SECRET_KEYS},release={'id':release['releaseId'],'lockSha256':hashlib.sha256(raw).hexdigest()},cliente={'enabled':enabled,'pathBase':'/cliente'},ingress=ingress))
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
