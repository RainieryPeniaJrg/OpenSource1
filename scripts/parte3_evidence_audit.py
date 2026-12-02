"""Fail-closed T17 evidence/link/artifact audit. Never prints secret values."""
import argparse,base64,hashlib,io,json,re,subprocess,sys,urllib.parse,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/entregable-parte-3'

def check_links(paths,root):
 errors=[];root=Path(root).resolve()
 for p in paths:
  for link in re.findall(r'!?\[[^\]]*\]\(([^)]+)\)',p.read_text()):
   if re.match(r'^[a-z]+:',link) or link.startswith('#'):continue
   target=(p.parent/urllib.parse.unquote(link.split('#')[0])).resolve()
   if not target.is_relative_to(root) or not target.exists():errors.append({'file':str(p),'missing':link})
 return errors

def verify_references(records):
 errors=[]
 for r in records:
  p=Path(r['path'])
  if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=r['sha256']:errors.append({'reference':str(p),'cause':'missing-or-corrupt'})
 return errors

def verify_traceability(index,root,private_locator=None):
 """Resolve17 rows to sanitized executions; optionally verify private custody.
 No review opinion can satisfy an execution. Never prints raw data/values.
 """
 errors=[];root=Path(root).resolve()
 def fail(label):errors.append({'traceability':label,'cause':'missing-corrupt-or-unresolved'})
 def digest(value):return isinstance(value,str) and re.fullmatch(r'[a-f0-9]{64}',value) is not None
 def public_file(record):
  if not isinstance(record,dict) or not digest(record.get('sha256')):raise ValueError('invalid file hash')
  p=(root/record['file']).resolve()
  if not p.is_relative_to(root) or not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=record['sha256']:raise ValueError('invalid public file')
  return p
 try:
  rows=index['requirements'];evidence={r['id']:r for r in index['evidence']};executions={r['id']:r for r in index['executions']};captures={r['path']:r for r in index['captures']}
  if [r['id'] for r in rows]!=[str(i) for i in range(1,14)]+['T1','T2','T3','T4']:fail('17 requirement IDs')
  if len(evidence)!=len(index['evidence']) or len(executions)!=len(index['executions']) or len(captures)!=len(index['captures']):fail('duplicate IDs')
  if not {'E-IN','E-RT','E-UI','E-DEMO','E-COL','E-T17'}<=set(evidence):fail('required evidence IDs')
  for ident,ev in evidence.items():
   if not ev.get('executions') or not set(ev['executions'])<=set(executions):fail(ident)
  receipts={}
  for ident,ex in executions.items():
   try:
    r=json.loads(public_file(ex['receipt']).read_text());receipts[ident]=r
    if r['id']!=ident or not digest(r['rawReceiptSha256']) or r['exit']!=0 or not r['command'] or ex['command']!=r['command']:raise ValueError('execution metadata')
    names=[c['name'] for c in r['cases']]
    if not names or len(set(names))!=len(names) or ex['cases']!=names or any(c['outcome']!='Passed' for c in r['cases']):raise ValueError('case identities/outcomes')
    if r['provenance']!=ex['provenance']:raise ValueError('provenance mismatch')
    for k in ['source','context']:
     p=ex['provenance'][k]
     if not (isinstance(p,dict) and (digest(p.get('sha256')) or p.get('notApplicable'))):raise ValueError('source/context')
    im=ex['provenance']['image']
    if not im.get('notApplicable'):
     if not im.get('ids') or not digest(im.get('proofSha256')):raise ValueError('image proof')
     if any(not re.fullmatch(r'sha256:[a-f0-9]{64}',v) for v in im['ids'].values()):raise ValueError('image IDs')
   except (KeyError,TypeError,ValueError,OSError):fail(ident)
  for name,cap in captures.items():
   try:
    public_file({'file':name,'sha256':cap['sha256']})
    if cap['execution'] not in executions:raise ValueError('capture execution')
    if cap.get('source'):
     if cap['source'] not in captures or cap['sourceSha256']!=captures[cap['source']]['sha256'] or len(cap['rectangle'])!=4:raise ValueError('crop source')
    elif not cap.get('case') or cap['case'] not in executions[cap['execution']]['cases'] or not digest(cap.get('provenanceSha256')):raise ValueError('capture provenance')
   except (KeyError,TypeError,ValueError,OSError):fail(name)
  for row in rows:
   try:
    if not row['evidenceIds'] or not set(row['evidenceIds'])<=set(evidence):raise ValueError('evidence ID')
    if not row['executions'] or not set(row['executions'])<=set(executions):raise ValueError('execution ID')
    allowed={x for eid in row['evidenceIds'] for x in evidence[eid]['executions']}
    if not set(row['executions'])<=allowed:raise ValueError('evidence/execution binding')
    if set(row['cases'])!=set(row['executions']):raise ValueError('row case binding')
    for eid,names in row['cases'].items():
     if not names or not set(names)<=set(executions[eid]['cases']):raise ValueError('case selector')
    if not set(row['captures'])<=set(captures):raise ValueError('capture ID')
    if not row['captures'] and not row.get('captureNotApplicable'):raise ValueError('capture reason')
   except (KeyError,TypeError,ValueError):fail('requirement '+str(row.get('id')))
  if private_locator is not None:
   if set(private_locator['executions'])!=set(executions):fail('private execution IDs')
   for ident,loc in private_locator['executions'].items():
    raw=loc['rawReceipt'];errors+=verify_references([raw,loc['source'],*loc['logs'],*loc['references'],loc['publicReceipt']])
    r=receipts.get(ident,{})
    if raw['sha256']!=r.get('rawReceiptSha256') or loc['source']['sha256']!=r.get('provenance',{}).get('source',{}).get('sha256') or loc['cases']!=r.get('cases') or loc['command']!=r.get('command'):fail('private binding '+ident)
    # Match selected outcomes to the underlying executed case/phase, not
    # merely a second copy of the author metadata in the locator.
    raw_data=json.loads(Path(raw['path']).read_text());available={}
    for c in raw_data.get('cases',[]):
     outcome=c.get('outcome')
     if 'actual' in c:outcome='Passed' if c['actual']==c['expected'] else 'Failed'
     available[c['name']]=outcome
    for step in raw_data.get('steps',[]):
     if 'passed' in step:available[step['name']]='Passed' if step['passed'] else 'Failed'
    if ident=='EX-UPGRADE':
     if raw_data['sourceUnchanged'] and raw_data['physicalCopyVerified'] and raw_data['restore']['restoreTested'] and raw_data['restore']['login']=='verified':available['tests/integral/test_upgrade_copy.py::run (standalone)']='Passed'
    if ident=='EX-UI':
     for report in raw_data['browser_reports']:
      report_data=json.loads(Path(report['path']).read_text())
      if 'records' not in report_data:continue
      for line in Path(report_data['records']).read_text().splitlines():
       c=json.loads(line);available[c['route']+' @ '+str(c['width'])+' '+c['theme']]='Passed' if c['status']=='passed' else 'Failed'
    if not available:
     sys.path.insert(0,str(ROOT/'scripts'))
     from parte3.receipts import read_unittest
     for log in loc['logs']:
      for c in read_unittest(Path(log['path']).read_text()):available[c['name']]=c['outcome']
    if any(available.get(c['name'])!='Passed' for c in loc['cases']):fail('raw executed cases '+ident)
   errors+=verify_references(private_locator['references'])
   for name,loc in private_locator['captures'].items():
    errors+=verify_references([loc])
    if name not in captures or loc['sha256']!=captures[name]['sha256']:fail('private capture '+name)
 except (KeyError,TypeError,ValueError,OSError):fail('schema')
 return errors

def scan_files(paths,needles):
 hits=[]
 def check(raw,label):
  if any(n and n in raw for n in needles):hits.append({'file':label,'cause':'private-value-match'})
  if re.search(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|eyJ[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}',raw):hits.append({'file':label,'cause':'auth-material-pattern'})
 def packed(raw,label,depth=0):
  check(raw,label)
  if raw.startswith(b'%PDF-'):
   check(subprocess.check_output(['pdftotext','-','-'],input=raw),label+'#extracted-pdf-text')
  if raw.startswith(b'PK\x03\x04'):
   if depth>3:raise ValueError('Archive nesting too deep')
   with zipfile.ZipFile(io.BytesIO(raw)) as z:
    for n in z.namelist():
     if z.getinfo(n).file_size>50*1024*1024:raise ValueError('Unbounded archive member')
     packed(z.read(n),label+'!'+n,depth+1)
 for p in paths:
  if p.is_symlink():hits.append({'file':str(p),'cause':'symlink'});continue
  packed(p.read_bytes(),str(p))
  if p.suffix.lower()=='.pdf':
   text=subprocess.check_output(['pdftotext',str(p),'-']);check(text,str(p)+'#extracted-text')
 return hits

def private_needles():
 from parte3.config import load
 c=load(ROOT/'.local/parte3/instances','tailnet');values=list(c['secrets'].values())
 if c.get('verificationCredentials'):values.append(c['verificationCredentials']['password'])
 p=ROOT/'.local/parte3/owner-inputs/demo-seed-password.txt'
 if p.is_file():values.append(p.read_text())
 result=set()
 for value in values:
  if not isinstance(value,str) or not value:continue
  b=value.encode();result.update([b,base64.b64encode(b),urllib.parse.quote(value,safe='').encode(),json.dumps(value)[1:-1].encode()])
 return list(result)

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--private',action='store_true');parser.add_argument('--receipt',type=Path);args=parser.parse_args()
 errors=check_links(list(OUT.glob('*.md')),ROOT)
 private=ROOT/'.local/parte3/recovery-20261117/docs'
 index=json.loads((OUT/'evidencia-publica/indice.json').read_text())
 locator=json.loads((private/'fix-round-1/trace-localizer.json').read_text()) if args.private else None
 errors+=verify_traceability(index,OUT,locator)
 if args.private:
  errors+=verify_references(json.loads((private/'required-evidence.json').read_text()))
 else:
  public=[{'path':str(OUT/x['path']),'sha256':x['sha256']} for x in index['captures']]
  public += [{'path':str(OUT/'evidencia-publica'/x['file']),'sha256':x['sha256']} for x in index['evidence'] if x.get('file')]
  errors+=verify_references(public)
 files=[p for p in OUT.rglob('*') if p.is_file() and 'evidencias' not in p.relative_to(OUT).parts and 'node_modules' not in p.parts]
 errors+=scan_files(files,private_needles() if args.private else [])
 manifest={str(p.relative_to(OUT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
 receipt={'status':'failed' if errors else 'passed','errors':errors,'checkedFiles':len(files),'privateValuesChecked':args.private,'files':manifest,'scope':'Selected current public deliverables only; excludes immutable historical evidence directory, never distribute it.'}
 target=args.receipt or private/'audit.json';target.parent.mkdir(parents=True,exist_ok=True,mode=0o700);target.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps({'status':receipt['status'],'errors':len(errors),'checkedFiles':len(files),'receipt':str(target)}));return bool(errors)
if __name__=='__main__':sys.exit(main())
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
