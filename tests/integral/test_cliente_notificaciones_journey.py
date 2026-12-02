"""Deployed owned TLS/API/SQL/Rabbit proof. Admission/lifecycle belongs to the T6 campaign."""
import json,time,unittest,uuid
from pathlib import Path

class ClienteNotificacionesJourneyTests(unittest.TestCase):
    fixture=None
    def _assert_checkpoint(self,name):
        import inspect
        self.fixture.checkpoint('before-native-assertion',assertion=name,sourceLine=inspect.currentframe().f_back.f_back.f_lineno)
    def assertEqual(self,first,second,msg=None):
        self._assert_checkpoint('assertEqual');return super().assertEqual(first,second,msg)
    def assertTrue(self,expr,msg=None):
        self._assert_checkpoint('assertTrue');return super().assertTrue(expr,msg)
    def assertFalse(self,expr,msg=None):
        self._assert_checkpoint('assertFalse');return super().assertFalse(expr,msg)
    def assertIsNotNone(self,obj,msg=None):
        self._assert_checkpoint('assertIsNotNone');return super().assertIsNotNone(obj,msg)
    def test_SaleToReadAndReplayKeepsFirstRead(self):
        l=self.fixture
        if l is None:raise RuntimeError('Admitted live campaign required; no default runtime')
        cases=json.loads((l.out/'browser-lab.json').read_text())['cases']
        p=l.api('/api/productos/'+cases['productoId'])
        customer=l.api('/api/socios-negocio?tamanoPagina=100')['items'][0]
        def snapshot():
            return {t:l.sql('SELECT count(*) FROM "'+t+'";') for t in ['FacturasVenta','MovimientosCliente','MovimientosProducto','IntegrationOutbox','IntegrationInbox','NotificacionesVenta','NotificacionesVentaLecturas']}
        before=snapshot();stock=l.api('/api/productos/'+p['id'])['existencia']
        l.checkpoint('JOURNEY_BEFORE_ANY_SALE_OR_BROKER_EFFECT',sqlCounts=before,stockInvariant=str(stock),productoId=p['id'],readerPseudonyms=['A','B'])
        from parte3 import runtime
        broker=l.resources['rabbitmq'];info=json.loads(runtime.docker(['inspect',broker]).stdout)[0]
        self.assertTrue(runtime.owned_container(info,l.c['instance']));self.assertTrue(info['State']['Running'])
        body={'clienteId':customer['id'],'lineas':[{'productoId':p['id'],'cantidad':1}]};key='T6-rest-'+uuid.uuid4().hex
        try:
            l.checkpoint('before-owned-broker-stop',id=broker)
            runtime.docker(['stop','--time','10',broker])
            l.checkpoint('before-broker-down-rest-sale',brokerId=broker)
            sale=l.api('/api/ventas',body,expected=201,headers={'Idempotency-Key':key})
            l.checkpoint('rest-sale-confirmed',ventaId=sale['ventaId'],facturaIdLegal=sale['facturaId'],EventId=sale['eventoId'])
            again=l.api('/api/ventas',body,expected=201,headers={'Idempotency-Key':key});self.assertEqual(sale,again)
            event=sale['eventoId'];self.assertEqual('1',l.sql('SELECT count(*) FROM "IntegrationOutbox" WHERE "Id"=\''+event+'\' AND "PublishedAtUtc" IS NULL;'))
            self.assertEqual('0',l.sql('SELECT count(*) FROM "NotificacionesVenta" WHERE "EventId"=\''+event+'\';'))
            pending=snapshot();l.checkpoint('broker-down-outbox-pending-assertions-passed',sqlCounts=pending,EventId=event)
            self.assertEqual(stock-1,l.api('/api/productos/'+p['id'])['existencia'])
        finally:
            l.checkpoint('before-owned-broker-recovery',id=broker);runtime.docker(['start',broker])
        def until(fn,seconds=120):
            end=time.monotonic()+seconds
            while not fn():
                if time.monotonic()>end:self.fail('Real owned delivery/replay deadline')
                time.sleep(.3)
        until(lambda:l.sql('SELECT count(*) FROM "NotificacionesVenta" WHERE "EventId"=\''+event+'\';')=='1')
        def notice(user):return next(x for x in l.api('/api/notificaciones?tamanoPagina=100',user=user)['items'] if x['eventId']==event)
        l.checkpoint('before-authorized-feed-and-read-assertions',EventId=event,sqlCounts=snapshot())
        a=notice('admin');b=notice('supervisor');self.assertFalse(a['leida']);self.assertFalse(b['leida']);self.assertEqual(a['facturaId'],b['facturaId'])
        l.api('/api/notificaciones/'+event+'/leida',{},expected=400) # request bodies are forbidden, even an empty JSON object
        from parte3.runtime_v2 import request
        def empty_post(path,user):
            l.api('/api/notificaciones/resumen',user=user)
            # Explicit zero-byte POST; helper infers POST from non-None data.
            code,_,_=request(l.c,path,api=True,data=b'',token=l.tokens[user]);self.assertEqual(204,code)
        l.checkpoint('before-individual-read',EventId=event,readerPseudonym='A')
        empty_post('/api/notificaciones/'+event+'/leida','admin');first=notice('admin')['leidaAtUtc'];self.assertIsNotNone(first);self.assertFalse(notice('supervisor')['leida'])
        l.checkpoint('first-read-persisted-before-bulk',EventId=event,readerPseudonym='A',firstRead=first)
        empty_post('/api/notificaciones/leidas','admin');self.assertEqual(first,notice('admin')['leidaAtUtc']);self.assertFalse(notice('supervisor')['leida'])
        l.checkpoint('bulk-keeps-first-read-and-reader-B',EventId=event,firstRead=first,readerBUnread=True)
        stable={t:l.sql('SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY to_jsonb(x)::text),\'[]\'::jsonb)::text FROM "'+t+'" x;') for t in ['FacturasVenta','MovimientosCliente','MovimientosProducto','NotificacionesVentaLecturas']}
        l.api('/api/integracion/eventos/'+event+'/reintentar',{'confirmar':False},expected=400)
        l.api('/api/integracion/eventos/'+event+'/reintentar',{'confirmar':True},expected=403,user='supervisor')
        from parte3.cliente_replay_observer import completion
        from parte3.config import private_write
        found=[]
        def observe(boundary):
            state=l.replay_snapshot(); match=completion(state,event,boundary)
            if match is not None:found.append((state,match))
            return match is not None
        until(lambda:observe(0))
        first_state,first_delivery=found.pop()
        l.journey_container('consumer','stop')
        until(lambda:not l.replay_snapshot()['active'],15)
        queue_before=l.replay_queue()
        self.assertEqual((0,0,0),tuple(queue_before[k] for k in ('messages_ready','messages_unacknowledged','consumers')))
        published_query='SELECT coalesce("PublishedAtUtc"::text,\'\') FROM "IntegrationOutbox" WHERE "Id"=\''+event+'\';'
        original_publish=l.sql(published_query);self.assertTrue(original_publish)
        boundary=time.monotonic_ns()
        l.checkpoint('before-admin-confirmed-replay',EventId=event,firstRead=first,sqlCounts=snapshot(),replayBoundary=boundary)
        l.api('/api/integracion/eventos/'+event+'/reintentar',{'confirmar':True},expected=202)
        republished=[]
        def relay_advanced():
            stamp=l.sql(published_query)
            if stamp and stamp!=original_publish:republished.append(stamp);return True
            return False
        until(relay_advanced)
        l.checkpoint('owned-relay-republished-while-consumer-stopped',EventId=event,publishedBefore=original_publish,publishedAfter=republished[0])
        def queue_state(ready,consumers):
            observed=[]
            def read():
                row=l.replay_queue()
                if (row['messages_ready'],row['messages_unacknowledged'],row['consumers'])!=(ready,0,consumers):return False
                observed.append(row);return True
            until(read,20)
            return observed[0]
        queued=queue_state(1,0); negative=l.replay_snapshot(); consumer=l.journey_container('consumer')
        self.assertEqual((1,0,0),tuple(queued[k] for k in ('messages_ready','messages_unacknowledged','consumers')))
        self.assertEqual(('exited',0),(consumer['status'],consumer['pid']))
        self.assertFalse(negative['active']);self.assertTrue(negative['at']>boundary)
        self.assertEqual(first_delivery,completion(negative,event,0))
        self.assertIsNone(completion(negative,event,boundary))
        private_write(l.out/'replay-negative.json',json.dumps({'EventId':event,'boundary':boundary,'http202':True,'publishedBefore':original_publish,'publishedAfter':republished[0],'queueBefore':queue_before,'queued':queued,'consumer':consumer,'observer':negative,'postReplayCompletion':None},indent=2))
        l.journey_container('consumer','start')
        until(lambda:observe(boundary))
        _,second=found.pop()
        settled=queue_state(0,1);positive=l.replay_snapshot()
        self.assertEqual(second,completion(positive,event,boundary))
        self.assertTrue(negative['at']<second['deliverAt']);self.assertTrue(first_delivery['connection']<second['connection'])
        self.assertEqual([first_delivery,second],[row for row in positive['acks'] if row['eventId']==event])
        self.assertEqual([],positive['publishes'])
        self.assertEqual((0,0,1),tuple(settled[k] for k in ('messages_ready','messages_unacknowledged','consumers')))
        private_write(l.out/'replay-positive.json',json.dumps({'EventId':event,'boundary':boundary,'firstObserver':first_state,'observer':positive,'first':first_delivery,'second':second,'queueAfter':settled},indent=2))
        l.checkpoint('correlated-post-replay-completion-before-invariants',EventId=event,completion=second)
        self.assertEqual(first,notice('admin')['leidaAtUtc']);self.assertFalse(notice('supervisor')['leida'])
        for table,value in stable.items():self.assertEqual(value,l.sql('SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY to_jsonb(x)::text),\'[]\'::jsonb)::text FROM "'+table+'" x;'))
        for table in ['IntegrationInbox','NotificacionesVenta']:self.assertEqual('1',l.sql('SELECT count(*) FROM "'+table+'" WHERE "EventId"=\''+event+'\';'))
        for user in ['ejecutor','vendedor']:
            l.api('/api/auth/me',user=user);l.api('/api/notificaciones',user=user,expected=403)
        invoice=l.api('/api/facturas-venta/'+sale['facturaId']);self.assertEqual(sale['facturaId'],notice('admin')['facturaId'])
        self.assertEqual('1',l.sql('SELECT count(*) FROM "MovimientosCliente" WHERE "NumeroDocumento"=\''+sale['facturaId']+'\';'))
        self.assertEqual(stock-1,l.api('/api/productos/'+p['id'])['existencia'])
        private_write(l.out/'journey-correlation.json',json.dumps({'nativeId':self.id(),'ventaId':sale['ventaId'],'facturaIdLegal':sale['facturaId'],'EventId':event,'readerPseudonyms':['A','B'],'firstRead':first,'BStillUnread':True,'before':before,'brokerPending':pending,'after':snapshot(),'stockBefore':str(stock),'stockAfter':str(l.api('/api/productos/'+p['id'])['existencia']),'oneInboxAndNotice':True,'transportExactlyOnceClaimed':False},indent=2))
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
