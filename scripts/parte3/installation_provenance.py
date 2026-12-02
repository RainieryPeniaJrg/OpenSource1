"""Fail-closed binding to the installation's OWN executed source epoch.

No search for a convenient current snapshot. Legacy receipts require real rerun.
All config references below are private paths/hashes, never credential values.
"""
import hashlib,json
from pathlib import Path
from .config import ConfigError

REQUIRED=('scripts/axion.py','scripts/parte3_verify.py','scripts/parte3_runtime_campaign.py',
          'scripts/parte3/config.py','scripts/parte3/runtime.py','scripts/parte3/tailnet.py',
          'scripts/parte3/backup.py','scripts/parte3/release.py','scripts/parte3/installation_provenance.py',
          'tests/bootstrap/install/test_runtime_install.py','tests/e2e/parte3-local-runtime-smoke.mjs',
          'docker-compose.parte3.yml','deploy/parte3/images.lock.json')

def sha(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def input_paths(root):
    return sorted(set(REQUIRED)|{str(p.relative_to(root)) for directory in ('scripts/parte3','tests/bootstrap/install','deploy/parte3') for p in (root/directory).rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ('.pyc','.log')})

def capture_binding(source,root):
    from . import runtime
    records=json.loads(Path(source['path']).read_text())['files']
    paths=input_paths(root)
    if sha(source['path'])!=source['sha256'] or any(p not in records or records[p]['sha256']!=sha(root/p) for p in paths):
        raise ConfigError('Installation inputs do not match its source manifest.')
    lock=json.loads((root/'deploy/parte3/images.lock.json').read_text())
    return {'schemaVersion':1,'sourceManifest':dict(source),'inputs':{p:sha(root/p) for p in paths},
            'imageIds':runtime.locked_image_ids(lock),'contextSha256':lock['sourceManifestSha256'],'configurations':[]}

def verify_reuse(prior,root):
    try:
        original=next(s for s in prior['steps'] if s['name']=='fresh-warm-backup-restore')
        cases=original['cases']
        if original['exit_code'] or len(cases)!=7 or len({c['name'] for c in cases})!=7 or any(c['outcome']!='Passed' for c in cases):raise ValueError('Installation cases not complete/passed.')
        if sha(original['log'])!=original['sha256']:raise ValueError('Raw installation log corrupt.')
        binding=original['installationBinding'];source=binding['sourceManifest']
        if binding['schemaVersion']!=1 or source!=prior['source_manifest']:raise ValueError('Source manifest is not this receipt execution epoch.')
        if sha(source['path'])!=source['sha256']:raise ValueError('Executed source manifest absent/corrupt.')
        records=json.loads(Path(source['path']).read_text())['files']
        paths=input_paths(root)
        if set(binding['inputs'])!=set(paths):raise ValueError('Installation input set incomplete or changed.')
        if any(records[p]['sha256']!=binding['inputs'][p] or sha(root/p)!=binding['inputs'][p] for p in paths):raise ValueError('Executed installation input changed.')
        lock=json.loads((root/'deploy/parte3/images.lock.json').read_text())
        ids={s:lock['images'][s]['localImageId'] for s in ('api','web','worker','bootstrap','gateway')}
        if ids!=binding['imageIds'] or lock['sourceManifestSha256']!=binding['contextSha256']:raise ValueError('Installation image identities changed.')
        if any(sha(x['path'])!=x['sha256'] for x in binding['configurations']):raise ValueError('Executed private configuration changed.')
        return original
    except (OSError,ValueError,KeyError,TypeError,StopIteration) as error:
        raise ConfigError('Installation reuse rejected; actual installation rerun required: '+str(error)) from None
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
