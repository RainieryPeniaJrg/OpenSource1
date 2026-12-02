"""Cold composed bootstrap: delayed TCP and post-stock-commit seed failure.

Opt-in owned lab only. The fault trigger is removed before application startup.
"""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import socket
import sys
import time
import unittest
import uuid

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'test.slnx').is_file())
sys.path.insert(0, str(ROOT / 'tests/integral'))
from lab import Lab, runtime, wait, private_write
from parte3.config import create, instance_dir, ConfigError


class ComposedBootstrapRecoveryTests(unittest.TestCase):
    def test_delayed_tcp_partial_seed_after_stock_commit_then_real_up_recovers_without_duplicates(self):
        l = Lab()
        data = ROOT / '.local/parte3/instances'
        def free_port():
            with socket.socket() as s:
                s.bind(('127.0.0.1', 0))
                return s.getsockname()[1]
        web, api = free_port(), free_port()
        runtime.preflight(l.instance, [web, api], fresh=True)
        l.c = create(data, l.instance, 'demo', 'build', web, api, runtime.choose_subnet(l.instance))
        l.root = instance_dir(data, l.instance)
        images = runtime.images_for(l.c, data, 'build', os.environ['AXION_BUILDER'])
        runtime.render(l.c, data, images)
        runtime.compose(l.c, data, ['up', '-d', '--wait', '--wait-timeout', '120', 'postgres'])
        l.refresh()
        name = 'lab_' + uuid.uuid4().hex[:12]
        trigger = False
        try:
            l.control('pause', 'postgres')
            try:
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    future = pool.submit(runtime.bootstrap, l.c, data, 'migrate')
                    wait(lambda: any(x['Config']['Labels'].get('com.docker.compose.service') == 'bootstrap' and x['State']['Running'] for x in runtime.container_infos(l.instance)), 20, 'real migrator process while TCP unavailable')
                    time.sleep(2)
                    self.assertFalse(future.done())
                    self.assertNotEqual('ready', runtime.status(l.c, data)['status'])
                    self.assertFalse(any(x['Config']['Labels'].get('com.docker.compose.service') in ('api', 'web') for x in runtime.container_infos(l.instance)))
                    l.record('composed_tcp_delay_not_ready', pausedDatabase=True, realBootstrapPending=True)
                    l.control('unpause', 'postgres')
                    self.assertTrue(future.result(timeout=90)['success'])
            finally:
                if l.info('postgres')['State']['Paused']:
                    l.control('unpause', 'postgres')
            for db in ('axion_app', 'axion_identity'):
                self.assertGreater(l.scalar('SELECT count(*) FROM "__EFMigrationsHistory"', db=db), 0)
            l.sql(f'''CREATE FUNCTION {name}() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW."OperationId"='demo-stock' AND NEW."Status"='complete' THEN RAISE EXCEPTION 'owned_lab_seed_mark_failure'; END IF; RETURN NEW; END $$; CREATE TRIGGER {name} BEFORE INSERT OR UPDATE ON "BootstrapSeedOperations" FOR EACH ROW EXECUTE FUNCTION {name}();''')
            trigger = True
            failed = runtime.compose(l.c, data, ['run', '--rm', '--no-deps', 'bootstrap', 'seed', 'demo'], check=False)
            private_write(l.out / 'partial-seed.log', (failed.stdout + failed.stderr).decode())
            self.assertNotEqual(0, failed.returncode)
            report = json.loads(failed.stdout)
            self.assertFalse(report['success'])
            self.assertEqual(1, l.scalar('SELECT count(*) FROM "RegistrosDiario"'))
            self.assertEqual(1, l.scalar('SELECT count(*) FROM "MovimientosProducto"'))
            self.assertEqual(100, l.scalar('SELECT sum("Cantidad") FROM "MovimientosProducto"'))
            self.assertEqual(0, l.scalar('SELECT count(*) FROM "BootstrapSeedOperations" WHERE "OperationId"=\'demo-stock\' AND "Status"=\'complete\''))
            self.assertNotEqual('ready', runtime.status(l.c, data)['status'])
            with self.assertRaises(ConfigError):
                runtime.bootstrap(l.c, data, 'verify')
            financial = l.snapshot()
            def users_fingerprint():
                raw = l.scalar('SELECT jsonb_agg(to_jsonb(t) ORDER BY "Id")::text FROM "AspNetUsers" t', db='axion_identity')
                return hashlib.sha256(raw.encode()).hexdigest()
            users = users_fingerprint()
            config_hash = hashlib.sha256((l.root / 'instance.json').read_bytes()).hexdigest()
            l.sql(f'DROP TRIGGER {name} ON "BootstrapSeedOperations"; DROP FUNCTION {name}();')
            trigger = False
            result = runtime.up(l.c, data, 'build', os.environ['AXION_BUILDER'])
            l.refresh()
            self.assertEqual('ready', result['status'])
            self.assertEqual('verified', result['login'])
            self.assertEqual(financial, l.snapshot())
            self.assertEqual(users, users_fingerprint())
            self.assertEqual(config_hash, hashlib.sha256((l.root / 'instance.json').read_bytes()).hexdigest())
            self.assertEqual(1, l.scalar('SELECT count(*) FROM "RegistrosDiario"'))
            self.assertEqual(1, l.scalar('SELECT count(*) FROM "MovimientosProducto"'))
            runtime.bootstrap(l.c, data, 'seed')
            self.assertEqual(financial, l.snapshot())
            self.assertEqual(users, users_fingerprint())
            l.masters()
            sale, _ = l.sale()
            l.wait_effect(sale['eventoId'])
            l.record('composed_delayed_tcp_partial_seed_recovery_passed', previousStock=100, priorBooksUnchanged=True, priorUsersUnchanged=True, configUnchanged=True, ventaId=sale['ventaId'], event=sale['eventoId'])
        finally:
            if trigger:
                l.sql(f'DROP TRIGGER {name} ON "BootstrapSeedOperations"; DROP FUNCTION {name}();')
            l.close()


if __name__ == '__main__':
    unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
