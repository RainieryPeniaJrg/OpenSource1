"""Consistent, encrypted instance backup; restore only to an explicit NEW target."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tarfile
import time
from .config import ConfigError,private_write,instance_dir,validate_instance,create,load
from . import runtime

def run_cipher(args):
    if not shutil.which('openssl'):raise ConfigError('Encrypted backup requires OpenSSL; nothing was reset.')
    p=subprocess.run(['openssl','enc','-aes-256-cbc','-pbkdf2','-iter','200000',*args],capture_output=True)
    if p.returncode:raise ConfigError('Backup encryption/decryption failed; original instance preserved.')

def backup(config,data_dir):
    from .runtime_v2 import _owned
    parent=_owned(Path(data_dir).absolute(),True)
    root=_owned(instance_dir(parent,config['instance']),True);backups=root/'backups'
    key=parent/'.backup-key'
    try:_owned(key)
    except FileNotFoundError:pass
    try:backups.mkdir(mode=0o700)
    except FileExistsError:pass
    _owned(backups,True)
    try:
        with open(key,'x',opener=lambda p,flags:os.open(p,flags|os.O_NOFOLLOW,0o600)) as stream:
            stream.write(secrets.token_urlsafe(64))
    except FileExistsError:pass
    _owned(key)
    folder=backups/str(time.time_ns());folder.mkdir(mode=0o700);_owned(folder,True)
    active=[x['Config']['Labels']['com.docker.compose.service'] for x in runtime.container_infos(config['instance']) if x['State']['Running']]
    writers=[s for s in ('web','api','relay','consumer','gateway') if s in active]
    work=folder/'payload';work.mkdir(mode=0o700)
    try:
        if writers:runtime.compose(config,data_dir,['stop',*writers])
        pg=runtime.compose(config,data_dir,['ps','-q','postgres']).stdout.decode().strip()
        for db in ('axion_app','axion_identity'):
            dump=runtime.docker(['exec',pg,'sh','-c','export PGPASSWORD="$(cat /run/secrets/db-password)"; exec pg_dump -h 127.0.0.1 -U axion_owner -Fc --no-owner --no-acl "$1"','sh',db]).stdout
            (work/(db+'.dump')).write_bytes(dump);(work/(db+'.dump')).chmod(0o600)
        if 'rabbitmq' in active:runtime.compose(config,data_dir,['stop','rabbitmq'])
        shutil.copytree(root/'storage',work/'storage');shutil.copytree(root/'broker',work/'broker')
        shutil.copy2(root/'instance.json',work/'instance.json');shutil.copy2(root/'images.lock.json',work/'images.lock.json')
        shutil.copytree(root/'private',work/'private')
        hashes={str(p.relative_to(work)):hashlib.sha256(p.read_bytes()).hexdigest() for p in work.rglob('*') if p.is_file()}
        manifest={'schemaVersion':1,'scope':'two-databases+uploads+keys+config+cold-broker-messages','tailnetIdentity':'EXCLUDED','platform':'linux/amd64','brokerNodeName':'rabbit@axion-broker','files':hashes}
        private_write(work/'manifest.json',json.dumps(manifest,indent=2)+'\n')
        archive=folder/'backup.tar'
        with tarfile.open(archive,'w') as tar:
            for p in work.rglob('*'):
                if p.is_symlink():raise ConfigError('Unexpected symlink in backup payload.')
                tar.add(p,arcname=str(p.relative_to(work)),recursive=False)
        archive.chmod(0o600);encrypted=folder/'backup.tar.enc'
        run_cipher(['-salt','-pass','file:'+str(key),'-in',str(archive),'-out',str(encrypted)])
        encrypted.chmod(0o600)
        # Destroy only our own unencrypted temporary copy, never source data or prior backups.
        archive.unlink();shutil.rmtree(work)
        receipt={'archive':str(encrypted),'keyFile':str(key),'sha256':hashlib.sha256(encrypted.read_bytes()).hexdigest(),'scope':manifest['scope'],'restoreTested':False,'offHostCopy':False}
        private_write(folder/'receipt.json',json.dumps(receipt,indent=2)+'\n')
        return receipt
    finally:
        if 'rabbitmq' in active:runtime.compose(config,data_dir,['start','--wait','rabbitmq'])
        if writers:runtime.compose(config,data_dir,['start','--wait',*writers])

def validate_payload(folder):
    manifest=json.loads((folder/'manifest.json').read_text())
    if manifest.get('schemaVersion')!=1 or manifest.get('tailnetIdentity')!='EXCLUDED':raise ConfigError('Unsupported backup manifest.')
    actual={str(p.relative_to(folder)) for p in folder.rglob('*') if p.is_file() and p.name!='manifest.json'}
    if actual!=set(manifest['files']):raise ConfigError('Backup member manifest mismatch.')
    for name,digest in manifest['files'].items():
        if hashlib.sha256((folder/name).read_bytes()).hexdigest()!=digest:raise ConfigError('Backup checksum mismatch.')
    return manifest

def restore(config,data_dir,archive,target):
    validate_instance(target)
    if target==config['instance'] or instance_dir(data_dir,target).exists():raise ConfigError('Restore requires a NEW empty explicit target, never the source.')
    runtime.preflight(target,[],fresh=True)
    if not archive or not Path(archive).is_file():raise ConfigError('Encrypted archive file required.')
    from .config import lock
    with lock(data_dir,target):
        staging=Path(data_dir).resolve()/('.restore-'+target+'-'+str(time.time_ns()));staging.mkdir(mode=0o700)
        plain=staging/'payload.tar'
        run_cipher(['-d','-pass','file:'+str(Path(data_dir).resolve()/'.backup-key'),'-in',str(archive),'-out',str(plain)])
        plain.chmod(0o600);payload=staging/'payload';payload.mkdir(mode=0o700)
        with tarfile.open(plain) as tar:
            for member in tar.getmembers():
                path=Path(member.name)
                if path.is_absolute() or '..' in path.parts or not (member.isfile() or member.isdir()):raise ConfigError('Unsafe backup member.')
            tar.extractall(payload,filter='data')
        validate_payload(payload)
        original=json.loads((payload/'instance.json').read_text());original['instance']=target;original['tailnet']=None
        original['subnet']=runtime.choose_subnet(target)
        ports=[]
        for _ in range(2):
            import socket
            with socket.socket() as s:s.bind(('127.0.0.1',0));ports.append(s.getsockname()[1])
        original['web_port'],original['api_port']=ports
        runtime.preflight(target,ports,original['subnet'],fresh=True)
        lockdata=json.loads((payload/'images.lock.json').read_text())
        images=runtime.image_references(lockdata)
        for image in images.values():
            if runtime.docker(['image','inspect',image],check=False).returncode:
                if '@sha256:' not in image:raise ConfigError('Locked local image unavailable; no build or historical tag fallback.')
                runtime.docker(['pull',image])
        root=instance_dir(data_dir,target);root.mkdir(mode=0o700)
        private_write(root/'instance.json',json.dumps(original,indent=2)+'\n')
        shutil.copytree(payload/'storage',root/'storage');shutil.copytree(payload/'broker',root/'broker')
        for service,ref in images.items():lockdata['images'][service]['effectiveReference']=ref
        runtime.write_json(root/'images.lock.json',lockdata)
        runtime.render(original,data_dir,images)
        runtime.compose(original,data_dir,['up','-d','--wait','postgres'])
        pg=runtime.compose(original,data_dir,['ps','-q','postgres']).stdout.decode().strip()
        for db in ('axion_app','axion_identity'):
            runtime.sql(original,data_dir,'postgres','CREATE DATABASE '+db+' TEMPLATE template0;')
            runtime.docker(['exec','-i',pg,'sh','-c','export PGPASSWORD="$(cat /run/secrets/db-password)"; exec pg_restore -h 127.0.0.1 -U axion_owner --exit-on-error --no-owner --no-acl -d "$1"','sh',db],stdin=(payload/(db+'.dump')).read_bytes())
        runtime.grant_runtime(original,data_dir);runtime.bootstrap(original,data_dir,'verify')
        runtime.compose(original,data_dir,['up','-d','--no-build','--wait','--wait-timeout','240',*runtime.SERVICES])
        result=runtime.verify(original,data_dir);result.update(restoreTested=True,restoredFrom=str(archive),tailnetIdentity='not-cloned')
        private_write(root/'restore-receipt.json',json.dumps(result,indent=2)+'\n')
        return result
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
