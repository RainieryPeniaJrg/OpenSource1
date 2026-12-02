"""Full deployed journey, independent SQL and actual PDF/XLSX assertions."""
import decimal,hashlib,json,subprocess,sys,unittest,xml.etree.ElementTree as ET,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from lab import Lab,ROOT,wait,private_write

class IntegralJourneyTests(unittest.TestCase):
    def test_01_ui_api_broker_down_reports_replay_and_all_persisted_joins(self):
        l=Lab().start()
        try:
            private_write(l.out/'state.json',json.dumps({'scope':'candidate-web','run':l.instance,'web':f"http://127.0.0.1:{l.c['web_port']}",'api':f"http://127.0.0.1:{l.c['api_port']}",'password':l.c['secrets']['seed']}))
            def browser(mode):
                p=subprocess.run(['node','tests/integral/journey.mjs',str(l.out),mode],cwd=ROOT,capture_output=True);(l.out/('journey-'+mode+'.log')).write_bytes(p.stdout+p.stderr)
                self.assertEqual(0,p.returncode,'browser '+mode+' failed; private raw log '+str(l.out));record=json.loads(p.stdout.decode().splitlines()[-1]);receipt=json.loads(Path(record['receipt']).read_text());self.assertTrue(receipt['cases']);self.assertTrue(all(x['outcome']=='passed' for x in receipt['cases']));return receipt
            browser('setup');data=json.loads((l.out/'journey-data.json').read_text());l.control('stop','rabbitmq')
            try:browser('sales')
            finally:l.control('start','rabbitmq')
            sales=json.loads((l.out/'journey-sales.json').read_text());joins=[]
            for sale,total in [(sales['ui'],236),(sales['api'],118)]:
                invoice=sale['facturaId'];rows=l.sql('SELECT "Id","Payload" FROM "IntegrationOutbox" WHERE "Payload"->>\'facturaId\'=%s',(invoice,));self.assertEqual(1,len(rows));event,payload=rows[0]
                self.assertEqual(data['buyer']['id'],payload['clienteId']);self.assertEqual(data['payer']['id'],payload['clienteFacturarAId']);self.assertEqual(total,payload['total']);l.wait_effect(str(event))
                inbox=l.scalar('SELECT count(*) FROM "IntegrationInbox" WHERE "EventId"=%s',(event,));self.assertEqual(1,inbox)
                movement=l.sql('SELECT "SocioNegocioId","ImporteOriginal" FROM "MovimientosCliente" WHERE "NumeroDocumento"=%s',(invoice,));self.assertEqual([( __import__('uuid').UUID(data['payer']['id']),total)],movement)
                joins.append({'facturaId':invoice,'ventaId':payload['ventaId'],'eventId':str(event),'clienteId':payload['clienteId'],'clienteFacturarAId':payload['clienteFacturarAId'],'productId':data['product']['id'],'total':total,'inboxCount':inbox,'notificationCount':1})
            self.assertEqual(27,l.scalar('SELECT sum("Cantidad") FROM "MovimientosProducto" WHERE "ProductoId"=%s',(data['product']['id'],)))
            private_write(l.out/'journey-joins.json',json.dumps(joins,indent=2));before=l.snapshot();receipt=browser('operations')
            wait(lambda:l.scalar('SELECT "PublishedAtUtc" IS NOT NULL FROM "IntegrationOutbox" WHERE "Id"=%s',(sales['api']['eventoId'],)),30,'replay published');self.assertEqual(before,l.snapshot())
            for item in joins:self.assertEqual(1,l.scalar('SELECT count(*) FROM "NotificacionesVenta" WHERE "EventId"=%s',(item['eventId'],)))
            parsed=[]
            for file in receipt['files']:
                p=Path(file['path']);self.assertEqual(file['sha256'],hashlib.sha256(p.read_bytes()).hexdigest())
                if file['extension']=='pdf':
                    text=subprocess.check_output(['pdftotext','-layout',str(p),'-']).decode();self.assertTrue(text.strip());numeric=text.replace(',','');self.assertIn(str(file['expected'])+'.00',numeric)
                    if file['kind']=='ventas':
                        for sale in joins:self.assertIn(sale['facturaId'],text)
                    private_write(p.with_suffix('.parsed.txt'),text);parsed.append({'path':str(p),'expected':file['expected'],'textVerified':True})
                else:
                    ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
                    with zipfile.ZipFile(p) as z:
                        shared=[]
                        if 'xl/sharedStrings.xml' in z.namelist():shared=[''.join(x.itertext()) for x in ET.fromstring(z.read('xl/sharedStrings.xml'))]
                        rows=[]
                        for row in ET.fromstring(z.read('xl/worksheets/sheet1.xml')).findall('.//m:sheetData/m:row',ns):
                            cells=[]
                            for cell in row.findall('m:c',ns):
                                value=cell.find('m:v',ns);v=value.text if value is not None else ''.join(cell.find('m:is',ns).itertext()) if cell.find('m:is',ns) is not None else ''
                                cells.append(shared[int(v)] if cell.get('t')=='s' else v)
                            rows.append(cells)
                    if file['kind']=='ventas':
                        for sale in joins:
                            matching=[r for r in rows if sale['facturaId'] in r];self.assertEqual(1,len(matching));self.assertTrue(any(v in (str(sale['total']),str(sale['total'])+'.0',str(sale['total'])+'.00') for v in matching[0]))
                    else:self.assertTrue(any(str(file['expected']) in r or str(file['expected'])+'.00' in r for r in rows))
                    private_write(p.with_suffix('.parsed.json'),json.dumps(rows,indent=2));parsed.append({'path':str(p),'rowsVerified':True})
            l.record('full_ui_api_sql_rabbit_reports_replay_passed',joins=joins,parsedDownloads=parsed,receiptFiles=[str(p) for p in l.out.glob('journey-*/receipt.json')])
        finally:l.close()

if __name__=='__main__':unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
