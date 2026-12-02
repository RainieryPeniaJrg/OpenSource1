"""Read-only cold volume inventory; execute only in a bounded helper container."""
import hashlib,json,os,stat,sys
from pathlib import Path
root=Path(sys.argv[1]);records={}
for p in sorted([root,*root.rglob('*')]):
    s=p.lstat();rel=str(p.relative_to(root));entry={'mode':stat.S_IMODE(s.st_mode),'uid':s.st_uid,'gid':s.st_gid,'size':s.st_size,'type':stat.S_IFMT(s.st_mode)}
    if p.is_symlink():
        entry['link']=os.readlink(p)
        if not p.resolve().is_relative_to(root.resolve()):raise RuntimeError('External symlink requires explicit tablespace/WAL copy: '+rel)
    elif p.is_file():
        h=hashlib.sha256()
        with p.open('rb') as f:
            for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
        entry['sha256']=h.hexdigest()
    records[rel]=entry
print(json.dumps(records,sort_keys=True))
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
