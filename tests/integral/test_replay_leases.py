"""Real replay/claim races. No synthetic lease arithmetic or production hooks."""
import concurrent.futures
import json
from pathlib import Path
import sys
import time
import unittest
import uuid

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'test.slnx').is_file())
sys.path.insert(0, str(ROOT / 'tests/integral'))
from lab import Lab, DockerBarrier, wait, private_write


class ReplayLeaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = Lab().start()
        cls.lab.masters()
        for user in ('admin', 'supervisor', 'vendedor', 'ejecutor'):
            cls.lab.auth(user)

    @classmethod
    def tearDownClass(cls):
        cls.lab.close()

    def test_01_active_lease_real_expiry_replay_claim_race_then_received_duplicate(self):
        l = self.lab
        l.control('stop', 'consumer', 'relay')
        sale, wire = l.sale()
        event = sale['eventoId']
        url = '/api/integracion/eventos/' + event + '/reintentar'
        before = l.snapshot()
        stored = l.sql('SELECT "StatusCode","Body","Location" FROM "VentaIdempotency" WHERE "Body"::jsonb->>\'eventoId\'=%s', (event,))
        path = l.root / 'private/relay.json'
        original = path.read_text()
        settings = json.loads(original)
        paused = False
        statuses = []
        try:
            with DockerBarrier(l, 'hold_confirm') as proxy:
                settings['RabbitMq'].update(Host=proxy.host, Port=proxy.port)
                private_write(path, json.dumps(settings))
                l.restart_same('relay')
                wait(proxy.held, 25, 'accepted publish before relay mark')
                l.control('pause', 'relay')
                paused = True
                self.assertTrue(l.info('relay')['State']['Paused'])
                leased = l.sql('SELECT "LeaseOwner","LeaseUntilUtc","PublishedAtUtc" FROM "IntegrationOutbox" WHERE "Id"=%s', (event,))
                self.assertIsNotNone(leased[0][0])
                self.assertIsNone(leased[0][2])
                for user, body, expected in [('admin', {'confirmar': True}, 409), ('supervisor', {'confirmar': True}, 403), ('vendedor', {'confirmar': True}, 403), ('ejecutor', {'confirmar': True}, 403), (None, {'confirmar': True}, 401), ('admin', {'confirmar': False}, 400)]:
                    self.assertEqual(expected, l.api('POST', url, body, user=user)[0])
                self.assertEqual(leased, l.sql('SELECT "LeaseOwner","LeaseUntilUtc","PublishedAtUtc" FROM "IntegrationOutbox" WHERE "Id"=%s', (event,)))
                self.assertEqual(0, l.scalar('SELECT count(*) FROM "IntegrationOperations" WHERE "EventId"=%s AND "ReplayCount">0', (event,)))
                remaining = float(l.scalar('SELECT extract(epoch FROM greatest("LeaseUntilUtc"-now(),interval \'0\')) FROM "IntegrationOutbox" WHERE "Id"=%s', (event,)))
                self.assertGreater(remaining, 0)
                start = time.monotonic()
                wait(lambda: l.scalar('SELECT "LeaseUntilUtc"<=now() FROM "IntegrationOutbox" WHERE "Id"=%s', (event,)), 40, 'REAL lease expiration')
                with l.connect() as blocker:
                    blocker.autocommit = False
                    blocker.execute('SELECT "Id" FROM "IntegrationOutbox" WHERE "Id"=%s FOR UPDATE', (event,))
                    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                        pending = [pool.submit(l.api, 'POST', url, {'confirmar': True}) for _ in range(2)]
                        wait(lambda: l.scalar("SELECT count(*) FROM pg_stat_activity WHERE usename='axion_api' AND wait_event_type='Lock' AND query LIKE '%%IntegrationOutbox%%'") >= 2, 10, 'two actual replay transactions blocked')
                        l.control('unpause', 'relay')
                        paused = False
                        blocker.commit()
                        statuses = [f.result(timeout=30)[0] for f in pending]
                self.assertTrue(all(s in (202, 409) for s in statuses), statuses)
                self.assertEqual(statuses.count(202), l.scalar('SELECT coalesce(max("ReplayCount"),0) FROM "IntegrationOperations" WHERE "EventId"=%s', (event,)))
                l.record('real_expired_lease_replay_claim_race', event=event, waitedSeconds=time.monotonic()-start, originalRemaining=remaining, statuses=statuses, apiTransactionsBlocked=2)
        finally:
            if paused:
                l.control('unpause', 'relay')
            private_write(path, original)
            l.restart_same('relay')
            l.restart_same('consumer')
        l.wait_effect(event)
        wait(lambda: l.scalar('SELECT "PublishedAtUtc" IS NOT NULL AND "LeaseOwner" IS NULL FROM "IntegrationOutbox" WHERE "Id"=%s', (event,)), 40, 'release published and no lease')
        prior = l.scalar('SELECT coalesce(max("ReplayCount"),0) FROM "IntegrationOperations" WHERE "EventId"=%s', (event,))
        self.assertEqual(202, l.api('POST', url, {'confirmar': True})[0])
        wait(lambda: l.scalar('SELECT "PublishedAtUtc" IS NOT NULL FROM "IntegrationOutbox" WHERE "Id"=%s', (event,)), 40, 'received-event replay published')
        self.assertEqual(prior+1, l.scalar('SELECT "ReplayCount" FROM "IntegrationOperations" WHERE "EventId"=%s', (event,)))
        self.assertTrue(l.scalar('SELECT "LastActor" IS NOT NULL AND "LastReplayAtUtc" IS NOT NULL FROM "IntegrationOperations" WHERE "EventId"=%s', (event,)))
        self.assertEqual(1, l.scalar('SELECT count(*) FROM "IntegrationInbox" WHERE "EventId"=%s', (event,)))
        self.assertTrue(l.effect(event))
        self.assertEqual(before, l.snapshot())
        self.assertEqual(stored, l.sql('SELECT "StatusCode","Body","Location" FROM "VentaIdempotency" WHERE "Body"::jsonb->>\'eventoId\'=%s', (event,)))
        item = l.json('GET', '/api/integracion/eventos?eventId='+event)['items'][0]
        self.assertEqual('received', item['estado'])
        self.assertEqual(sale['ventaId'], item['ventaId'])
        self.assertEqual(sale['facturaId'], item['facturaId'])
        l.record('active_expired_race_and_received_replay_passed_no_repost', event=event, statuses=statuses, replayCount=prior+1)

    def test_02_filters_pagination_negative_boundaries_and_safe_error_over_real_http(self):
        l = self.lab
        l.control('stop', 'relay', 'consumer')
        sales = [l.sale()[0] for _ in range(2)]
        event = sales[0]['eventoId']
        l.sql('UPDATE "IntegrationOutbox" SET "LastError"=%s WHERE "Id"=%s', ('private_synthetic_error_not_for_http', event))
        before = l.snapshot()
        s, body, _ = l.api('GET', '/api/integracion/eventos?eventId='+event+'&ventaId='+sales[0]['ventaId']+'&estado=pending&page=1&pageSize=1', user='supervisor')
        self.assertEqual(200, s)
        result = json.loads(body)
        self.assertEqual((1, 1, 1), (result['total'], result['page'], result['pageSize']))
        self.assertEqual([event], [x['eventId'] for x in result['items']])
        self.assertNotIn(b'private_synthetic_error_not_for_http', body)
        self.assertNotIn(b'"payload"', body.lower())
        for query in ('page=0', 'page=-1', 'pageSize=0', 'pageSize=101', 'estado=future', 'eventId=not-a-guid'):
            self.assertEqual(400, l.api('GET', '/api/integracion/eventos?'+query)[0], query)
        for query in ('eventId='+str(uuid.uuid4()), 'page=2147483647&pageSize=100', 'eventId='+event+'&ventaId='+sales[1]['ventaId']):
            self.assertEqual([], l.json('GET', '/api/integracion/eventos?'+query)['items'])
        a = l.json('GET', '/api/integracion/eventos?page=1&pageSize=1')
        b = l.json('GET', '/api/integracion/eventos?page=2&pageSize=1')
        self.assertEqual(1, len(a['items']))
        self.assertEqual(1, len(b['items']))
        self.assertNotEqual(a['items'][0]['eventId'], b['items'][0]['eventId'])
        self.assertEqual(before, l.snapshot())
        l.record('real_http_operational_filters_pagination_sanitization_passed', event=event)
        l.restart_same('relay')
        l.restart_same('consumer')


if __name__ == '__main__':
    unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
