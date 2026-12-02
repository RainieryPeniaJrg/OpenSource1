"""Product-only context, candidate identity and serial bounded builds."""
import hashlib
import json
from pathlib import Path
import tarfile

PROJECTS={'OpenSource1.Core','OpenSource1.Application','OpenSource1.Infrastructure','OpenSource1.Api','OpenSource1.Blazor','OpenSource1.Bootstrap','OpenSource1.Worker'}
BLOCKED={'bin','obj','node_modules','logs','storage','uploads','backups','.git','.local','.superpowers'}
SUFFIXES=('.dump','.backup','.sql.gz','.tar','.tar.gz','.tgz','.zip','.key','.pem','.pfx','.log','.env')

def context_files(root):
    root=Path(root); result=[]
    for p in root.rglob('*'):
        rel=p.relative_to(root);parts=rel.parts
        selected=(len(parts)==1 and p.name.startswith('Dockerfile.')) or (len(parts)>2 and parts[0]=='src' and parts[1] in PROJECTS)
        if not selected or any(x in BLOCKED or x.startswith('.env') for x in parts) or p.name.endswith(SUFFIXES) or p.name.startswith('appsettings'):continue
        if p.is_symlink():raise ValueError('Source symlink forbidden in release context.')
        if p.is_file():result.append(p)
    return sorted(result)

def create_context(root, destination):
    root=Path(root);files=context_files(root)
    manifest={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    with tarfile.open(destination,'w') as tar:
        for p in files:tar.add(p,arcname=str(p.relative_to(root)),recursive=False)
    digest=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()
    return {'sourceManifestSha256':digest,'files':manifest,'contextSha256':hashlib.sha256(Path(destination).read_bytes()).hexdigest()}
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
