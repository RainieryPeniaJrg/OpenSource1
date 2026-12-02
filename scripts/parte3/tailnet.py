"""Dedicated userspace node adoption; never enroll or alter the host's Serve."""
import http.client
import ipaddress
import json
from pathlib import Path
import socket
import ssl
from urllib.parse import urlsplit
from .config import ConfigError,private_write

def discover():
    from .runtime import docker
    ids=docker(['ps','-q','--filter','label=axion.parte3.scope=tailnet']).stdout.decode().split()
    if len(ids)!=1:raise ConfigError('Exactly one authorized dedicated tailnet node is required; no enrollment attempted.')
    info=json.loads(docker(['inspect',ids[0]]).stdout)[0]
    if info['Config']['Labels'].get('axion.parte3.owner')!='axion-parte3' or info['HostConfig']['NetworkMode']=='host':
        raise ConfigError('Not an exclusively owned userspace node.')
    state=json.loads(docker(['exec',ids[0],'tailscale','status','--json']).stdout)
    if state.get('BackendState')!='Running' or not state['Self'].get('Online'):raise ConfigError('Dedicated node requires owner authorization; local work can continue.')
    networks=info['NetworkSettings']['Networks'];name='axion-parte3-tailnet'
    if name not in networks:raise ConfigError('Unexpected dedicated node network.')
    node=state['Self'];fqdn=node['DNSName'].rstrip('.')
    if not fqdn or fqdn.startswith('laptop.'):raise ConfigError('Shared hostname must never be adopted.')
    return {'container':info['Id'],'node_id':node['ID'],'fqdn':fqdn,'tail_ip':next(x for x in node['TailscaleIPs'] if ipaddress.ip_address(x).version==4),
            'proxy_ip':networks[name]['IPAddress'],'network':name,'state_volume':next(m['Name'] for m in info['Mounts'] if m['Destination']=='/var/lib/tailscale')}

def validate_tailnet(tail):
    for key in ('container','node_id','fqdn','tail_ip','proxy_ip','network','state_volume'):
        if not tail.get(key):raise ConfigError('Incomplete tailnet metadata.')
    import re
    try:
        proxy=ipaddress.ip_address(tail['proxy_ip']);peer=ipaddress.ip_address(tail['tail_ip'])
    except ValueError:raise ConfigError('Explicit valid proxy and tailnet IPv4 addresses required.') from None
    if proxy.version!=4 or peer.version!=4 or tail['proxy_ip'].endswith('.1') or not proxy.is_private:
        raise ConfigError('Proxy must be the exact owned node, never bridge gateway.')
    if 'laptop' in tail['fqdn'] or not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+ts\.net',tail['fqdn']):
        raise ConfigError('Dedicated canonical FQDN required.')
    return tail

def shell_networks():
    """Reconcile full IDs without inspecting unrelated configuration bodies."""
    from .runtime import docker
    from .release_v2 import HEX
    from collections import Counter
    command=['ps','-aq','--no-trunc']
    ids=docker(command).stdout.decode().split()
    fmt='[{{json .Id}},{{json .Name}},{{json .HostConfig.NetworkMode}},{ {{range $i,$k := .NetworkSettings.Networks}}{{json $i}}:{{json $k.NetworkID}},{{end}}"":null }]'
    out={}; names=set()
    try:
        if len(set(ids))!=len(ids) or not all(HEX.fullmatch(x) for x in ids):raise ValueError()
        for offset in range(0,len(ids),128):
            group=ids[offset:offset+128]
            lines=docker(['inspect','--format',fmt,*group]).stdout.decode().splitlines()
            for line in lines:
                cid,name,mode,nets=json.loads(line)
                if cid not in group or cid in out or not isinstance(name,str) or not name.startswith('/') or len(name)<2 or name in names or not isinstance(mode,str) or not mode or not isinstance(nets,dict) or nets.pop('') is not None:raise ValueError()
                if any(not k or not isinstance(v,str) or v and not HEX.fullmatch(v) for k,v in nets.items()):raise ValueError()
                names.add(name);out[cid]=(name,mode,nets)
        if set(out)!=set(ids) or Counter(docker(command).stdout.decode().split())!=Counter(ids):raise ValueError()
    except (ValueError,TypeError,KeyError,AttributeError):raise ConfigError('Incomplete or contradictory Docker shell network inventory; no transition.') from None
    return out

def attest_bridge(net, endpoints, shells, *, node=None, ingress=False, reservations=None):
    """Check persistent affiliations and exclusive DNS owners on one bridge."""
    from .release_v2 import HEX
    try:
        name,nid=net['Name'],net['Id'];members=net['Containers'];aliases={}
        if not HEX.fullmatch(nid) or not isinstance(members,dict):raise ValueError()
        admitted={x['Id']:x for x in endpoints}
        if len(admitted)!=len(endpoints) or not set(admitted)<=shells.keys() or set(members)-admitted.keys():raise ValueError()
        for cid,(container,mode,nets) in shells.items():
            claims=name in nets or nid in nets.values() or mode==name or nid.startswith(mode)
            if node and mode.startswith('container:'):
                ref=mode.partition(':')[2]
                if not ref or ref.lstrip('/')==node['Name'].lstrip('/') or node['Id'].startswith(ref):
                    if cid not in admitted or admitted[cid]['Config']['Labels']['com.docker.compose.service']!='gateway' or mode!='container:'+node['Id']:raise ValueError()
            if cid not in admitted:
                if claims:raise ValueError()
                continue
            x=admitted[cid];settings=x['NetworkSettings']['Networks'];role=x['Config']['Labels']['com.docker.compose.service'];running=x['State']['Running']
            if (x['Name'],x['HostConfig']['NetworkMode'],{k:v['NetworkID'] for k,v in settings.items()})!=(container,mode,nets):raise ValueError()
            ep=settings.get(name)
            if type(running) is not bool or (cid in members)!=(running and ep is not None):raise ValueError()
            if ep is None:
                if nid in nets.values():raise ValueError()
                continue
            # Engine persists a stopped backend reconnect by name/IPAM before
            # allocating its live NetworkID. This is not an active endpoint.
            dormant=(not ingress and not running and mode==name and not ep['NetworkID']
                     and ep.get('EndpointID')=='' and ep.get('IPAddress')=='')
            if dormant:
                reservation=(reservations or {}).get(cid)
                if reservation is None or (ep.get('IPAMConfig') or {}).get('IPv4Address')!=reservation:raise ValueError()
                if set(ep.get('Aliases') or [])!={role,container[1:]} or role not in (ep.get('DNSNames') or []):raise ValueError()
            if (ingress and role not in ('api','web','cliente','tailscale')) or (ep['NetworkID']!=nid and not dormant):raise ValueError()
            if cid in members and (members[cid]['Name']!=container[1:] or members[cid]['IPv4Address'].partition('/')[0]!=ep['IPAddress'] or not ep['IPAddress']):raise ValueError()
            configured=ep['Aliases'];effective=ep['DNSNames'];own={role,container[1:],cid,cid[:12]}
            if node and cid==node['Id']:own.add(node['Config']['Hostname'])
            if not ingress and role=='rabbitmq':own.add('axion-broker')
            for values in (configured,effective):
                if values is None and not running:continue
                if values is None and node and cid==node['Id'] and values is configured:continue
                if not isinstance(values,list) or any(not isinstance(a,str) or not a or a not in own for a in values):raise ValueError()
                for a in values:
                    # Container names/hostnames are not authority for another service name.
                    if a in ('api','web','cliente','postgres','rabbitmq','relay','consumer','bootstrap','gateway','tailscale') and a!=role:raise ValueError()
                    if aliases.setdefault(a.lower(),cid)!=cid:raise ValueError()
            if not (node and cid==node['Id']) and (role not in (configured or []) or (running and role not in (effective or []))):raise ValueError()
    except (KeyError,ValueError,TypeError,AttributeError):raise ConfigError('Foreign affiliation or contradictory bridge routing aliases; no transition.') from None

def attest_ingress(tail, services, shells=None):
    """Read back the installed exclusive namespace; never write node/Serve state."""
    from .runtime import docker
    from .release_v2 import HEX
    def one(kind,value):
        rows=json.loads(docker([kind,'inspect',value]).stdout)
        if len(rows)!=1:raise ValueError()
        return rows[0]
    def owner(labels):return labels.get('axion.parte3.owner')=='axion-parte3' and labels.get('axion.parte3.scope')=='tailnet'
    try:
        t=validate_tailnet(tail);cid=t['container'];name=t['network']
        if not HEX.fullmatch(cid):raise ValueError()
        node=one('container',cid);net=one('network',name);vol=one('volume',t['state_volume'])
        labels=node['Config']['Labels'];project=labels['com.docker.compose.project'];nl=net['Labels'];vl=vol['Labels'];nid=net['Id']
        if not project or not all(owner(x) and x.get('com.docker.compose.project')==project for x in (labels,nl,vl)) or labels.get('com.docker.compose.service')!='tailscale':raise ValueError()
        if node['Id']!=cid or not node['State']['Running'] or node['HostConfig']['NetworkMode']!=name or node['HostConfig'].get('PortBindings'):raise ValueError()
        if net['Name']!=name or not HEX.fullmatch(nid) or net['Driver']!='bridge' or net['Internal'] or net['EnableIPv6'] or net.get('Options') or nl.get('com.docker.compose.network')!='private':raise ValueError()
        if vol['Name']!=t['state_volume'] or vol['Driver']!='local' or vol.get('Options') or vl.get('com.docker.compose.volume')!='state':raise ValueError()
        mounts=[m for m in node['Mounts'] if m['Destination']=='/var/lib/tailscale']
        if len(mounts)!=1 or mounts[0].get('Type')!='volume' or mounts[0].get('Name')!=vol['Name'] or not mounts[0].get('RW'):raise ValueError()
        if set(docker(['ps','-aq','--no-trunc','--filter','volume='+vol['Name']]).stdout.decode().split())!={cid}:raise ValueError()
        endpoints=node['NetworkSettings']['Networks'];ep=endpoints[name]
        if set(endpoints)!={name} or ep['NetworkID']!=nid or ep['IPAddress']!=t['proxy_ip']:raise ValueError()
        members=net.get('Containers') or {};owned={x['Id']:x for x in services}
        if cid not in members or members[cid]['IPv4Address'].partition('/')[0]!=t['proxy_ip'] or set(members)-{cid}-owned.keys():raise ValueError()
        for ident,x in owned.items():
            service=x['Config']['Labels']['com.docker.compose.service'];running=x['State']['Running']
            e=x['NetworkSettings']['Networks'].get(name)
            if e is not None and (service not in ('web','api','cliente') or e.get('NetworkID')!=nid or service not in (e.get('Aliases') or [])):raise ValueError()
            if running and (ident in members)!=(e is not None):raise ValueError()
        attest_bridge(net,[node,*services],shell_networks() if shells is None else shells,node=node,ingress=True)
        state=json.loads(docker(['exec',cid,'tailscale','status','--json']).stdout)
        self=state['Self']
        if state['BackendState']!='Running' or not self['Online'] or (self['ID'],self['DNSName'].rstrip('.'))!=(t['node_id'],t['fqdn']) or t['tail_ip'] not in self['TailscaleIPs']:raise ValueError()
        serve=json.loads(docker(['exec',cid,'tailscale','serve','status','--json']).stdout)
        expected={'TCP':{},'Web':{}}
        for port,upstream in ((443,18080),(8443,18081)):
            expected['TCP'][str(port)]={'HTTPS':True}
            expected['Web'][t['fqdn']+':'+str(port)]={'Handlers':{'/':{'Proxy':f'http://127.0.0.1:{upstream}'}}}
        if serve!=expected:raise ValueError()
        return {'id':nid,'container':cid,'nodeId':t['node_id'],'stateVolume':vol['Name'],'stateMountpoint':vol['Mountpoint'],'serve':expected}
    except (OSError,KeyError,TypeError,ValueError,IndexError):raise ConfigError('Tailnet ingress/node/Serve ownership drift; no adoption or rewrite.') from None

def add_gateway(effective,tail,path):
    validate_tailnet(tail)
    text=(Path(__file__).resolve().parents[2]/'deploy/parte3/Caddyfile.tailnet.template').read_text().replace('__FQDN__',tail['fqdn'])
    private_write(path/'private/Caddyfile',text)
    effective['networks']['ingress']={'name':tail['network'],'external':True}
    for service in ('api','web'):
        effective['services'][service].pop('ports',None)
        effective['services'][service]['networks']['ingress']=None
    effective['services']['gateway']={'image':'caddy:2-alpine@sha256:e70b164da81ef698b3ad19af799ea6086ce6d9e48ed4079eb9fe26f6fbf14ee5',
        'network_mode':'container:'+tail['container'],'restart':'unless-stopped','read_only':True,'user':str(getattr(__import__('os'),'getuid',lambda:1000)()),
        'cap_drop':['ALL'],'security_opt':['no-new-privileges:true'],'mem_limit':'96m','cpus':0.25,'pids_limit':64,
        'tmpfs':['/tmp:size=16m'],'volumes':[{'type':'bind','source':str(path/'private/Caddyfile'),'target':'/etc/caddy/Caddyfile','read_only':True}],
        'labels':{'axion.parte3.owner':path.name}}
    return effective

def ensure_serve(tail):
    from .runtime import docker
    current=discover()
    if any(current[k]!=tail[k] for k in ('node_id','container','fqdn','state_volume','proxy_ip')):raise ConfigError('Dedicated identity/configuration drift; no mutation.')
    prior=json.loads(docker(['exec',tail['container'],'tailscale','serve','status','--json']).stdout or b'{}')
    for key in prior.get('Web',{}):
        if key not in (tail['fqdn']+':443',tail['fqdn']+':8443'):raise ConfigError('Foreign mappings on supposedly exclusive node; no mutation.')
    for port,target in [(443,18080),(8443,18081)]:
        docker(['exec',tail['container'],'tailscale','serve','--bg','--https='+str(port),'http://127.0.0.1:'+str(target)])
    after=json.loads(docker(['exec',tail['container'],'tailscale','serve','status','--json']).stdout)
    for port,target in [(443,18080),(8443,18081)]:
        actual=after['Web'][tail['fqdn']+':'+str(port)]['Handlers']['/']['Proxy']
        if actual!='http://127.0.0.1:'+str(target):raise ConfigError('Serve read-back mismatch.')
    return after

class ResolvedHTTPS(http.client.HTTPSConnection):
    def __init__(self,hostname,port,ip):
        super().__init__(hostname,port,timeout=30,context=ssl.create_default_context());self.resolved_ip=ip
    def connect(self):
        sock=socket.create_connection((self.resolved_ip,self.port),self.timeout)
        self.sock=self._context.wrap_socket(sock,server_hostname=self.host)

def request(url,tail=None,data=None,token=None,host=None,headers=None,details=False):
    value=urlsplit(url)
    conn=ResolvedHTTPS(value.hostname,value.port or 443,tail['tail_ip']) if tail else http.client.HTTPConnection(value.hostname,value.port,timeout=30)
    h={'Accept':'application/json',**(headers or {})}
    if host:h['Host']=host
    if token:h['Authorization']='Bearer '+token
    if data is not None:h['Content-Type']='application/json'
    try:
        conn.request('POST' if data is not None else 'GET',value.path+('?' +value.query if value.query else ''),body=data,headers=h)
        response=conn.getresponse();body=response.read()
        if details:return {'status':response.status,'headers':dict(response.getheaders()),'body':body}
        if response.status not in (200,201):raise ConfigError('Application read-back failed with HTTP '+str(response.status))
        return body
    finally:conn.close()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
