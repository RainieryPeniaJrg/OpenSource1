"""Allowlisted distribution, never a ZIP of the working directory."""
import hashlib,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from parte3.release import context_files
OUT=ROOT/'docs/entregable-parte-3'

def main():
 files=set(context_files(ROOT))
 files.update(p for p in (ROOT/'deploy/parte3').rglob('*') if p.is_file())
 files.update(ROOT/p for p in ['docker-compose.parte3.yml','docker-compose.parte3.tailnet.yml','init-postgres.sh','scripts/axion.py','scripts/parte3_documento.py','scripts/parte3_evidence_audit.py','scripts/parte3_bundle.py','scripts/parte3_figures.py','scripts/parte3_collection.py','scripts/parte3_verify.py','tests/e2e/scripts/parte3-deck.cjs'])
 files.update(p for p in (ROOT/'scripts/parte3').glob('*.py'))
 files.update(p for d in ['tests/OpenSource1.Parte3Tests','tests/integral'] for p in (ROOT/d).rglob('*') if p.is_file() and not any(x in p.parts for x in ['bin','obj','__pycache__']))
 files.update(ROOT/p for p in ['tests/bootstrap/test_documents.py','tests/e2e/parte3-tailnet-security.mjs','tests/e2e/parte3-routes.mjs','scripts/parte3_new_dotnet.py','scripts/parte3_global.py','scripts/parte3_runtime_campaign.py','scripts/parte3_image_audit.py'])
 files.update((ROOT/'tests/bootstrap').glob('test_t18_*.py'))
 files.update(p for p in (ROOT/'docs/superpowers').rglob('*') if p.is_file() and 'parte3' in p.name)
 files.update(p for p in OUT.rglob('*') if p.is_file() and not any(x in p.relative_to(OUT).parts for x in ['evidencias','distribucion','node_modules']))
 for n in ['LICENSE','LICENSE.md']:
  if (ROOT/n).is_file():files.add(ROOT/n)
 payload={}
 for p in sorted(files):
  rel=p.relative_to(ROOT)
  if p.is_symlink() or any(x in rel.parts for x in ['.local','.git','.superpowers','backups','node_modules','bin','obj','__pycache__']) or p.name.endswith(('.dump','.sql','.log','.pem','.key','.env')):raise ValueError('Forbidden distribution member: '+str(rel))
  payload[str(rel)]=p.read_bytes()
 payload['README-DISTRIBUCION.md']=b'AxionERP Parte 3\n\nSee docs/entregable-parte-3/README.md and instalacion-y-recuperacion.md. Build-local package, no published images/secrets/data. Original frozen regression suite is separately custodied and not redistributed. T18/registry/remote acceptance pending.\n'
 # A ZIP cannot recursively contain itself. Adapt only its own navigation links.
 readme='docs/entregable-parte-3/README.md'
 payload[readme]=payload[readme].decode().replace('[paquete](distribucion/axionerp-parte3.zip)','paquete ZIP entregado separadamente').replace('[manifest](distribucion/manifest.json)','[manifest interno](../../MANIFEST.sha256.json)').encode()
 manifest={k:hashlib.sha256(v).hexdigest() for k,v in sorted(payload.items())}
 data={'schemaVersion':1,'scope':'Product source + portable installer + selected new tests + academic docs; no instance data; no public image release','files':manifest}
 encoded=(json.dumps(data,sort_keys=True,indent=2)+'\n').encode();payload['MANIFEST.sha256.json']=encoded
 folder=OUT/'distribucion';folder.mkdir(exist_ok=True)
 target=folder/'axionerp-parte3.zip'
 with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for n,raw in sorted(payload.items()):
   info=zipfile.ZipInfo(n,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;z.writestr(info,raw)
 with zipfile.ZipFile(target) as z:
  assert z.testzip() is None
  assert sorted(z.namelist())==sorted(payload)
  assert all(hashlib.sha256(z.read(n)).hexdigest()==h for n,h in manifest.items())
 (folder/'manifest.json').write_bytes(encoded)
 (folder/'paquete.sha256').write_text(hashlib.sha256(target.read_bytes()).hexdigest()+'  '+target.name+'\n')
 print(json.dumps({'archive':str(target),'files':len(payload),'bytes':target.stat().st_size,'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'verified':True}))
if __name__=='__main__':main()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
