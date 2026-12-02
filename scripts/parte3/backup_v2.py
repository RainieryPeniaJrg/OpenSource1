"""Manifest2 backup/restore. Caller holds SOURCE native lock; restore locks only TARGET.

No Tailscale identity or in-memory JWT vault is serialized. Failed restores retain
private diagnostics/data with ingress stopped; there is no DDL/FS atomicity claim.
"""
import copy,hashlib,json,os,secrets,shutil,stat,tarfile,time
from pathlib import Path
from urllib.parse import urlsplit
from . import backup as legacy, runtime, runtime_v2, ingress_v2
from .config import ConfigError,instance_dir,private_write,validate_instance,lock
from .config_v2 import validate_v2
from .release_v2 import validate_lock,resolve,HEX

SCOPE='two-databases+uploads+keys+config+lock+activation+cliente-keys+cold-broker-messages'
CONTRACT={'schemaVersion':2,'scope':SCOPE,'tailnetIdentity':'EXCLUDED','vaultJWT':'EXCLUDED','platform':'linux/amd64','brokerNodeName':'rabbit@axion-broker'}
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def owned(path,directory=False):return runtime_v2._owned(Path(path),directory)
def write(path,obj):runtime.write_json(path,obj)
def tree(path):
    """Reject links/special files before stopping anything or copying payload."""
    path=Path(path)
    for p in [path,*path.rglob('*')]:
        s=p.lstat()
        if p.is_symlink() or not(stat.S_ISREG(s.st_mode) or stat.S_ISDIR(s.st_mode)) or s.st_uid!=os.getuid():raise ConfigError('Unsafe backup tree; no symlink/special/foreign payload permitted.')
def source_binding(config_raw,lock_raw,selection_raw):
    c=validate_v2(json.loads(config_raw));selected=validate_lock(json.loads(lock_raw));s=json.loads(selection_raw)
    if hashlib.sha256(lock_raw).hexdigest()!=c['release']['lockSha256'] or selected['releaseId']!=c['release']['id']:raise ValueError()
    expected={'releaseId':c['release']['id'],'lockSha256':c['release']['lockSha256'],'enabled':c['cliente']['enabled'],'roles':list(resolve(selected,c['cliente']['enabled'],c['source']=='registry'))}
    if set(s)!=set(expected)|{'state'} or any(s.get(k)!=v for k,v in expected.items()) or s['state']!=('installed' if c['cliente']['enabled'] else 'disabled'):raise ValueError()
    return {'instance':c['instance'],'schema':2,'transport':c['source'],'configSha256':hashlib.sha256(config_raw).hexdigest(),'lockSha256':hashlib.sha256(lock_raw).hexdigest(),'selectionSha256':hashlib.sha256(selection_raw).hexdigest(),'releaseId':selected['releaseId']}

def validate_tar(tar,source_raw=None,lock_raw=None,selection_raw=None):
    """Strict actual manifest2 contract, not detection by requested target flags."""
    try:
        members={}
        for m in tar.getmembers():
            p=Path(m.name)
            if not m.name or p.is_absolute() or '..' in p.parts or str(p)!=m.name or m.name in members or not(m.isfile() or m.isdir()):raise ValueError()
            members[m.name]=m
        def read(n):
            if not members[n].isfile():raise ValueError()
            return tar.extractfile(members[n]).read()
        m=json.loads(read('manifest.json'))
        if set(m)!=set(CONTRACT)|{'source','activation','files'} or any(m.get(k)!=v for k,v in CONTRACT.items()):raise ValueError()
        actual={n for n,x in members.items() if x.isfile() and n!='manifest.json'}
        if not isinstance(m['files'],dict) or set(m['files'])!=actual:raise ValueError()
        required={'axion_app.dump','axion_identity.dump','instance.json','images.lock.json','selection.json','broker/.erlang.cookie'}|{'private/'+n for n in ('db-password','bootstrap.json','api.json','web.json','cliente.json','relay.json','consumer.json','rabbitmq.conf','definitions.json','Caddyfile')}
        dirs={'storage','storage/keys','storage/uploads','storage/cliente-keys','broker','private'}
        if not required<=actual or any(n not in members or not members[n].isdir() for n in dirs):raise ValueError()
        top={'axion_app.dump','axion_identity.dump','instance.json','images.lock.json','selection.json','manifest.json'}
        if any(n not in top and Path(n).parts[0] not in ('storage','private','broker') for n in members):raise ValueError()
        if any(Path(n).parts[0]=='storage' and len(Path(n).parts)>1 and Path(n).parts[1] not in ('keys','uploads','cliente-keys') for n in members):raise ValueError()
        if {n for n in actual if n.startswith('private/')}!={n for n in required if n.startswith('private/')}:raise ValueError()
        for n,h in m['files'].items():
            if not isinstance(h,str) or not HEX.fullmatch(h) or hashlib.sha256(read(n)).hexdigest()!=h:raise ValueError()
        for n in ('axion_app.dump','axion_identity.dump'):
            if members[n].size<=5 or read(n)[:5]!=b'PGDMP':raise ValueError()
        raws=[read(n) for n in ('instance.json','images.lock.json','selection.json')]
        binding=source_binding(*raws);c=validate_v2(json.loads(raws[0]))
        if m['source']!=binding or type(m['activation']) is not bool or m['activation']!=c['cliente']['enabled']:raise ValueError()
        for actual_raw,expected in zip(raws,(source_raw,lock_raw,selection_raw)):
            if expected is not None and actual_raw!=expected:raise ValueError()
        expected=ingress_v2.private_payloads(c)
        if any(read('private/'+n)!=v.encode() for n,v in expected.items()):raise ValueError()
        if read('broker/.erlang.cookie')!=c['secrets']['cookie'].encode():raise ValueError()
        return m
    except (OSError,ValueError,KeyError,TypeError,AttributeError,tarfile.TarError):raise ConfigError('Invalid/incomplete or source-mismatched manifest2 payload; no runtime mutation.') from None

def backup(config,data_dir):
    runtime_v2.require_complete_restore(config['instance'],data_dir)
    c=validate_v2(config);root=owned(instance_dir(data_dir,c['instance']),True)
    runtime_v2.validate_selection(c,data_dir)
    raws=[owned(root/n).read_bytes() for n in ('instance.json','images.lock.json','selection.json')]
    try:binding=source_binding(*raws)
    except (ValueError,KeyError,TypeError):raise ConfigError('Backup requires installed source selection, not a failed transition.') from None
    j=root/'transition.json'
    if j.exists() and json.loads(owned(j).read_text()).get('state') not in ('installed','disabled'):raise ConfigError('Backup refuses incomplete transition; retain diagnostics.')
    if json.loads(raws[0])!=c:raise ConfigError('Backup source/config mismatch.')
    for name in ('storage','broker'):tree(root/name)
    if {p.name for p in (root/'storage').iterdir()}!={'keys','uploads','cliente-keys'}:raise ConfigError('Unsupported storage payload; no vault serialization.')
    infos=runtime.container_infos(c['instance'])
    if any(not runtime.owned_container(x,c['instance']) for x in infos):raise ConfigError('Foreign backup resource; no adoption.')
    pg=[x['Id'] for x in infos if x['Config']['Labels']['com.docker.compose.service']=='postgres' and x['State']['Running']]
    if len(pg)!=1:raise ConfigError('Backup requires its single running owned PostgreSQL.')
    active={x['Config']['Labels']['com.docker.compose.service']:x['Id'] for x in infos if x['State']['Running']}
    writers=[active[s] for s in ('gateway','web','cliente','api','relay','consumer') if s in active]
    key=Path(data_dir).resolve()/'.backup-key';owned(key.parent,True)
    if not key.exists():private_write(key,secrets.token_urlsafe(64))
    owned(key)
    parent=root/'backups'
    if not parent.exists():parent.mkdir(mode=0o700)
    owned(parent,True);folder=parent/str(time.time_ns());folder.mkdir(mode=0o700)
    work=folder/'payload';work.mkdir(mode=0o700);stopped=[]
    def stop(ids):
        if not ids:return
        # Remember attempted stops too: resume only the exact formerly-active IDs.
        stopped.extend(ids);runtime.docker(['stop','--time','30',*ids])
        values=json.loads(runtime.docker(['inspect',*ids]).stdout)
        values=[x for x in values if x['Id'] in ids]
        if {x['Id'] for x in values}!=set(ids) or any(x['State']['Running'] or x['State'].get('Pid',0)!=0 for x in values):raise ConfigError('Quiescence readback failed; archive not published.')
    try:
        stop(writers)
        for db in ('axion_app','axion_identity'):
            raw=runtime.docker(['exec',pg[0],'sh','-c','export PGPASSWORD="$(cat /run/secrets/db-password)"; exec pg_dump -h 127.0.0.1 -U axion_owner -Fc --no-owner --no-acl "$1"','sh',db]).stdout
            if len(raw)<=5 or raw[:5]!=b'PGDMP':raise ConfigError('Database dump invalid; archive not published.')
            p=work/(db+'.dump');p.write_bytes(raw);p.chmod(0o600)
        stop([active['rabbitmq']] if 'rabbitmq' in active else [])
        for name in ('storage','broker'):shutil.copytree(root/name,work/name)
        for name,raw in zip(('instance.json','images.lock.json','selection.json'),raws):
            p=work/name;p.write_bytes(raw);p.chmod(0o600)
        for n,value in ingress_v2.private_payloads(c).items():private_write(work/'private'/n,value)
        tree(work)
        for p in work.rglob('*'):p.chmod(0o700 if p.is_dir() else 0o600)
        hashes={str(p.relative_to(work)):sha(p) for p in work.rglob('*') if p.is_file()}
        manifest={**CONTRACT,'source':binding,'activation':c['cliente']['enabled'],'files':hashes};write(work/'manifest.json',manifest)
        plain=folder/'backup.tar'
        with tarfile.open(plain,'w') as tar:
            for p in sorted(work.rglob('*')):tar.add(p,arcname=str(p.relative_to(work)),recursive=False)
        plain.chmod(0o600)
        with tarfile.open(plain) as tar:validate_tar(tar,*raws)
        encrypted=folder/'backup.tar.enc';legacy.run_cipher(['-salt','-pass','file:'+str(key),'-in',str(plain),'-out',str(encrypted)]);encrypted.chmod(0o600)
        # Only transient plaintext owned by this attempt is removed; archives/data survive.
        plain.unlink();shutil.rmtree(work)
        receipt={'schemaVersion':2,'producer':'parte3.backup_v2','archive':str(encrypted),'keyFile':str(key),'sha256':sha(encrypted),'scope':SCOPE,'source':binding,'activation':c['cliente']['enabled'],'restoreTested':False,'offHostCopy':False,'quiescedIds':stopped,'previouslyActiveIds':list(active.values())}
        write(folder/'receipt.json',receipt);return receipt
    finally:
        broker=[active['rabbitmq']] if active.get('rabbitmq') in stopped else []
        others=[x for x in stopped if x not in broker]
        def resume(ids):
            if not ids:return
            runtime.docker(['start',*ids]);deadline=time.monotonic()+120
            while True:
                values=[x for x in json.loads(runtime.docker(['inspect',*ids]).stdout) if x['Id'] in ids]
                if {x['Id'] for x in values}==set(ids) and all(x['State']['Running'] and x['State'].get('Health',{}).get('Status') not in ('starting','unhealthy') for x in values):break
                if time.monotonic()>=deadline:raise ConfigError('Previously active service resume failed; retain backup and private diagnostics.')
                time.sleep(.5)
        resume(broker);resume(others)
        if active.get('gateway') in stopped:runtime_v2.wait_public(c)

def archive_receipt(config,data_dir,archive):
    runtime_v2.require_complete_restore(config['instance'],data_dir)
    root=owned(instance_dir(data_dir,config['instance']),True);archive=Path(archive).absolute();owned(archive)
    if root/'backups' not in archive.parents:raise ConfigError('Archive outside source backup custody.')
    for p in archive.parents:
        if p==root:break
        owned(p,True)
    r=json.loads(owned(archive.parent/'receipt.json').read_text());key=Path(data_dir).resolve()/'.backup-key';owned(key)
    if r.get('schemaVersion')!=2 or r.get('producer')!='parte3.backup_v2' or r.get('archive')!=str(archive) or r.get('keyFile')!=str(key) or r.get('sha256')!=sha(archive) or r.get('scope')!=SCOPE:raise ConfigError('Manifest2 archive receipt/binding mismatch.')
    return r,key

def restore(config,data_dir,archive,target,ingress):
    validate_instance(target);root=instance_dir(data_dir,target)
    if target==config['instance'] or root.exists():raise ConfigError('Restore requires a strictly NEW explicit target; no overwrite.')
    r,key=archive_receipt(config,data_dir,archive)
    # Validate every destination handle/port before extracting or touching Docker.
    i=copy.deepcopy(ingress)
    if i.get('mode')!='local-https':raise ConfigError('Restore requires explicit destination local HTTPS; no tailnet cloning.')
    ingress_v2.validate_tls(i)
    from .config_v2 import root_origin
    ports=[root_origin(i[k],True).port for k in ('webOrigin','apiOrigin')]
    if len(set(ports))!=2:raise ConfigError('Distinct destination HTTPS ports required.')
    with lock(data_dir,target):
        runtime.preflight(target,ports,fresh=True)
        stage=Path(data_dir).resolve()/('.restore-'+target+'-'+str(time.time_ns()));stage.mkdir(mode=0o700)
        plain=stage/'payload.tar';private_write(plain,'')
        legacy.run_cipher(['-d','-pass','file:'+str(key),'-in',str(archive),'-out',str(plain)])
        with tarfile.open(plain) as tar:
            m=validate_tar(tar)
            if m['source']!=r.get('source') or m['activation']!=r.get('activation') or m['source']['instance']!=config['instance']:raise ConfigError('Archive producer/source receipt mismatch.')
            payload=stage/'payload';payload.mkdir(mode=0o700);tar.extractall(payload,filter='data')
        source=validate_v2(json.loads((payload/'instance.json').read_text()));selected=validate_lock(json.loads((payload/'images.lock.json').read_text()))
        # Resolve/pull all required exact BACKUP artifacts before target configuration.
        images=runtime_v2.prepare_images(selected,source['cliente']['enabled'],source['source'])
        c=copy.deepcopy(source);c.update(instance=target,tailnet=None,subnet=runtime.choose_subnet(target),web_port=ports[0],api_port=ports[1])
        import ipaddress
        i['proxyIp']=str(ipaddress.ip_network(c['subnet']).network_address+2);c['ingress']=i
        validate_v2(c);runtime_v2.preflight(c,data_dir,True)
        root.mkdir(mode=0o700);journal={'schemaVersion':2,'state':'transitioning','phase':'restore','archive':str(archive),'source':m['source'],'started':time.time_ns(),'postDDL':False}
        write(root/'restore-state.json',journal)
        try:
            for name in ('storage','broker'):shutil.copytree(payload/name,root/name)
            private_write(root/'images.lock.json',(payload/'images.lock.json').read_text());write(root/'instance.json',c)
            ingress_v2.render(c,data_dir,images)
            write(root/'selection.json',{'releaseId':c['release']['id'],'lockSha256':c['release']['lockSha256'],'enabled':c['cliente']['enabled'],'roles':list(images),'state':'transitioning'})
            runtime_v2.validate_selection(c,data_dir)
            runtime.compose(c,data_dir,['up','-d','--no-build','--wait','--wait-timeout','120','postgres'])
            pg=runtime.compose(c,data_dir,['ps','-q','postgres']).stdout.decode().strip()
            for db in ('axion_app','axion_identity'):
                journal['postDDL']=True;write(root/'restore-state.json',journal)
                runtime.sql(c,data_dir,'postgres','CREATE DATABASE '+db+' TEMPLATE template0;')
                runtime.docker(['exec','-i',pg,'sh','-c','export PGPASSWORD="$(cat /run/secrets/db-password)"; exec pg_restore -h 127.0.0.1 -U axion_owner --exit-on-error --no-owner --no-acl -d "$1"','sh',db],stdin=(payload/(db+'.dump')).read_bytes())
            runtime.grant_runtime(c,data_dir);runtime.bootstrap(c,data_dir,'verify')
            runtime.compose(c,data_dir,['up','-d','--no-build','--wait','--wait-timeout','240',*runtime.SERVICES,*(['cliente'] if c['cliente']['enabled'] else []),'gateway'])
            runtime_v2.wait_public(c);result=runtime_v2._verify_restoring(c,data_dir)
            journal.update(state='installed' if c['cliente']['enabled'] else 'disabled',ended=time.time_ns());write(root/'restore-state.json',journal)
            s=json.loads((root/'selection.json').read_text());s['state']=journal['state'];write(root/'selection.json',s)
            result.update(restoreTested=True,restoredFrom=str(archive),tailnetIdentity='not-cloned',vaultJWT='not-serialized-relogin-required',destinationHTTPS=True)
            write(root/'restore-receipt.json',result)
            plain.unlink();shutil.rmtree(payload)
            return result
        except Exception:
            journal.update(state='failed',ended=time.time_ns());write(root/'restore-state.json',journal)
            gates=[x['Id'] for x in runtime.container_infos(target) if x['State']['Running'] and x['Config']['Labels'].get('com.docker.compose.service')=='gateway']
            if gates:runtime.docker(['stop',*gates],check=False)
            raise
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
