"""Source -> immutable image -> running DLL -> PostgreSQL -> event proof."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'test.slnx').is_file())
sys.path.insert(0, str(ROOT / 'tests/integral'))
from lab import Lab, runtime
from parte3.release import context_files


class RuntimeProvenanceTests(unittest.TestCase):
    def test_final_sources_images_loaded_binaries_database_and_restart_same_event(self):
        l = Lab().start()
        try:
            context = json.loads((l.root / 'build-context-manifest.json').read_text())
            current = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in context_files(ROOT)}
            self.assertEqual(context['files'], current)
            digest = hashlib.sha256(json.dumps(current, sort_keys=True).encode()).hexdigest()
            lock = json.loads((l.root / 'images.lock.json').read_text())
            self.assertEqual(digest, context['sourceManifestSha256'])
            self.assertEqual(digest, lock['sourceManifestSha256'])
            self.assertFalse(any(n.startswith(('tests/', '.local/', '.superpowers/')) for n in current))
            binaries = {}
            for service, kind, name in [('api', 'api', 'OpenSource1.Api'), ('web', 'web', 'OpenSource1.Blazor'), ('relay', 'worker', 'OpenSource1.Worker'), ('consumer', 'worker', 'OpenSource1.Worker')]:
                info = l.info(service)
                self.assertEqual(lock['images'][kind]['effectiveReference'], info['Image'])
                self.assertEqual(['dotnet', name+'.dll'], info['Config']['Entrypoint'])
                self.assertTrue(info['HostConfig']['ReadonlyRootfs'])
                self.assertFalse(info['HostConfig']['Privileged'])
                for key in ('Memory', 'NanoCpus', 'PidsLimit'):
                    self.assertGreater(info['HostConfig'][key], 0)
                for mount in info['Mounts']:
                    dst = mount['Destination']
                    self.assertNotEqual('/app', dst)
                    self.assertFalse(dst.endswith(('.dll', '.deps.json', '.runtimeconfig.json')))
                paths = ['/app/'+name+s for s in ('.dll', '.deps.json', '.runtimeconfig.json')]
                paths += ['/app/OpenSource1.Application.dll', '/app/OpenSource1.Core.dll']
                if service != 'web':
                    paths += ['/app/OpenSource1.Infrastructure.dll']
                live = runtime.docker(['exec', info['Id'], 'sha256sum', *paths]).stdout.decode().splitlines()
                static = runtime.docker(['run', '--rm', '--pull=never', '--network', 'none', '--memory', '64m', '--cpus', '0.25', '--pids-limit', '32', '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges:true', '--label', 'axion.parte3.owner='+l.instance, '--label', 'axion.parte3.scope=integral-image-proof', '--entrypoint', 'sha256sum', info['Image'], *paths]).stdout.decode().splitlines()
                self.assertEqual(static, live)
                binaries[service] = {'id': info['Id'], 'pid': info['State']['Pid'], 'image': info['Image'], 'hashes': live}
            db = {}
            for name in ('axion_app', 'axion_identity'):
                db[name] = {'oid': l.scalar('SELECT oid FROM pg_database WHERE datname=current_database()', db=name), 'history': l.sql('SELECT "MigrationId","ProductVersion" FROM "__EFMigrationsHistory" ORDER BY "MigrationId"', db=name)}
                self.assertTrue(db[name]['history'])
            db['systemIdentifier'] = l.scalar('SELECT system_identifier::text FROM pg_control_system()')
            self.assertEqual(0, l.scalar("SELECT count(*) FROM pg_trigger WHERE NOT tgisinternal AND tgname LIKE 'lab_%%'"))
            l.masters()
            sale, _ = l.sale()
            event = sale['eventoId']
            l.wait_effect(event)
            financial = l.snapshot()
            effect = l.sql('SELECT * FROM "NotificacionesVenta" WHERE "EventId"=%s', (event,))
            self.assertEqual(1, len(effect))
            for service in ('api', 'relay', 'consumer'):
                l.restart_same(service)
                self.assertEqual(binaries[service]['id'], l.info(service)['Id'])
                self.assertEqual(binaries[service]['image'], l.info(service)['Image'])
            self.assertEqual(financial, l.snapshot())
            self.assertEqual(effect, l.sql('SELECT * FROM "NotificacionesVenta" WHERE "EventId"=%s', (event,)))
            self.assertEqual(1, l.scalar('SELECT count(*) FROM "IntegrationInbox" WHERE "EventId"=%s', (event,)))
            l.record('source_image_loaded_binary_db_event_restart_provenance_passed', sourceManifestSha256=digest, binaries=binaries, database=db, event=event, ventaId=sale['ventaId'], facturaId=sale['facturaId'])
        finally:
            l.close()


if __name__ == '__main__':
    unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
