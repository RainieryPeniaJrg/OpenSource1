"""Create-once private configuration, portable Python stdlib only."""
import contextlib
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets

class ConfigError(Exception):
    pass

SECRET_KEYS = ('database','api','relay','consumer','seed','jwt','rabbit','cookie')

def validate_instance(instance):
    if not isinstance(instance,str) or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,31}',instance):
        raise ConfigError('Invalid instance: use 1–32 lowercase letters, numbers or hyphens.')
    return instance

def valid_secret(password, key, demo_seed=False):
    minimum=8 if demo_seed else 32 if key=='jwt' else 24 if key=='rabbit' else 20
    maximum=100 if key=='seed' else 128
    return (isinstance(password,str) and minimum <= len(password) <= maximum
        and re.fullmatch(r'[A-Za-z0-9_!\-]+',password) is not None
        and all((re.search('[A-Z]',password),re.search('[a-z]',password),re.search('[0-9]',password),
                 demo_seed or re.search('[^a-zA-Z0-9]',password))))


def validate(config):
    try:
        if config['schema'] != 1: raise ValueError()
        validate_instance(config['instance'])
        if config['profile'] not in ('demo','base') or config['source'] not in ('build','registry'): raise ValueError()
        ports = [config['web_port'],config['api_port']]
        if any(type(p) is not int or not 1024 <= p <= 65535 for p in ports) or len(set(ports)) != 2: raise ValueError()
        subnet = ipaddress.ip_network(config['subnet'])
        if subnet.version != 4 or not subnet.is_private or subnet.prefixlen != 24: raise ValueError()
        demo_test=config.get('allowDemoTestPassword',False)
        if type(demo_test) is not bool or demo_test and config['profile']!='demo': raise ValueError()
        for k in SECRET_KEYS:
            password = config['secrets'][k]
            if not valid_secret(password,k,k=='seed' and demo_test): raise ValueError()
        if 'verificationCredentials' in config:
            # Existing identities may have a different/legacy password. Probe
            # credentials never set or reset an account, and never relax the
            # policy above for newly generated installation/seed secrets.
            probe=config['verificationCredentials']
            if not isinstance(probe,dict) or set(probe)!={'userNameOrEmail','password'}:raise ValueError()
            if any(not isinstance(probe[k],str) or not 1<=len(probe[k])<=(256 if k=='userNameOrEmail' else 1024) or '\x00' in probe[k] for k in probe):raise ValueError()
        if config.get('tailnet') is not None:
            if not isinstance(config['tailnet'],dict):raise ValueError()
            from .tailnet import validate_tailnet
            validate_tailnet(config['tailnet'])
    except (KeyError,TypeError,ValueError):
        raise ConfigError('Incomplete/incompatible private configuration or weak password; restore the matching configuration, never reset volumes.') from None
    return config

def instance_dir(data_dir,instance):
    base=Path(data_dir).resolve(); path=base/validate_instance(instance)
    if path.is_symlink() or path.exists() and path.resolve().parent != base:
        raise ConfigError('Symlink instance paths are not allowed.')
    return path

def load(data_dir, instance):
    path=instance_dir(data_dir,instance)/'instance.json'
    try: config=validate(json.loads(path.read_text()))
    except (OSError,json.JSONDecodeError): raise ConfigError('Private instance configuration unavailable; do not regenerate for an existing volume.') from None
    if config['instance'] != instance: raise ConfigError('Instance/config mismatch.')
    return config

def private_write(path, content):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    if path.is_symlink(): raise ConfigError('Refusing secret symlink.')
    flags=os.O_WRONLY|os.O_CREAT|os.O_TRUNC
    fd=os.open(path,flags,0o600)
    with os.fdopen(fd,'w') as stream:
        stream.write(content);stream.flush();os.fsync(stream.fileno())
    path.chmod(0o600)

def read_demo_test_password(path):
    """Read literal private input, never normalize it or echo it in errors."""
    import stat
    path=Path(path).absolute()
    if any(p.is_symlink() for p in (path,*path.parents)):
        raise ConfigError('Demo password input must not be a symlink.')
    if os.name=='posix' and path.parent.stat().st_mode & 0o077:
        raise ConfigError('Demo password input directory must be private (0700).')
    fd=os.open(path,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0)|getattr(os,'O_NONBLOCK',0))
    try:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or os.name=='posix' and (info.st_mode & 0o077 or info.st_uid!=os.getuid()):
            raise ConfigError('Demo password input must be an owned private regular file (0600).')
        data=os.read(fd,101)
        try:password=data.decode('ascii')
        except UnicodeError:raise ConfigError('Demo password input is incompatible; literal input was not changed.') from None
        if not valid_secret(password,'seed',True):
            raise ConfigError('Demo password input must meet Identity policy and seed transport limits; literal input was not changed.')
        return password
    finally:os.close(fd)


def create(data_dir, instance, profile, source, web_port, api_port, subnet, tailnet=None, *, demo_test_password=None, allow_demo_test_password=False):
    path=instance_dir(data_dir,instance)
    if path.exists(): raise ConfigError('Instance already exists; no configuration rotated.')
    if type(allow_demo_test_password) is not bool or (demo_test_password is not None)!=allow_demo_test_password:
        raise ConfigError('Demo password input requires explicit permission and a private file.')
    if allow_demo_test_password and profile!='demo':
        raise ConfigError('Test password exception is only available to the explicit demo profile.')
    config=dict(schema=1,instance=instance,profile=profile,source=source,web_port=web_port,api_port=api_port,subnet=subnet,
                secrets={k:'Aa9!'+secrets.token_urlsafe(36) for k in SECRET_KEYS},tailnet=tailnet)
    if allow_demo_test_password:
        config['allowDemoTestPassword']=True
        config['secrets']['seed']=demo_test_password
    validate(config);path.mkdir(parents=True,mode=0o700)
    private_write(path/'instance.json',json.dumps(config,indent=2)+'\n')
    return config

@contextlib.contextmanager
def lock(data_dir,instance):
    # O_EXCL is available on Windows too. An abandoned lock is diagnosed, never silently removed.
    base=Path(data_dir);base.mkdir(parents=True,exist_ok=True,mode=0o700)
    path=base/(validate_instance(instance)+'.lock')
    try: fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError: raise ConfigError('Instance busy or stale lock; inspect owner before explicit recovery.') from None
    try:
        os.write(fd,str(os.getpid()).encode());os.close(fd);yield
    finally: path.unlink()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
