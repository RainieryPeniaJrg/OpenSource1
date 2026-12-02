"""Six-role release, explicit transport, product-only context (no legacy edits)."""
import hashlib,json,re,tarfile
from pathlib import Path
from .config import ConfigError
from .release import PROJECTS,BLOCKED,SUFFIXES
ROLES=('api','web','worker','bootstrap','gateway','cliente')
DOCKERFILES=('Dockerfile.api','Dockerfile.blazor','Dockerfile.worker','Dockerfile.bootstrap','Dockerfile.gateway','Dockerfile.cliente')
ID=re.compile(r'sha256:[0-9a-f]{64}\Z')
HEX=re.compile(r'[0-9a-f]{64}\Z')
def validate_lock(lock):
    try:
        h=lock['sourceManifestSha256']
        if lock['schemaVersion']!=2 or lock['platform']!='linux/amd64' or not HEX.fullmatch(h) or lock['releaseId']!='p3c-'+h[:16] or set(lock['images'])!=set(ROLES):raise ValueError()
        for entry in lock['images'].values():
            if not isinstance(entry['repository'],str) or not re.fullmatch(r'[a-z0-9][a-z0-9._:/-]*',entry['repository']):raise ValueError()
            if not ID.fullmatch(entry['localImageId']):raise ValueError()
            digest=entry['registryDigest']
            if digest is not None and not ID.fullmatch(digest):raise ValueError()
            if entry['effectiveReference'] not in (entry['localImageId'],entry['repository']+'@'+digest if digest else None):raise ValueError()
    except (KeyError,TypeError,ValueError):raise ConfigError('Invalid six-role v2 release metadata/binding; no transport fallback.') from None
    return lock

def resolve(lock,enabled,registry=True):
    validate_lock(lock)
    if type(enabled) is not bool:raise ConfigError('Explicit cliente activation required.')
    if registry and any(not e['registryDigest'] for e in lock['images'].values()):raise ConfigError('Registry release requires six real digests.')
    return {s:(lock['images'][s]['repository']+'@'+lock['images'][s]['registryDigest'] if registry else lock['images'][s]['localImageId']) for s in ROLES if s!='cliente' or enabled}

def context_files_v2(root):
    root=Path(root);result=[]
    for name in sorted(PROJECTS|{'OpenSource1.Cliente'}):
        directory=root/'src'/name
        if not (directory/(name+'.csproj')).is_file():raise ConfigError('Required v2 project missing: '+name)
        for p in directory.rglob('*'):
            rel=p.relative_to(root)
            if any(x in BLOCKED or x.startswith('.env') for x in rel.parts) or p.name.endswith(SUFFIXES) or p.name.startswith('appsettings'):continue
            if p.is_symlink():raise ConfigError('Release source symlink forbidden.')
            if p.is_file():result.append(p)
    for name in DOCKERFILES:
        p=root/name
        if p.is_symlink() or not p.is_file():raise ConfigError('Required v2 Dockerfile missing.')
        result.append(p)
    # Only known build-critical root inputs, never root-wide recursive copies.
    for name in ('Directory.Build.props','Directory.Build.targets','Directory.Packages.props','NuGet.Config','nuget.config','global.json'):
        p=root/name
        if p.is_symlink():raise ConfigError('Build input symlink forbidden.')
        if p.is_file():result.append(p)
    return sorted(result)

def create_context_v2(root,destination):
    root=Path(root);files=context_files_v2(root)
    manifest={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    destination=Path(destination)
    if destination.exists():raise ConfigError('Release context is create-once; use a new output directory.')
    destination.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    with tarfile.open(destination,'w') as archive:
        for p in files:archive.add(p,arcname=str(p.relative_to(root)),recursive=False)
    destination.chmod(0o600)
    return {'sourceManifestSha256':hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest(),'files':manifest,'contextSha256':hashlib.sha256(destination.read_bytes()).hexdigest()}
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
