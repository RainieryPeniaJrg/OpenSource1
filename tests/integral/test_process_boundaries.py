"""Opt-in process acceptance. Run with the registered T16 orchestrator."""
import json,os,sys,time,unittest,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from lab import Lab,wait,QUEUE

class ProcessBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab=Lab().start();cls.lab.masters()
        (cls.lab.out/'test-plan.json').write_text(json.dumps({'scope':'real final image+DB+Rabbit process boundaries','tests':['kill_before_commit','kill_after_commit_before_effective_ack','relay_confirm_then_kill_before_mark']}))
    @classmethod
    def tearDownClass(cls):cls.lab.close()
    def test_01_consumer_sigkill_before_commit_redelivery_same_instance(self):
        l=self.lab;l.control('stop','consumer');sale,_=l.sale();event=sale['eventoId']
        wait(lambda:l.scalar('SELECT "PublishedAtUtc" IS NOT NULL FROM "IntegrationOutbox" WHERE "Id"=%s',(event,)),30,'published')
        before=l.snapshot()
        with l.barrier('NotificacionesVenta','INSERT',event) as blocked:
            l.restart_same('consumer');wait(blocked,30,'consumer held before effect commit')
            self.assertEqual(0,l.scalar('SELECT count(*) FROM "IntegrationInbox" WHERE "EventId"=%s',(event,)))
            self.assertFalse(l.effect(event));self.assertGreaterEqual(l.queues()[QUEUE]['messages_unacknowledged'],1)
            l.kill('consumer')
        self.assertEqual(before,l.snapshot());l.restart_same('consumer');l.wait_effect(event)
        self.assertEqual(1,l.scalar('SELECT count(*) FROM "IntegrationInbox" WHERE "EventId"=%s',(event,)))
        self.assertEqual(before,l.snapshot());l.record('consumer_precommit_kill_passed',event=event,sale=sale)
    def test_02_relay_sigkill_confirmed_before_mark_repeats_same_event(self):
        l=self.lab;l.control('stop','relay','consumer');sale,_=l.sale();event=sale['eventoId'];before=l.snapshot()
        with l.barrier('IntegrationOutbox','UPDATE',event,condition=f'NEW."Id"=\'{event}\'::uuid AND NEW."PublishedAtUtc" IS NOT NULL') as blocked:
            l.restart_same('relay');wait(blocked,30,'relay update after real confirm')
            self.assertIsNone(l.scalar('SELECT "PublishedAtUtc" FROM "IntegrationOutbox" WHERE "Id"=%s',(event,)))
            with l.amqp() as ch:
                depth=ch.queue_declare(QUEUE,passive=True).method.message_count
                l.record('confirmed_queue_observation',passive_depth=depth,stats=l.queues(),consumer_running=l.info('consumer')['State']['Running'])
                self.assertEqual(1,depth)
            l.kill('relay');blocked.abort()
        lease=l.scalar('SELECT extract(epoch from greatest("LeaseUntilUtc"-now(),interval \'0\')) FROM "IntegrationOutbox" WHERE "Id"=%s',(event,))
        self.assertGreater(lease,0);l.record('real_lease_wait',seconds=float(lease),event=event);time.sleep(float(lease)+.3)
        l.restart_same('relay');wait(lambda:l.scalar('SELECT "PublishedAtUtc" IS NOT NULL FROM "IntegrationOutbox" WHERE "Id"=%s',(event,)),30,'republish mark')
        with l.amqp() as ch:
            deliveries=[];tags=[]
            for _ in range(2):
                method,properties,body=ch.basic_get(QUEUE,auto_ack=False);self.assertIsNotNone(method);deliveries.append((properties.message_id,body));tags.append(method.delivery_tag)
            self.assertEqual(deliveries[0],deliveries[1]);self.assertEqual(event,deliveries[0][0])
            for tag in tags:ch.basic_nack(tag,requeue=True)
        wait(lambda:l.depth()==2,10,'two durable copies');l.restart_same('consumer');l.wait_effect(event)
        wait(lambda:l.queues()[QUEUE]['messages_ready']==0,30,'queue drained')
        self.assertEqual(before,l.snapshot());self.assertEqual(1,l.scalar('SELECT count(*) FROM "IntegrationInbox" WHERE "EventId"=%s',(event,)))
        l.record('relay_confirm_kill_republished_same_event_passed',event=event,attempts=l.scalar('SELECT "Attempts" FROM "IntegrationOutbox" WHERE "Id"=%s',(event,)))

    def test_03_consumer_sigkill_after_commit_before_effective_ack(self):
        from lab import DockerBarrier,private_write
        l=self.lab;l.control('stop','consumer');sale,_=l.sale();event=sale['eventoId'];before=l.snapshot()
        wait(lambda:l.scalar('SELECT "PublishedAtUtc" IS NOT NULL FROM "IntegrationOutbox" WHERE "Id"=%s',(event,)),30,'published')
        path=l.root/'private/consumer.json';original=path.read_text();settings=json.loads(original)
        try:
            with DockerBarrier(l,'hold_ack') as proxy:
                settings['RabbitMq'].update(Host=proxy.host,Port=proxy.port);private_write(path,json.dumps(settings))
                l.restart_same('consumer');wait(proxy.held,30,'real Basic.Ack at barrier')
                self.assertTrue(l.effect(event));self.assertEqual(1,l.scalar('SELECT count(*) FROM "IntegrationInbox" WHERE "EventId"=%s',(event,)))
                self.assertEqual(before,l.snapshot());wait(lambda:l.queues()[QUEUE]['messages_unacknowledged']==1,15,'original unacked')
                l.kill('consumer');l.record('held_ack_discarded_after_commit',event=event,frames=proxy.records)
            with DockerBarrier(l,'pass') as proxy:
                settings['RabbitMq'].update(Host=proxy.host,Port=proxy.port);private_write(path,json.dumps(settings));l.restart_same('consumer')
                wait(lambda:any(r.get('redelivered') for r in proxy.records),30,'Rabbit real redelivery')
                wait(lambda:any(r['direction']=='client' and r['method']==[60,80] for r in proxy.records),30,'duplicate ACK')
                self.assertTrue(l.effect(event));self.assertEqual(before,l.snapshot());l.control('stop','consumer')
                l.record('postcommit_redelivery_unique_effect_passed',event=event,frames=proxy.records)
        finally:
            private_write(path,original);l.restart_same('consumer')
    def test_04_final_worker_real_retry_5_30_120_four_attempts_then_dlq(self):
        from lab import runtime
        l=self.lab;l.control('stop','consumer');sale,_=l.sale();event=sale['eventoId'];before=l.snapshot()
        name='lab_'+uuid.uuid4().hex[:12]
        l.sql(f'''CREATE SEQUENCE {name}; GRANT USAGE,SELECT ON SEQUENCE {name} TO axion_consumer; CREATE FUNCTION {name}() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW."EventId"='{event}'::uuid THEN PERFORM nextval('{name}'); RAISE EXCEPTION 'synthetic private fault'; END IF; RETURN NEW; END $$; CREATE TRIGGER {name} BEFORE INSERT ON "NotificacionesVenta" FOR EACH ROW EXECUTE FUNCTION {name}();''')
        try:
            l.restart_same('consumer');observed=[];end=time.monotonic()+220
            while len(observed)<4 and time.monotonic()<end:
                n=l.scalar(f'SELECT CASE WHEN is_called THEN last_value ELSE 0 END FROM {name}')
                if n>len(observed):
                    self.assertEqual(len(observed)+1,n);observed.append(time.monotonic());l.record('retry_attempt',event=event,attempt=n,at=observed[-1])
                time.sleep(.05)
            self.assertEqual(4,len(observed));gaps=[b-a for a,b in zip(observed,observed[1:])]
            for actual,minimum in zip(gaps,(5,30,120)):self.assertGreaterEqual(actual,minimum-.2)
            def dlq():
                with l.amqp() as ch:
                    m,p,b=ch.basic_get(QUEUE+'.dlq',auto_ack=False)
                    if m:
                        ch.basic_nack(m.delivery_tag,requeue=True);return (p,b)
            props,body=wait(dlq,20,'terminal DLQ')
            self.assertEqual(event,props.message_id);self.assertEqual(3,props.headers['x-axion-retry'])
            self.assertFalse(l.effect(event));self.assertEqual(0,l.scalar('SELECT count(*) FROM "IntegrationInbox" WHERE "EventId"=%s',(event,)))
            self.assertEqual(before,l.snapshot());l.record('retry_gaps_and_dlq_passed',event=event,gaps=gaps,attempts=4)
        finally:l.sql(f'DROP TRIGGER {name} ON "NotificacionesVenta"; DROP FUNCTION {name}(); DROP SEQUENCE {name};')
        status,_,_=l.api('POST','/api/integracion/eventos/'+event+'/reintentar',{'confirmar':True});self.assertEqual(202,status)
        l.wait_effect(event);self.assertEqual(before,l.snapshot());l.record('dlq_replay_real_effect_no_repost',event=event)

if __name__=='__main__':unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
