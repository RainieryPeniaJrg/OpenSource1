"""Final worker/broker composition, restricted identities and confirmed transfers."""
import json,sys,time,unittest,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from lab import Lab,DockerBarrier,wait,QUEUE,EXCHANGE,KEY,runtime,private_write,pika

class TransportCompositionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.lab=Lab().start();cls.lab.masters()
    @classmethod
    def tearDownClass(cls):cls.lab.close()
    def test_01_runtime_identity_denies_unapproved_queue_other_vhost_and_management(self):
        l=self.lab
        for user in ('relay','consumer'):
            with self.subTest(user=user):
                with l.amqp(user) as ch:
                    with self.assertRaises(pika.exceptions.ChannelClosedByBroker) as error:ch.queue_declare('axion.ventas.notificaciones.unapproved',durable=True)
                    self.assertEqual(403,error.exception.reply_code)
                with self.assertRaises(pika.exceptions.ProbableAccessDeniedError):
                    with l.amqp(user,'/'):pass
                tags=runtime.docker(['exec',l.info('rabbitmq')['Id'],'rabbitmqctl','-q','--formatter','json','list_users']).stdout
                row=next(x for x in json.loads(tags) if x['user']==user);self.assertFalse(row['tags'])
        # Database privileges checked with the actual runtime role, not a privileged processor fixture.
        with l.connect('consumer') as c:
            for table in ('Productos','MovimientosProducto','MovimientosCliente','MovimientosContables','FacturasVenta','LineasSerie'):
                for privilege in ('INSERT','UPDATE','DELETE','TRUNCATE'):
                    self.assertFalse(c.execute('SELECT has_table_privilege(current_user,%s,%s)',('"'+table+'"',privilege)).fetchone()[0])
                with self.assertRaises(Exception) as error:c.execute('EXPLAIN DELETE FROM "'+table+'" WHERE false')
                self.assertEqual('42501',error.exception.sqlstate)
            self.assertFalse(c.execute("SELECT has_database_privilege(current_user,'axion_identity','CONNECT')").fetchone()[0])
        l.record('minimum_runtime_roles_passed')
    def test_02_relay_mandatory_return_never_marks_then_recovers_same_event(self):
        l=self.lab;l.control('stop','consumer')
        with l.amqp() as ch:ch.queue_unbind(QUEUE,EXCHANGE,KEY)
        try:
            sale,_=l.sale();event=sale['eventoId'];before=l.snapshot()
            wait(lambda:l.scalar('SELECT "LastError" FROM "IntegrationOutbox" WHERE "Id"=%s',(event,)),20,'return rescheduled')
            self.assertIsNone(l.scalar('SELECT "PublishedAtUtc" FROM "IntegrationOutbox" WHERE "Id"=%s',(event,)))
            self.assertEqual(0,l.depth());self.assertEqual(before,l.snapshot())
        finally:
            with l.amqp() as ch:ch.queue_bind(QUEUE,EXCHANGE,KEY)
        wait(lambda:l.scalar('SELECT "PublishedAtUtc" IS NOT NULL FROM "IntegrationOutbox" WHERE "Id"=%s',(event,)),25,'return recovery')
        l.restart_same('consumer');l.wait_effect(event);self.assertEqual(before,l.snapshot());l.record('return_relay_recovery_passed',event=event)
    def test_03_relay_confirm_timeout_after_durable_acceptance_never_marks(self):
        l=self.lab;l.control('stop','consumer','relay');sale,_=l.sale();event=sale['eventoId'];before=l.snapshot()
        path=l.root/'private/relay.json';original=path.read_text();settings=json.loads(original)
        try:
            with DockerBarrier(l,'hold_confirm') as proxy:
                settings['RabbitMq'].update(Host=proxy.host,Port=proxy.port);private_write(path,json.dumps(settings));l.restart_same('relay')
                wait(proxy.held,20,'actual broker confirm held');self.assertEqual(1,l.depth())
                wait(lambda:l.scalar('SELECT "LastError" FROM "IntegrationOutbox" WHERE "Id"=%s',(event,)),15,'publication deadline backoff')
                self.assertIsNone(l.scalar('SELECT "PublishedAtUtc" FROM "IntegrationOutbox" WHERE "Id"=%s',(event,)));self.assertEqual(before,l.snapshot())
                (proxy.folder/'release').touch();wait(lambda:l.scalar('SELECT "PublishedAtUtc" IS NOT NULL FROM "IntegrationOutbox" WHERE "Id"=%s',(event,)),30,'confirm restored')
                l.control('stop','relay');l.record('postacceptance_confirm_timeout_passed',event=event,frames=proxy.records)
        finally:private_write(path,original);l.restart_same('relay');l.restart_same('consumer')
        l.wait_effect(event);self.assertEqual(before,l.snapshot())
    def test_04_retry_transfer_confirm_held_original_unacked_crash_no_loss(self):
        l=self.lab;l.control('stop','consumer');sale,_=l.sale();event=sale['eventoId'];before=l.snapshot();name='lab_'+uuid.uuid4().hex[:12]
        l.sql(f'''CREATE FUNCTION {name}() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW."EventId"='{event}'::uuid THEN RAISE EXCEPTION 'synthetic private fault'; END IF; RETURN NEW; END $$; CREATE TRIGGER {name} BEFORE INSERT ON "NotificacionesVenta" FOR EACH ROW EXECUTE FUNCTION {name}();''')
        path=l.root/'private/consumer.json';original=path.read_text();settings=json.loads(original)
        try:
            with DockerBarrier(l,'hold_confirm') as proxy:
                settings['RabbitMq'].update(Host=proxy.host,Port=proxy.port);private_write(path,json.dumps(settings));l.restart_same('consumer');wait(proxy.held,30,'confirmed transfer barrier')
                self.assertFalse(l.effect(event));self.assertEqual(0,l.scalar('SELECT count(*) FROM "IntegrationInbox" WHERE "EventId"=%s',(event,)))
                wait(lambda:l.queues()[QUEUE]['messages_unacknowledged']>=1,15,'original unacked before transfer confirm effective')
                l.kill('consumer');l.record('retry_confirm_crash_original_retained',event=event,frames=proxy.records)
        finally:
            l.sql(f'DROP TRIGGER {name} ON "NotificacionesVenta"; DROP FUNCTION {name}();');private_write(path,original);l.restart_same('consumer')
        l.wait_effect(event);time.sleep(6);self.assertEqual(1,l.scalar('SELECT count(*) FROM "IntegrationInbox" WHERE "EventId"=%s',(event,)));self.assertEqual(before,l.snapshot())
    def test_05_malformed_future_version_conflicting_id_and_hash_real_dlq(self):
        l=self.lab;before=l.snapshot();event=str(uuid.uuid4());template={'eventId':event,'schemaVersion':1,'eventType':'VentaRealizada','ventaId':str(uuid.uuid4()),'facturaId':'LAB-POISON','clienteId':l.client['id'],'clienteFacturarAId':l.client['id'],'fecha':'2026-11-17T00:00:00+00:00','fechaRegistro':'2026-11-17','total':1,'moneda':'DOP','correlationId':'lab-poison'}
        poisons=[('malformed',b'{broken',str(uuid.uuid4()),None),('future',{**template,'schemaVersion':2},event,None),('oversize',b' '*65537,str(uuid.uuid4()),None),('message_id',template,str(uuid.uuid4()),None),('retry_header',template,event,{'x-axion-retry':99})]
        for name,body,mid,headers in poisons:
            with self.subTest(partition=name):
                l.publish(body,mid,headers);end=time.monotonic()+20;found=False
                while time.monotonic()<end and not found:
                    with l.amqp() as ch:
                        m,p,b=ch.basic_get(QUEUE+'.dlq',auto_ack=False)
                        if m:
                            if p.message_id==mid:found=True;ch.basic_ack(m.delivery_tag)
                            else:ch.basic_nack(m.delivery_tag,requeue=True)
                    if not found:time.sleep(.1)
                self.assertTrue(found,'poison not durably DLQed: '+name)
        self.assertEqual(before,l.snapshot());self.assertFalse(l.effect(event));l.record('poison_partitions_passed',partitions=[x[0] for x in poisons])

if __name__=='__main__':unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
