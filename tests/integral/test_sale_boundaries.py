"""Real HTTP/API process, complete rollback, idempotency and boundary partitions."""
import base64,concurrent.futures,datetime,hashlib,hmac,json,socket,sys,threading,time,unittest,uuid
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from lab import Lab,wait,http,private_write

class SaleBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.lab=Lab().start();cls.lab.masters();cls.lab.control('stop','relay','consumer')
    @classmethod
    def tearDownClass(cls):cls.lab.close()
    def request(self,**extra):
        l=self.lab;return dict(clienteId=l.client['id'],lineas=[{'productoId':l.product['id'],'cantidad':1}],**extra)
    def post(self,body,key=None,user='admin'):
        return self.lab.api('POST','/api/ventas',body,user=user,headers={'Idempotency-Key':key or uuid.uuid4().hex})
    def unchanged(self,before):self.assertEqual(before,self.lab.snapshot(integration=True))
    def test_01_http_auth_roles_expired_jwt_and_key_boundaries(self):
        l=self.lab;before=l.snapshot(integration=True)
        self.assertEqual(401,self.post(self.request(),user=None)[0]);self.assertEqual(403,self.post(self.request(),user='ejecutor')[0])
        encode=lambda x:base64.urlsafe_b64encode(json.dumps(x,separators=(',',':')).encode()).rstrip(b'=')
        jwt=json.loads((l.root/'private/api.json').read_text())['Jwt'];head=encode({'alg':'HS256','typ':'JWT'});payload=encode({'sub':str(uuid.uuid4()),'iss':jwt['Issuer'],'aud':jwt['Audience'],'exp':int(time.time())-600});raw=head+b'.'+payload
        expired=(raw+b'.'+base64.urlsafe_b64encode(hmac.new(jwt['SigningKey'].encode(),raw,hashlib.sha256).digest()).rstrip(b'=')).decode()
        self.assertEqual(401,http(l.c['api_port'],'POST','/api/ventas',self.request(),expired,{'Idempotency-Key':'expired'})[0])
        for key in ('', 'k'*129,'bad space','not/ascii','\u00e9'):
            with self.subTest(key_partition='empty' if not key else str(len(key))+':'+('unicode' if not key.isascii() else 'ascii')):
                if not key.isascii():
                    # Header field byte is latin1, deliberately outside the ASCII contract.
                    result=self.post(self.request(),key=key)
                else:result=l.api('POST','/api/ventas',self.request(),headers={'Idempotency-Key':key})
                self.assertEqual(400,result[0]);self.assertNotIn(l.c['secrets']['seed'].encode(),result[1])
        self.unchanged(before)
        for key in ('k','K'*128):
            sale,reply=l.sale(key=key,request=self.request());again=self.post(self.request(),key);self.assertEqual(reply,(again[0],again[1],again[2].get('Location')))
        for user in ('supervisor','vendedor'):
            self.assertEqual(201,self.post(self.request(),user=user)[0])
        self.assertEqual(403,l.api('GET','/api/users',user='vendedor')[0]);self.assertEqual(403,l.api('POST','/api/facturas-venta/borradores',{},user='supervisor')[0])
        l.record('auth_roles_key_boundaries_completed')
    def test_02_normalized_replay_actor_payload_concurrency_exact_wire_reply(self):
        l=self.lab;key=uuid.uuid4().hex;request=self.request();l.auth('admin');l.auth('supervisor')
        start=threading.Barrier(2)
        def run(body):start.wait();return self.post(body,key)
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            a=pool.submit(run,request);b=pool.submit(run,request);ra,rb=a.result(),b.result()
        self.assertEqual((201,ra[1],ra[2].get('Location')),(rb[0],rb[1],rb[2].get('Location')))
        before=l.snapshot(integration=True)
        normalized={'lineas':[{'cantidad':1.000000,'descuentoPorcentaje':0,'productoId':l.product['id']}],'clienteFacturarAId':l.client['id'],'clienteId':l.client['id'],'descripcion':'  '}
        rn=self.post(normalized,key);self.assertEqual((ra[0],ra[1],ra[2].get('Location')),(rn[0],rn[1],rn[2].get('Location')))
        self.assertEqual(409,self.post({**request,'lineas':[{'productoId':l.product['id'],'cantidad':2}]},key)[0]);self.unchanged(before)
        other=self.post(request,key,user='supervisor');self.assertEqual(201,other[0]);self.assertNotEqual(json.loads(ra[1])['ventaId'],json.loads(other[1])['ventaId'])
        self.assertEqual(2,l.scalar('SELECT count(*) FROM "VentaIdempotency" WHERE "Key"=%s',(key,)))
        l.record('concurrent_scope_replay_completed',event=json.loads(ra[1])['eventoId'])
    def test_03_validation_partitions_and_full_rollback_no_number_or_idempotency(self):
        l=self.lab
        partitions=[('zero_lines',{**self.request(),'lineas':[]}),('1001_lines',{**self.request(),'lineas':[{'productoId':l.product['id'],'cantidad':1}]*1001}),('missing_client',{**self.request(),'clienteId':str(uuid.uuid4())}),('malformed_guid',{**self.request(),'clienteId':'bad'}),('negative_quantity',{**self.request(),'lineas':[{'productoId':l.product['id'],'cantidad':-1}]}),('quantity_7_decimals',{**self.request(),'lineas':[{'productoId':l.product['id'],'cantidad':.0000001}]}),('discount_below',{**self.request(),'lineas':[{'productoId':l.product['id'],'cantidad':1,'descuentoPorcentaje':-.00001}]}),('discount_above',{**self.request(),'lineas':[{'productoId':l.product['id'],'cantidad':1,'descuentoPorcentaje':100.00001}]}),('discount_6_decimals',{**self.request(),'lineas':[{'productoId':l.product['id'],'cantidad':1,'descuentoPorcentaje':.000001}]}),('description_201',self.request(descripcion='x'*201)),('invalid_calendar',self.request(fechaRegistro='2026-02-30')),('date_time_not_date',self.request(fechaRegistro='2026-11-17T00:00:00Z')),('stock_insufficient',{**self.request(),'lineas':[{'productoId':l.product['id'],'cantidad':999999}]})]
        for name,request in partitions:
            with self.subTest(partition=name):
                before=l.snapshot(integration=True);status,body,_=self.post(request)
                self.assertIn(status,(400,404));self.assertNotIn(b'Password=',body);self.unchanged(before)
        before=l.snapshot(integration=True);large=json.dumps(self.request(descripcion='x'*1048576));self.assertEqual(413,self.post(large)[0]);self.unchanged(before)
        l.record('validation_and_rollback_partitions_completed',partitions=[x[0] for x in partitions]+['over_1MiB'])
    def test_04_outbox_refusal_rolls_back_every_business_row_and_retry_key(self):
        l=self.lab;name='lab_'+uuid.uuid4().hex[:12];key=uuid.uuid4().hex;before=l.snapshot(integration=True)
        l.sql(f'''CREATE FUNCTION {name}() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'private synthetic failure'; END $$; CREATE TRIGGER {name} BEFORE INSERT ON "IntegrationOutbox" FOR EACH ROW EXECUTE FUNCTION {name}();''')
        try:
            status,body,_=self.post(self.request(),key);self.assertIn(status,(400,500));self.assertNotIn(b'private synthetic failure',body);self.unchanged(before)
        finally:l.sql(f'DROP TRIGGER {name} ON "IntegrationOutbox"; DROP FUNCTION {name}();')
        sale,reply=l.sale(key=key,request=self.request());self.assertEqual(1,l.scalar('SELECT count(*) FROM "VentaIdempotency" WHERE "Key"=%s',(key,)));l.record('outbox_refusal_complete_rollback_passed',sale=sale)
    def test_05_api_sigkill_before_commit_rolls_back_then_same_key_succeeds(self):
        l=self.lab;key=uuid.uuid4().hex;before=l.snapshot(integration=True)
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            with l.barrier('IntegrationOutbox','INSERT',str(uuid.uuid4()),condition='true') as blocked:
                request=pool.submit(self.post,self.request(),key);wait(blocked,30,'API before atomic commit');self.unchanged(before);l.kill('api');blocked.abort()
            try:request.result(timeout=10)
            except (ConnectionError,OSError,Exception) as e:l.record('api_request_disconnected',exception=type(e).__name__)
        self.unchanged(before);l.restart_same('api');sale,_=l.sale(key=key,request=self.request());self.assertEqual(1,l.scalar('SELECT count(*) FROM "VentaIdempotency" WHERE "Key"=%s',(key,)));l.record('api_precommit_crash_retry_passed',sale=sale)
    def test_06_api_sigkill_after_commit_lost_response_exact_wire_replay(self):
        l=self.lab;ready=threading.Event();drop=threading.Event();observed={};key=uuid.uuid4().hex
        class LostResponse(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_POST(self):
                body=self.rfile.read(int(self.headers['Content-Length']));status,data,headers=http(l.c['api_port'],'POST',self.path,body,self.headers['Authorization'][7:],{'Idempotency-Key':key})
                observed.update(status=status,body=data,location=headers.get('Location'));ready.set();drop.wait(20)
                self.connection.shutdown(socket.SHUT_RDWR);self.connection.close()
        server=ThreadingHTTPServer(('127.0.0.1',0),LostResponse);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with concurrent.futures.ThreadPoolExecutor(1) as pool:
                request=pool.submit(http,server.server_port,'POST','/api/ventas',self.request(),l.auth(),{'Idempotency-Key':key})
                self.assertTrue(ready.wait(20));self.assertEqual(201,observed['status']);before=l.snapshot(integration=True)
                self.assertEqual(1,l.scalar('SELECT count(*) FROM "VentaIdempotency" WHERE "Key"=%s',(key,)));l.kill('api');drop.set()
                with self.assertRaises(Exception):request.result(timeout=10)
            l.restart_same('api');status,body,headers=self.post(self.request(),key);self.assertEqual((201,observed['body'],observed['location']),(status,body,headers.get('Location')));self.unchanged(before);l.record('api_lost_response_process_restart_exact_replay_passed',event=json.loads(body)['eventoId'])
        finally:drop.set();server.shutdown();server.server_close()
    def test_07_zero_and_distinct_payer_final_event_effect_and_books(self):
        l=self.lab;payer=l.json('POST','/api/socios-negocio',{'nombreComercial':'Payer '+uuid.uuid4().hex[:8]})
        request=self.request(clienteFacturarAId=payer['id']);sale,_=l.sale(request=request)
        self.assertEqual(payer['id'],sale['clienteFacturarAId']);self.assertNotEqual(sale['clienteId'],sale['clienteFacturarAId'])
        rows=l.sql('SELECT "SocioNegocioId","ImporteOriginal" FROM "MovimientosCliente" WHERE "NumeroDocumento"=%s',(sale['facturaId'],))
        self.assertEqual([(uuid.UUID(payer['id']),118)],rows)
        before=l.snapshot();zeroRequest={**self.request(),'lineas':[{'productoId':l.product['id'],'cantidad':1,'descuentoPorcentaje':100}]};zero,reply=l.sale(request=zeroRequest)
        self.assertEqual(0,zero['total']);self.assertIsNone(zero['registroContable']);after=l.snapshot()
        for table in ('MovimientosCliente','MovimientosContables','RegistrosContables'):self.assertEqual(before[table],after[table])
        l.restart_same('relay');l.restart_same('consumer');l.wait_effect(sale['eventoId']);l.wait_effect(zero['eventoId'])
        for value in (sale,zero):
            row=l.sql('SELECT "Payload" FROM "IntegrationOutbox" WHERE "Id"=%s',(value['eventoId'],))[0][0]
            self.assertEqual(value['clienteId'],row['clienteId']);self.assertEqual(value['clienteFacturarAId'],row['clienteFacturarAId']);self.assertEqual(value['total'],row['total']);self.assertEqual(1,l.scalar('SELECT count(*) FROM "IntegrationInbox" WHERE "EventId"=%s',(value['eventoId'],)))
        l.control('stop','relay','consumer');l.record('zero_distinct_payer_completed',sale=sale,zero=zero)

    def test_08_line_description_quantity_discount_valid_boundaries(self):
        l=self.lab;code='DC'+uuid.uuid4().hex[:8].upper()
        unit=l.json('POST','/api/unidades-medida',{'codigo':code,'nombre':'Six decimal boundary','decimales':6})
        product=l.json('POST','/api/productos',{'codigo':code,'nombre':'Decimal boundary','precioVenta':100,'unidadMedidaBaseId':unit['id']})
        # Existing stock rules require exact quantities in the product base unit;
        # the default UND correctly rejects fractions, so use an actual 6-place unit.
        today=str(datetime.datetime.now(datetime.timezone.utc).date());warehouse=l.json('GET','/api/almacenes')['items'][0]
        template=next(x for x in l.json('GET','/api/diarios-inventario/plantillas') if x['codigo']=='ARTICULO')
        batch=l.json('POST','/api/diarios-inventario/lotes',{'plantillaDiarioId':template['id'],'codigo':code,'nombre':'Decimal opening','bloqueado':False})
        l.json('POST',f"/api/diarios-inventario/lotes/{batch['id']}/lineas",{'fechaRegistro':today,'fechaDocumento':today,'tipoMovimiento':3,'productoId':product['id'],'almacenId':warehouse['id'],'unidadMedidaId':unit['id'],'cantidad':1,'costoUnitario':50});l.json('POST',f"/api/diarios-inventario/lotes/{batch['id']}/registrar",{})
        body={**self.request(descripcion='d'*200),'lineas':[{'productoId':product['id'],'cantidad':.000001,'descuentoPorcentaje':100}]*1000}
        sale,reply=l.sale(request=body);self.assertEqual(0,sale['total']);self.assertEqual(1000,l.scalar('SELECT count(*) FROM "LineasFacturaVenta" WHERE "FacturaVentaNumero"=%s',(sale['facturaId'],)))
        l.record('1000_lines_200_description_6_quantity_decimals_100_discount_passed',sale=sale)
    def test_09_actual_date_range_inclusive_edges_and_adjacent_refusals(self):
        l=self.lab;url='/api/configuracion/fechas-registro';old=l.json('GET',url);today=datetime.datetime.now(datetime.timezone.utc).date()
        try:
            l.json('PUT',url,{'permitirRegistroDesde':str(today),'permitirRegistroHasta':str(today)})
            for day in (today-datetime.timedelta(days=1),today+datetime.timedelta(days=1)):
                before=l.snapshot(integration=True);status,_,_=self.post(self.request(fechaRegistro=str(day)));self.assertEqual(400,status);self.unchanged(before)
            self.assertEqual(201,self.post(self.request(fechaRegistro=str(today)))[0])
        finally:l.json('PUT',url,{'permitirRegistroDesde':old['permitirRegistroDesde'],'permitirRegistroHasta':old['permitirRegistroHasta']})
        l.record('inclusive_date_and_adjacent_boundaries_passed',date=str(today))
    def test_10_last_stock_two_network_clients_exactly_one_business_effect(self):
        l=self.lab;code='LS'+uuid.uuid4().hex[:10].upper();p=l.json('POST','/api/productos',{'codigo':code,'nombre':'Last unit '+code,'precioVenta':100});today=str(datetime.datetime.now(datetime.timezone.utc).date())
        warehouses=l.json('GET','/api/almacenes');warehouse=(warehouses.get('items') if isinstance(warehouses,dict) else warehouses)[0]
        templates=l.json('GET','/api/diarios-inventario/plantillas');templates=templates.get('items') if isinstance(templates,dict) else templates;template=next(x for x in templates if x['codigo']=='ARTICULO')
        batch=l.json('POST','/api/diarios-inventario/lotes',{'plantillaDiarioId':template['id'],'codigo':code,'nombre':'Last unit opening','bloqueado':False})
        l.json('POST',f"/api/diarios-inventario/lotes/{batch['id']}/lineas",{'fechaRegistro':today,'fechaDocumento':today,'tipoMovimiento':3,'productoId':p['id'],'almacenId':warehouse['id'],'unidadMedidaId':p['unidadMedidaBaseId'],'cantidad':1,'costoUnitario':50});l.json('POST',f"/api/diarios-inventario/lotes/{batch['id']}/registrar",{})
        before=l.snapshot(integration=True);sync=threading.Barrier(2);body={**self.request(),'lineas':[{'productoId':p['id'],'cantidad':1}]}
        def run():sync.wait();return self.post(body)
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            a,b=pool.submit(run),pool.submit(run);results=[a.result(),b.result()]
        self.assertEqual([201,400],sorted(x[0] for x in results));after=l.snapshot(integration=True)
        for table in ('FacturasVenta','FacturasVentaBorrador','IntegrationOutbox','VentaIdempotency','MovimientosProducto','MovimientosCliente','RegistrosContables'):
            self.assertEqual(before[table]['count']+1,after[table]['count'],table)
        self.assertEqual(0,l.scalar('SELECT sum("Cantidad") FROM "MovimientosProducto" WHERE "ProductoId"=%s',(p['id'],)))
        l.record('last_stock_two_real_http_clients_passed',product=p['id'],statuses=[x[0] for x in results],sale=json.loads(next(x[1] for x in results if x[0]==201)))

if __name__=='__main__':unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
