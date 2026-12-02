"""Generate editable academic T17 artifacts, convert and render every page.
Prerequisites: npm ci in docs/entregable-parte-3/generadores, soffice, Poppler.
Only owned output directories; never delete or modify old deliverables.
"""
import argparse,hashlib,json,os,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/entregable-parte-3'

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--no-render',action='store_true');args=parser.parse_args()
 private=ROOT/'.local/parte3/recovery-20261117/docs';private.mkdir(parents=True,exist_ok=True,mode=0o700)
 run=private/('generate-'+str(time.time_ns()));run.mkdir(mode=0o700)
 commands=[]
 def call(cmd):
  module_dir=next((p for p in [ROOT/'.local/parte3/docs-node/node_modules',OUT/'generadores/node_modules'] if p.is_dir()),None)
  env=dict(os.environ)
  if module_dir:env['NODE_PATH']=str(module_dir)
  p=subprocess.run(cmd,cwd=ROOT,env=env,capture_output=True,timeout=240);log=run/(str(len(commands))+'.log');log.write_bytes(p.stdout+p.stderr)
  commands.append({'command':cmd,'exit':p.returncode,'log':str(log),'sha256':hashlib.sha256(log.read_bytes()).hexdigest()})
  if p.returncode:raise RuntimeError('Generator failed; private log '+str(log))
 try:
  call(['node','tests/e2e/scripts/parte3-deck.cjs'])
  for name in ['AxionERP - Entregable 3ra Parte.docx','AxionERP - Presentacion Entregable 3.pptx']:
   call(['soffice','-env:UserInstallation='+str((run/'lo-profile').as_uri()),'--headless','--convert-to','pdf','--outdir',str(OUT),str(OUT/name)])
   pdf=(OUT/name).with_suffix('.pdf');assert pdf.is_file() and pdf.stat().st_size>10000
   call(['pdfinfo',str(pdf)])
   if not args.no_render:
    prefix=run/('informe' if name.endswith('.docx') else 'slides')
    call(['pdftoppm','-png','-r','100',str(pdf),str(prefix)])
  outputs={p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in OUT.iterdir() if p.suffix in ('.pdf','.docx','.pptx')}
  receipt={'status':'generated-not-visually-accepted','commands':commands,'outputs':outputs,'renders':[{'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(run.glob('*.png'))]}
  (run/'receipt.json').write_text(json.dumps(receipt,indent=2));(private/'latest-generator.json').write_text(json.dumps({'receipt':str(run/'receipt.json')},indent=2))
  print(json.dumps({'receipt':str(run/'receipt.json'),'outputs':outputs,'rendered':len(receipt['renders'])}))
 except Exception:
  (run/'failed-receipt.json').write_text(json.dumps({'commands':commands},indent=2));raise
if __name__=='__main__':main()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
