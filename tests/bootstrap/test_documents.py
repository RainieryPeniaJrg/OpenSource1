"""T17 contract gates; actual generated artifacts, not a count-only PASS."""
import importlib.util,json,subprocess,sys,tempfile,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/entregable-parte-3'
NAMES=['README.md','requisitos.md','matriz-cumplimiento.md','arquitectura.md','modelo-datos.md','api.md','mensajeria.md','cliente-consumidor-diseno.md','instalacion-y-recuperacion.md','guion-demo.md','informe-final.md']

class DocumentationTests(unittest.TestCase):
 def test_required_sources_are_substantive(self):
  for name in NAMES:
   with self.subTest(name=name):
    p=OUT/name;self.assertTrue(p.is_file(),name);self.assertGreater(p.stat().st_size,500)
 def test_collection_exact_routes_bearer_and_idempotency(self):
  p=OUT/'api.postman_collection.json';self.assertTrue(p.is_file(),'collection not delivered')
  c=json.loads(p.read_text());self.assertEqual('bearer',c['auth']['type'])
  routes={i['request']['method']+' '+i['request']['url'].replace('{{baseUrl}}','').split('?')[0] for i in c['item']}
  self.assertTrue({'GET /api/productos','GET /api/productos/{{productoId}}','GET /api/clientes/{{clienteId}}','POST /api/ventas','GET /api/facturas/{{facturaId}}'}<=routes)
  posts=[i for i in c['item'] if i['request']['method']=='POST' and i['request']['url']=='{{baseUrl}}/api/ventas']
  self.assertTrue(any(h['key']=='Idempotency-Key' for i in posts for h in i['request']['header']))
  e=json.loads((OUT/'api.postman_environment.json').read_text())
  self.assertTrue(all(not x['value'] for x in e['values'] if x['key'] in ('token','password')))
 def test_client_is_design_only_and_runtime_names_current(self):
  s=(OUT/'cliente-consumidor-diseno.md').read_text();self.assertIn('DISEÑADO / NO IMPLEMENTADO',s)
  for value in ['userNameOrEmail','accessToken','expiresAtUtc','tamanoPagina','pagina','NO APROBADA']:self.assertIn(value,s)
 def test_editable_and_pdf_outputs_open(self):
  for name in ['AxionERP - Entregable 3ra Parte.docx','AxionERP - Presentacion Entregable 3.pptx']:
   p=OUT/name;self.assertTrue(p.is_file(),name)
   with zipfile.ZipFile(p) as z:self.assertIsNone(z.testzip());self.assertIn('[Content_Types].xml',z.namelist())
  for name in ['AxionERP - Entregable 3ra Parte.pdf','AxionERP - Presentacion Entregable 3.pdf']:
   p=OUT/name;self.assertTrue(p.is_file(),name)
   self.assertEqual(0,subprocess.run(['pdfinfo',str(p)],capture_output=True).returncode)
 def audit_module(self):
  p=ROOT/'scripts/parte3_evidence_audit.py';self.assertTrue(p.is_file(),'auditor not delivered')
  spec=importlib.util.spec_from_file_location('audit_docs',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
 def test_missing_link_is_rejected(self):
  m=self.audit_module()
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);p=root/'a.md';p.write_text('[broken](missing.md)')
   self.assertTrue(m.check_links([p],root))
   (root/'missing.md').write_text('# exists');self.assertEqual([],m.check_links([p],root))
 def test_missing_or_corrupt_evidence_is_rejected(self):
  m=self.audit_module()
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'raw';self.assertTrue(m.verify_references([{'path':str(p),'sha256':'0'*64}]))
   p.write_text('real');self.assertTrue(m.verify_references([{'path':str(p),'sha256':'0'*64}]))
 def test_secret_canary_inside_office_is_rejected(self):
  m=self.audit_module()
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'test.docx'
   with zipfile.ZipFile(p,'w') as z:z.writestr('word/document.xml','<t>AXION_CANARY_T17</t>')
   self.assertTrue(m.scan_files([p],[b'AXION_CANARY_T17']))
 def test_delivery_has_no_private_paths_or_symlinks(self):
  p=OUT/'distribucion/axionerp-parte3.zip';self.assertTrue(p.is_file(),'distribution not delivered')
  with zipfile.ZipFile(p) as z:
   self.assertIsNone(z.testzip())
   for n in z.namelist():
    self.assertFalse(any(x in Path(n).parts for x in ['.local','.git','.superpowers','node_modules','bin','obj','backups']))
    self.assertFalse(n.endswith(('.sql','.dump','.log','.key','.pem')))
 def test_live_collection_has_real_results(self):
  p=OUT/'evidencia-publica/coleccion-resultados.json';self.assertTrue(p.is_file(),'execution receipt missing')
  r=json.loads(p.read_text());self.assertTrue(r['ownedLab']);self.assertGreaterEqual(len(r['cases']),12)
  self.assertTrue(all(c['expected']==c['actual'] for c in r['cases']))
  self.assertTrue({200,201,400,401,403,404,409}<=set(c['actual'] for c in r['cases']))
 def test_requirement_table_reserves_width_for_description(self):
  import xml.etree.ElementTree as ET
  with zipfile.ZipFile(OUT/'AxionERP - Entregable 3ra Parte.docx') as z:
   root=ET.fromstring(z.read('word/document.xml'))
  ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
  tables=[t for t in root.findall('.//w:tbl',ns) if 'Estado/requisito' in ''.join(t.itertext())]
  self.assertEqual(1,len(tables))
  cols=[int(c.attrib['{'+ns['w']+'}w']) for c in tables[0].findall('w:tblGrid/w:gridCol',ns)]
  self.assertLessEqual(cols[0],1500);self.assertGreaterEqual(cols[1],8000)
 def test_secret_canary_compressed_pdf_inside_zip_is_rejected(self):
  m=self.audit_module()
  # A real generated PDF, mutated only in a private disposable test copy.
  sys.path.insert(0,str(ROOT/'.local/parte3/docs-py'))
  import pymupdf
  with tempfile.TemporaryDirectory() as t:
   pdf=Path(t)/'nested.pdf';d=pymupdf.open();page=d.new_page();page.insert_text((50,50),'AXION_CANARY_T17');d.save(pdf,deflate=True);d.close()
   p=Path(t)/'archive.zip'
   with zipfile.ZipFile(p,'w',compression=zipfile.ZIP_DEFLATED) as z:z.write(pdf,'nested.pdf')
   self.assertTrue(m.scan_files([p],[b'AXION_CANARY_T17']))
 def test_logical_er_diagram_is_delivered_and_embedded(self):
  import hashlib
  p=OUT/'recursos/modelo-er.png';self.assertTrue(p.is_file(),'logical ER not delivered')
  with zipfile.ZipFile(OUT/'AxionERP - Entregable 3ra Parte.docx') as z:
   self.assertIn(hashlib.sha256(p.read_bytes()).hexdigest(),{hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist() if n.startswith('word/media/')})
 def test_generator_receipt_matches_current_outputs_and_renders(self):
  import hashlib
  base=ROOT/'.local/parte3/recovery-20261117/docs'
  p=Path(json.loads((base/'latest-generator.json').read_text())['receipt']);v=json.loads(p.read_text())
  for name,r in v['outputs'].items():self.assertEqual(r['sha256'],hashlib.sha256((OUT/name).read_bytes()).hexdigest())
  self.assertEqual(44,len(v['renders']))
  for r in v['renders']:self.assertEqual(r['sha256'],hashlib.sha256(Path(r['path']).read_bytes()).hexdigest())
 def test_diagram_labels_fit_their_boxes(self):
  from PIL import ImageFont
  font=next(p for p in [Path('/usr/share/fonts/TTF/DejaVuSans.ttf'),Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')] if p.is_file())
  f=ImageFont.truetype(str(font),27)
  for p in (OUT/'recursos').glob('*.json'):
   value=json.loads(p.read_text())
   if not isinstance(value,dict) or 'boxes' not in value:continue
   for x,y,w,h,lines in value['boxes']:
    for line in lines:self.assertLessEqual(f.getlength(line),w-36,(p.name,line))
    self.assertLessEqual(18+(len(lines)-1)*37+32,h)
 def test_all_delivered_local_links_resolve(self):
  m=self.audit_module();self.assertEqual([],m.check_links(list(OUT.glob('*.md')),ROOT))

class DocumentCopyRegressionTests(unittest.TestCase):
 """R-DOC-01: copy the generated Word, never run the installation."""
 def code_blocks(self):
  import xml.etree.ElementTree as ET
  ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
  with zipfile.ZipFile(OUT/'AxionERP - Entregable 3ra Parte.docx') as z:
   doc=ET.fromstring(z.read('word/document.xml'))
  blocks=[];current=[]
  for p in doc.findall('.//w:body/w:p',ns):
   code=any(f.get('{'+ns['w']+'}ascii')=='Courier New' for f in p.findall('.//w:rFonts',ns))
   if code:current.append(''.join(p.itertext()))
   elif current:blocks.append('\n'.join(current));current=[]
  if current:blocks.append('\n'.join(current))
  return blocks
 def test_word_json_copy_parses_and_preserves_source_values(self):
  import re
  source=re.findall(r'```json\n(.*?)```',(OUT/'api.md').read_text(),re.S)
  copied=[b for b in self.code_blocks() if b.lstrip().startswith('{')]
  self.assertEqual(len(source),len(copied));self.assertGreater(len(copied),0)
  for original,actual in zip(source,copied):
   self.assertEqual(json.loads(original),json.loads(actual))
 def test_pdf_json_copy_preserves_source_without_page_footer_inside_code(self):
  import re
  text=subprocess.check_output(['pdftotext',str(OUT/'AxionERP - Entregable 3ra Parte.pdf'),'-']).decode()
  start=re.search(r'\{\s*"clienteId"',text);self.assertIsNotNone(start);assert start
  actual,_=json.JSONDecoder().raw_decode(text[start.start():])
  source=re.search(r'```json\n(.*?)```',(OUT/'api.md').read_text(),re.S);assert source
  self.assertEqual(json.loads(source.group(1)),actual)
 def test_word_shell_copy_preserves_all_arguments_without_product_execution(self):
  import re,shlex
  source=re.findall(r'```bash\n(.*?)```',(OUT/'instalacion-y-recuperacion.md').read_text(),re.S)
  copied=[b for b in self.code_blocks() if b.startswith('python3 scripts/axion.py')]
  self.assertEqual(len(source),len(copied));self.assertEqual(3,len(copied))
  # Only a shell function is invoked: no Python, Docker, network or product.
  intercept='python3() { printf "%s\\0" "$@"; printf "\\0"; };\n'
  for original,actual in zip(source,copied):
   want=b''.join(b''.join(x.encode()+b'\0' for x in shlex.split(line)[1:])+b'\0' for line in original.strip().splitlines())
   result=subprocess.run(['bash','--noprofile','--norc','-eu','-c',intercept+actual],capture_output=True)
   self.assertEqual(0,result.returncode,result.stderr.decode());self.assertEqual(want,result.stdout)

class TraceabilityRegressionTests(unittest.TestCase):
 def test_every_requirement_resolves_to_executed_receipts_not_review_opinions(self):
  index=json.loads((OUT/'evidencia-publica/indice.json').read_text())
  self.assertEqual([str(i) for i in range(1,14)]+['T1','T2','T3','T4'],[r['id'] for r in index.get('requirements',[])])
  evidence={r['id']:r for r in index['evidence']}
  self.assertIn('E-T17',evidence)
  for row in index['requirements']:
   self.assertTrue(row['executions'],row['id'])
   for ref in row['evidenceIds']:self.assertIn(ref,evidence)
  spec=importlib.util.spec_from_file_location('audit_trace',ROOT/'scripts/parte3_evidence_audit.py');assert spec and spec.loader;m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
  self.assertEqual([],m.verify_traceability(index,OUT))
 def test_missing_id_receipt_capture_or_hash_fails_closed(self):
  import copy
  spec=importlib.util.spec_from_file_location('audit_trace_negative',ROOT/'scripts/parte3_evidence_audit.py');assert spec and spec.loader;m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
  index=json.loads((OUT/'evidencia-publica/indice.json').read_text())
  self.assertTrue(index.get('requirements'),'no per-requirement map to validate')
  self.assertTrue(hasattr(m,'verify_traceability'),'trace auditor absent')
  for mutate in [
   lambda x:x['requirements'][0].update(evidenceIds=['E-MISSING']),
   lambda x:x['requirements'][0].update(executions=['EX-MISSING']),
   lambda x:x['executions'][0]['receipt'].update(file='missing.json'),
   lambda x:x['executions'][0]['receipt'].update(sha256='0'*64),
   lambda x:x['requirements'][10].update(captures=['recursos/missing.png']),
   lambda x:x['captures'][0].update(sha256='0'*64),
   lambda x:x['executions'][0]['provenance'].update(source=None),
  ]:
   with self.subTest(mutation=repr(mutate)):
    broken=copy.deepcopy(index);mutate(broken);self.assertTrue(m.verify_traceability(broken,OUT))

if __name__=='__main__':unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
