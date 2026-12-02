"""Additional operational partitions, always final real processes and owned data."""
import concurrent.futures,json,os,re,sys,threading,time,unittest,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from lab import Lab,DockerBarrier,wait,QUEUE,EXCHANGE,KEY,runtime,private_write,pika

class RecoveryCompositionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.lab=Lab().start();cls.lab.masters()
    @classmethod
    def tearDownClass(cls):cls.lab.close()
    def dlq(self,event,consume=True):
        with self.lab.amqp() as ch:
            m,p,b=ch.basic_get(QUEUE+'.dlq',auto_ack=False)
            if not m:return False
            matches=p.message_id==event
            if matches and consume:ch.basic_ack(m.delivery_tag)
            else:ch.basic_nack(m.delivery_tag,requeue=True)
            return b if matches else False
    def worker_b(self):
        l=self.lab;x=l.info('consumer');args=['run','-d','--pull=never','--network','axion-parte3-'+l.instance+'-backend','--memory','256m','--cpus','0.75','--pids-limit','128','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges:true','--user',x['Config']['User'],'--tmpfs','/tmp:size=32m','--label','axion.parte3.owner='+l.instance,'--label','com.docker.compose.project=axion-parte3-'+l.instance,'--label','com.docker.compose.service=consumer-b']
        for m in x['Mounts']:
            if m['Destination'].endswith('.json'):
                assert not m['RW'];args+=['--mount','type=bind,src='+m['Source']+',dst='+m['Destination']+',readonly']
        args += [x['Image'],*(x['Config']['Cmd'] or [])]
        cid=runtime.docker(args).stdout.decode().strip();l.refresh();other=l.info('consumer-b');assert other['Id']==cid and other['Image']==x['Image'];return other
    def test_01_two_consumer_processes_contend_same_inbox_then_conflicting_hash_dlq(self):
        l=self.lab;l.control('stop','consumer','relay');sale,_=l.sale();event=sale['eventoId'];payload=l.scalar('SELECT "Payload" FROM "IntegrationOutbox" WHERE "Id"=%s',(event,));before=l.snapshot()
        # The shipped subscription has prefetch10. Fill that bounded credit
        # with identical copies, then a newly registered process must receive
        # the next copy; two publishes alone can both prefetch to process A.
        for _ in range(10):l.publish(payload,event)
        try:
            with l.barrier('NotificacionesVenta','INSERT',event) as blocked:
                l.restart_same('consumer');wait(blocked,20,'first process before commit');other=self.worker_b()
                wait(lambda:l.queues()[QUEUE]['consumers']==2,20,'both process subscriptions');l.publish(payload,event)
                wait(lambda:l.scalar("SELECT count(*) FROM pg_stat_activity WHERE usename='axion_consumer' AND wait_event_type='Lock'")>=2,25,'two distinct worker backend transactions blocked')
                self.assertFalse(l.effect(event));self.assertNotEqual(l.info('consumer')['State']['Pid'],other['State']['Pid']);l.record('two_consumer_contention_observed',event=event,ids=[l.info('consumer')['Id'],other['Id']],pids=[l.info('consumer')['State']['Pid'],other['State']['Pid']],image=other['Image'])
            l.wait_effect(event);wait(lambda:l.queues()[QUEUE]['messages_ready']==0 and l.queues()[QUEUE]['messages_unacknowledged']==0,25,'both duplicate ACKs')
            self.assertEqual(1,l.scalar('SELECT count(*) FROM "IntegrationInbox" WHERE "EventId"=%s',(event,)))
            frozen=l.sql('SELECT * FROM "NotificacionesVenta" WHERE "EventId"=%s',(event,));l.publish({**payload,'total':payload['total']+1},event);wait(lambda:self.dlq(event),20,'conflicting hash DLQ')
            self.assertEqual(frozen,l.sql('SELECT * FROM "NotificacionesVenta" WHERE "EventId"=%s',(event,)));self.assertEqual(before,l.snapshot());l.record('two_process_duplicate_and_hash_conflict_passed',event=event)
        finally:
            if 'consumer-b' in l.infos:
                extra=l.info('consumer-b');logs=runtime.docker(['logs',extra['Id']],check=False);(l.out/'consumer-b.log').write_bytes(logs.stdout+logs.stderr);runtime.docker(['stop',extra['Id']]);self.assertFalse(l.info('consumer-b')['State']['Running'])
            l.restart_same('relay')
        wait(lambda:l.scalar('SELECT "PublishedAtUtc" IS NOT NULL FROM "IntegrationOutbox" WHERE "Id"=%s',(event,)),25,'outbox duplicate published')
        wait(lambda:l.queues()[QUEUE]['messages_ready']==0 and l.queues()[QUEUE]['messages_unacknowledged']==0,25,'shared lab drained')
    def test_02_real_quorum_broker_nack_relay_pending_then_same_event_recovers(self):
        l=self.lab;l.control('stop','consumer','relay');wait(lambda:l.depth()==0,10,'empty primary prerequisite')
        broker=l.info('rabbitmq')['Id'];policy='integral-capacity';seeds=[];path=l.root/'private/relay.json';original=path.read_text();settings=json.loads(original)
        runtime.docker(['exec',broker,'rabbitmqctl','set_policy','-p','axion',policy,'^axion\\.ventas\\.notificaciones$',json.dumps({'max-length':1,'overflow':'reject-publish'}),'--apply-to','queues'])
        try:
            # A tiny operator policy forces an actual broker NACK without filling
            # the production 10,000-message bound. Quorum overshoot is not denied.
            for _ in range(16):
                event=str(uuid.uuid4())
                try:l.publish(b'lab-capacity-sentinel',event);seeds.append(event)
                except pika.exceptions.NackError:break
            else:self.fail('broker capacity control did not generate NACK')
            sale,_=l.sale();event=sale['eventoId'];before=l.snapshot()
            with DockerBarrier(l,'pass') as proxy:
                settings['RabbitMq'].update(Host=proxy.host,Port=proxy.port);private_write(path,json.dumps(settings));l.restart_same('relay')
                wait(lambda:l.scalar('SELECT "LastError" FROM "IntegrationOutbox" WHERE "Id"=%s',(event,)),20,'relay NACK backoff')
                self.assertTrue(any(r['direction']=='broker' and r['method']==[60,120] for r in proxy.records));self.assertIsNone(l.scalar('SELECT "PublishedAtUtc" FROM "IntegrationOutbox" WHERE "Id"=%s',(event,)))
                l.control('stop','relay');l.record('real_broker_nack_relay_unpublished',event=event,frames=proxy.records,acceptedSentinels=len(seeds))
        finally:
            runtime.docker(['exec',broker,'rabbitmqctl','clear_policy','-p','axion',policy]);private_write(path,original)
            with l.amqp() as ch:
                while True:
                    m,p,b=ch.basic_get(QUEUE,auto_ack=False)
                    if not m:break
                    if p.message_id in seeds:ch.basic_ack(m.delivery_tag)
                    else:ch.basic_nack(m.delivery_tag,requeue=True);break
            l.restart_same('relay');l.restart_same('consumer')
        l.wait_effect(event);self.assertEqual(before,l.snapshot());l.record('nack_same_event_recovery_passed',event=event)
    def test_03_retry_destination_missing_returns_and_keeps_original(self):
        l=self.lab;l.control('stop','consumer');sale,_=l.sale();event=sale['eventoId'];before=l.snapshot();name='zzz_lab_'+uuid.uuid4().hex[:8]
        l.sql(f'''CREATE FUNCTION {name}() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW."EventId"='{event}'::uuid THEN RAISE EXCEPTION 'private laboratory transient failure'; END IF; RETURN NEW; END $$; CREATE TRIGGER {name} BEFORE INSERT ON "NotificacionesVenta" FOR EACH ROW EXECUTE FUNCTION {name}();''')
        path=l.root/'private/consumer.json';original=path.read_text();settings=json.loads(original)
        try:
            with DockerBarrier(l,'pass') as proxy:
                settings['RabbitMq'].update(Host=proxy.host,Port=proxy.port);private_write(path,json.dumps(settings))
                with l.barrier('NotificacionesVenta','INSERT',event) as blocked:
                    l.restart_same('consumer');wait(blocked,20,'effect held after topology provisioning')
                    with l.amqp() as ch:
                        self.assertEqual(0,ch.queue_declare(QUEUE+'.retry.1',passive=True).method.message_count)
                        self.assertEqual(0,ch.queue_delete(QUEUE+'.retry.1').method.message_count)
                wait(lambda:any(r['direction']=='broker' and r['method']==[60,50] for r in proxy.records),20,'retry mandatory return')
                wait(lambda:any(r['direction']=='client' and r['method']==[60,120] for r in proxy.records),20,'original requeued after bounded transfer failure')
                self.assertFalse(l.effect(event));self.assertGreaterEqual(l.queues()[QUEUE]['messages_ready']+l.queues()[QUEUE]['messages_unacknowledged'],1);l.control('stop','consumer');l.record('retry_missing_original_retained',event=event,frames=proxy.records)
        finally:l.sql(f'DROP TRIGGER {name} ON "NotificacionesVenta"; DROP FUNCTION {name}();');private_write(path,original);l.restart_same('consumer')
        l.wait_effect(event);self.assertEqual(before,l.snapshot());l.record('retry_missing_recovery_passed',event=event)
    def test_04_dlq_missing_real_return_no_original_loss(self):
        l=self.lab;l.control('stop','consumer');sale,_=l.sale();event=sale['eventoId'];poison=str(uuid.uuid4());before=l.snapshot();path=l.root/'private/consumer.json';original=path.read_text();settings=json.loads(original)
        try:
            with DockerBarrier(l,'hold_ack') as proxy:
                settings['RabbitMq'].update(Host=proxy.host,Port=proxy.port);private_write(path,json.dumps(settings));l.restart_same('consumer');wait(proxy.held,25,'probe committed ACK held');self.assertTrue(l.effect(event))
                with l.amqp() as ch:
                    self.assertEqual(0,ch.queue_declare(QUEUE+'.dlq',passive=True).method.message_count)
                    self.assertEqual(0,ch.queue_delete(QUEUE+'.dlq').method.message_count)
                l.publish(b'{invalid',poison);(proxy.folder/'release').touch()
                wait(lambda:any(r['direction']=='broker' and r['method']==[60,50] for r in proxy.records),20,'DLQ mandatory return')
                wait(lambda:any(r['direction']=='client' and r['method']==[60,120] for r in proxy.records),20,'poison original requeue')
                l.control('stop','consumer');l.record('dlq_missing_original_retained',event=poison,frames=proxy.records)
        finally:private_write(path,original);l.restart_same('consumer')
        wait(lambda:QUEUE+'.dlq' in l.queues(),25,'same consumer recreated its deleted DLQ')
        wait(lambda:self.dlq(poison),25,'original eventually durable DLQ');self.assertEqual(before,l.snapshot());l.record('dlq_missing_recovery_passed',event=poison)
    def test_05_retry_ttl_destination_unroutable_across_broker_restart_retains_event(self):
        l=self.lab;l.control('stop','consumer');sale,_=l.sale();event=sale['eventoId'];before=l.snapshot();name='lab_'+uuid.uuid4().hex[:8]
        l.sql(f'''CREATE FUNCTION {name}() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW."EventId"='{event}'::uuid THEN RAISE EXCEPTION 'private laboratory transient failure'; END IF; RETURN NEW; END $$; CREATE TRIGGER {name} BEFORE INSERT ON "NotificacionesVenta" FOR EACH ROW EXECUTE FUNCTION {name}();''')
        def retry_depth():
            with l.amqp() as ch:return ch.queue_declare(QUEUE+'.retry.1',passive=True).method.message_count
        try:
            l.restart_same('consumer');wait(lambda:retry_depth()>=1,20,'actual first retry queue')
            # Remove route immediately while the5s TTL is still running, before
            # waiting for graceful process shutdown.
            with l.amqp() as ch:ch.queue_unbind(QUEUE,EXCHANGE,KEY)
            l.control('stop','consumer','relay')
            time.sleep(6);self.assertFalse(l.effect(event));l.control('stop','rabbitmq');runtime.compose(l.c,l.root.parent,['start','--wait','rabbitmq']);l.refresh()
            configured=runtime.docker(['exec',l.info('rabbitmq')['Id'],'rabbitmqctl','eval','application:get_env(rabbit, dead_letter_worker_publisher_confirm_timeout).']).stdout.decode()
            match=re.search(r'\{ok,\s*(\d+)\}',configured)
            if match is None:self.fail('No actual broker settlement value: '+configured)
            settlement_ms=int(match[1]);self.assertGreaterEqual(settlement_ms,1000);self.assertLessEqual(settlement_ms,300000)
            l.record('unroutable_dlx_real_broker_settlement_deadline',event=event,settlementMilliseconds=settlement_ms)
        finally:
            l.sql(f'DROP TRIGGER {name} ON "NotificacionesVenta"; DROP FUNCTION {name}();')
            with l.amqp() as ch:ch.queue_bind(QUEUE,EXCHANGE,KEY)
            l.restart_same('consumer');l.restart_same('relay')
        wait(lambda:l.effect(event),(settlement_ms+999)//1000+30,'same retained event after actual DLX settlement period')
        self.assertEqual(before,l.snapshot());l.record('expired_retry_unroutable_broker_restart_recovery_passed',event=event)

if __name__=='__main__':unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
