"""Opt-in real PostgreSQL/Identity/HTTPS demo acceptance; durable, owned labs only."""
import copy
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from parte3 import runtime
from parte3.backup import backup
from parte3.config import ConfigError, load, instance_dir, read_demo_test_password
from demo_password_support import api, explicit_operation, inventory, login, snapshot, users, verify_all


class DemoPasswordInstallTests(unittest.TestCase):
    def test_fresh_all_accounts_https_repeat_warm_explicit_guard_backup_and_extras(self):
        os.umask(0o077)
        input_path = Path(os.environ['AXION_DEMO_PASSWORD_FILE'])
        desired = read_demo_test_password(input_path)
        name = 'dp-' + format(time.time_ns(), 'x')
        data = ROOT / '.local/parte3/instances'
        out = ROOT / '.local/parte3/recovery-20261117/demo-seed' / name
        out.mkdir(parents=True, mode=0o700)
        record = {'instance': name, 'steps': [], 'secretPrinted': False}
        def save():
            (out / 'receipt.json').write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n')
        def step(name, **details):
            record['steps'].append({'name': name, 'passed': True, **details}); save()
        def cli(action, *options, expect=0):
            p = subprocess.run([sys.executable, str(ROOT / 'scripts/axion.py'), action,
                '--instance', name, '--data-dir', str(data), *options], capture_output=True, env=runtime.clean_environment(), timeout=900)
            self.assertFalse(desired.encode() in p.stdout + p.stderr, 'Credential leaked by CLI')
            path = out / (action + '-' + str(time.time_ns()) + '.log')
            path.write_bytes(p.stdout + p.stderr)
            self.assertEqual(expect, p.returncode, 'CLI result; inspect ' + str(path))
            return json.loads(p.stdout or p.stderr)
        def free_port():
            with socket.socket() as sock:
                sock.bind(('127.0.0.1', 0)); return sock.getsockname()[1]
        gateway = None; config = None
        try:
            ports = [free_port(), free_port()]
            self.assertNotEqual(*ports)
            cli('up', '--profile', 'demo', '--source', 'build', '--builder', os.environ['AXION_BUILDER'],
                '--web-port', str(ports[0]), '--api-port', str(ports[1]),
                '--allow-demo-test-password', '--demo-test-password-file', str(input_path))
            config = load(data, name)
            self.assertTrue(config['secrets']['seed'] == desired, 'Literal input changed')
            self.assertIs(config['allowDemoTestPassword'], True)
            private = instance_dir(data, name) / 'private'
            boot = json.loads((private / 'bootstrap.json').read_text())
            self.assertFalse(boot['UserSeed']['ResetPasswords'])
            self.assertTrue(boot['UserSeed']['DefaultPassword'] == desired)
            self.assertTrue(all(json.loads((private / (s + '.json')).read_text())['UserSeed']['DefaultPassword'] is None
                                for s in ('api', 'relay', 'consumer')))
            step('fresh-real-cli-up', profile='demo', optIn=True)
            # Lab-only localhost certificate trusted explicitly by THIS process.
            # No Tailscale identity/certificate is copied and verification is never disabled.
            tls_dir = out / 'tls'; tls_dir.mkdir(mode=0o700)
            p = subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2',
                '-subj', '/CN=localhost', '-addext', 'subjectAltName=DNS:localhost',
                '-keyout', str(tls_dir / 'key.pem'), '-out', str(tls_dir / 'cert.pem')], capture_output=True)
            self.assertEqual(0, p.returncode, 'Lab certificate creation failed')
            (tls_dir / 'key.pem').chmod(0o600)
            (tls_dir / 'Caddyfile').write_text('https://localhost:9443 {\n tls /tls/cert.pem /tls/key.pem\n reverse_proxy '+
                'axion-parte3-' + name + '-api-1:8080 {\n header_up Host api:8080\n }\n}\n')
            images = runtime.image_references(json.loads((instance_dir(data, name) / 'images.lock.json').read_text()))
            gateway = runtime.docker(['run', '-d', '--name', 'axion-demo-tls-' + name,
                '--label', 'axion.parte3.owner=' + name, '--memory', '96m', '--cpus', '.25', '--pids-limit', '64',
                '--read-only', '--user', str(os.getuid()), '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges:true',
                '--tmpfs', '/tmp:rw,size=16m', '--network', 'axion-parte3-' + name + '-local',
                '-p', '127.0.0.1::9443', '--mount', 'type=bind,src=' + str(tls_dir) + ',dst=/tls,readonly',
                images['gateway'], 'caddy', 'run', '--config', '/tls/Caddyfile', '--adapter', 'caddyfile']).stdout.decode().strip()
            tls = {'ca': tls_dir / 'cert.pem', 'port': int(runtime.docker(['port', gateway, '9443/tcp']).stdout.decode().strip().split(':')[-1])}
            deadline = time.monotonic() + 30
            while True:
                try:
                    status, token = login(config, 'admin', desired, tls)
                    if status == 200 and token: break
                except (OSError, ConnectionError): pass
                if time.monotonic() > deadline: self.fail('Own HTTPS gateway not ready')
                time.sleep(.25)
            accounts = verify_all(config, data, desired, tls)
            record['accounts'] = accounts
            self.assertEqual(10, len(accounts)); self.assertEqual(9, sum(a['active'] for a in accounts))
            step('all-ten-passwords-and-real-https-logins', active=9, inactiveRejected=1, TLSValidated=True)
            _, _, provenance = inventory(config, data, desired, tls)
            (out / 'managed-provenance.json').write_text(json.dumps(provenance, ensure_ascii=False, indent=2) + '\n')
            # An extra Admin is NOT part of the whitelist. Separate password, never copied into receipts.
            extra_password = 'ExtraOnly9!' + secrets.token_urlsafe(24)
            code, body = api(config, '/api/users', {'email': 'extra@lab.invalid',
                'fullName': 'Unmanaged lab extra', 'password': extra_password}, token=token, tls=tls)
            self.assertEqual(201, code)
            extra = next(u for u in users(config, data) if u['Email'] == 'extra@lab.invalid')
            code, _ = api(config, '/api/users/assign-role', {'userId': extra['Id'], 'role': 'Administrador'}, token=token, tls=tls)
            self.assertEqual(204, code)
            before_users = users(config, data)
            before = snapshot(config, data)
            config_bytes = (instance_dir(data, name) / 'instance.json').read_bytes()
            cli('seed', '--profile', 'demo')
            cli('up', '--source', 'build', '--builder', os.environ['AXION_BUILDER'])
            self.assertTrue(before == snapshot(config, data), 'Warm/reseed mutated data or Identity')
            self.assertTrue(config_bytes == (instance_dir(data, name) / 'instance.json').read_bytes())
            step('repeat-seed-and-warm-up-no-rotation', extraUserPreserved=True, allIdentityColumnsPreserved=True, businessRowsPreserved=True)
            # Input flags cannot turn an existing instance into a password reset command.
            cli('up', '--profile', 'demo', '--allow-demo-test-password', '--demo-test-password-file', str(input_path), expect=2)
            self.assertTrue(before == snapshot(config, data))
            step('existing-cli-input-rejected-before-effects')
            for permitted, proof in ((False, provenance), (True, [{**u, 'id': 'unproven'} if i == 1 else u for i, u in enumerate(provenance)])):
                with self.assertRaises(ConfigError):
                    explicit_operation(config, data, desired, proof, lambda: self.fail('Backup reached on rejected input'), permit=permitted, tls=tls)
                self.assertTrue(before == snapshot(config, data), 'Rejected explicit operation mutated state')
            step('explicit-permission-and-unproven-homonym-fail-closed')
            for _ in range(2):
                no_op = explicit_operation(config, data, desired, provenance, lambda: self.fail('No-difference operation requested a backup/reset'), permit=True, tls=tls)
                self.assertEqual(0, no_op['changed'])
                self.assertTrue(before == snapshot(config, data), 'No-op operation changed stamps/hash/data')
            step('explicit-repeat-no-difference-no-reset')
            # Exercise a REAL native Identity reset in the lab only, on one proven
            # account, then reconcile through the explicit flow with encrypted backup.
            target = next(u for u in provenance if u['user'] == 'ejecutor')
            changed_password = 'LabChanged9!' + secrets.token_urlsafe(24)
            code, _ = api(config, '/api/users/' + target['id'] + '/reset-password', {'newPassword': changed_password}, token=token, tls=tls)
            self.assertEqual(204, code)
            changed = snapshot(config, data)
            def failed_backup(): raise ConfigError('Synthetic pre-write backup failure')
            with self.assertRaises(ConfigError):
                explicit_operation(config, data, desired, provenance, failed_backup, permit=True, tls=tls)
            self.assertTrue(changed == snapshot(config, data))
            step('backup-failure-preserves-all-state-before-reset')
            saved = backup(config, data)
            self.assertTrue(Path(saved['archive']).is_file())
            # Invalid Identity input fails through the real API and leaves the
            # sealed backup and EVERY identity/business row unchanged.
            code, _ = api(config, '/api/users/' + target['id'] + '/reset-password', {'newPassword': 'weak'}, token=token, tls=tls)
            self.assertEqual(400, code)
            self.assertTrue(changed == snapshot(config, data))
            step('identity-validation-failure-with-retained-encrypted-backup', backup=saved)
            applied = explicit_operation(config, data, desired, provenance, lambda: saved, permit=True, tls=tls)
            self.assertEqual(1, applied['changed'])
            after = users(config, data)
            mutable = {'PasswordHash', 'SecurityStamp', 'ConcurrencyStamp'}
            for prior in before_users:
                current = next(u for u in after if u['Id'] == prior['Id'])
                self.assertTrue(current == prior if prior['Id'] != target['id'] else
                    all(current[key] == value for key, value in prior.items() if key not in mutable),
                    'Explicit operation changed unrelated Identity state')
            self.assertEqual(200, login(config, 'extra@lab.invalid', extra_password, tls)[0])
            again_before = snapshot(config, data)
            self.assertEqual(0, explicit_operation(config, data, desired, provenance, lambda: self.fail('Unexpected reset'), permit=True, tls=tls)['changed'])
            self.assertTrue(again_before == snapshot(config, data))
            # All metadata/roles/business rows remain from before the lab's explicit change.
            _, metadata_after, proof_after = inventory(config, data, desired, tls)
            self.assertEqual(provenance, proof_after)
            self.assertTrue(all(value == again_before[key] for key, value in before.items() if key != 'axion_identity/AspNetUsers'))
            step('one-account-native-reset-read-back-and-repeat-noop', changed=1, extrasPreserved=True, metadataPreserved=True)
            record['finalAccounts'] = verify_all(config, data, desired, tls)
            record['state'] = 'passed'; record['images'] = images; save()
            print(json.dumps({'receipt': str(out / 'receipt.json'), 'instance': name, 'steps': len(record['steps']), 'state': record['state']}))
        except Exception as error:
            record.update(state='failed-preserve', errorType=type(error).__name__); save(); raise
        finally:
            if gateway:
                info = json.loads(runtime.docker(['inspect', gateway]).stdout)[0]
                self.assertEqual(name, info['Config']['Labels'].get('axion.parte3.owner'))
                runtime.docker(['stop', gateway])
            if config: runtime.stop(config, data)
            # Keep all own volumes/configs/backups/evidence; no purges.


if __name__ == '__main__': unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
