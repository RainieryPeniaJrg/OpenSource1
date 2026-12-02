"""Exercise the actual bootstrap process on a retained, owned persistent PostgreSQL volume."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[3]


class SeedCliInstallTests(unittest.TestCase):
    def test_fresh_warm_restart_seed_and_invalid_secret_preserve_persistent_state(self):
        scratch = Path(os.environ['AXION_SCRATCH'])
        run = os.environ.get('AXION_RUN_ID', 'p3-20261113T001259Z')
        name = 'axion-parte3-install-' + secrets.token_hex(6)
        private = ROOT / '.local/parte3/recovery-20261117' / name
        private.mkdir(mode=0o700, parents=True)
        values = {key: 'Ax3_' + secrets.token_urlsafe(32) + '9aZ' for key in ['postgres', 'password', 'jwt']}
        secret = private / 'postgres.env'
        with os.fdopen(os.open(secret, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as output:
            output.write('POSTGRES_PASSWORD=' + values['postgres'] + '\n')
        original_hash = hashlib.sha256(secret.read_bytes()).hexdigest()
        labels = ['--label', 'axion-parte3=true', '--label', f'axion-parte3.run={run}']

        def docker(*args):
            result = subprocess.run(['docker', *args], capture_output=True, text=True)
            self.assertEqual(0, result.returncode, f'Owned Docker {args[0]} failed ({result.returncode})')
            return result.stdout.strip()

        def owned(identifier):
            self.assertEqual(run, docker('inspect', '--format', '{{index .Config.Labels "axion-parte3.run"}}', identifier))

        volume = docker('volume', 'create', *labels, name + '-data')
        identifier = docker('run', '-d', '--name', name, *labels, '--memory', '512m', '--memory-swap', '768m',
            '--cpus', '1', '--pids-limit', '128', '--env-file', str(secret),
            '--mount', f'type=volume,src={volume},dst=/var/lib/postgresql/data', '-p', '127.0.0.1::5432', 'postgres:17-alpine')
        try:
            port = docker('port', identifier, '5432/tcp').split(':')[-1]
            env = {**os.environ, 'ConnectionStrings__DefaultConnection': f'Host=127.0.0.1;Port={port};Database=AxionERP_App;Username=postgres;Password={values["postgres"]}',
                'ConnectionStrings__IdentityConnection': f'Host=127.0.0.1;Port={port};Database=AxionERP_Identity;Username=postgres;Password={values["postgres"]}',
                'Jwt__SigningKey': values['jwt'], 'UserSeed__Enabled': 'true', 'UserSeed__DefaultPassword': values['password']}
            assembly = ROOT / 'src/OpenSource1.Bootstrap/bin/Debug/net10.0/OpenSource1.Bootstrap.dll'

            def cli(mode, extra=None, success=True):
                result = subprocess.run(['dotnet', str(assembly), mode, 'demo'], env={**env, **(extra or {})},
                                        capture_output=True, text=True, timeout=180)
                for value in values.values():
                    self.assertNotIn(value, result.stdout + result.stderr)
                self.assertEqual(0 if success else 1, result.returncode, f'Bootstrap {mode} rc={result.returncode}')
                report = json.loads(result.stdout)
                self.assertEqual(success, report['success'])
                with (private / (mode + '-' + secrets.token_hex(3) + '.json')).open('x') as output:
                    json.dump(report, output)
                return report

            def query(database, sql):
                owned(identifier)
                return docker('exec', identifier, 'psql', '-U', 'postgres', '-d', database, '-At', '-v', 'ON_ERROR_STOP=1', '-c', sql)

            cli('migrate')
            cli('seed')
            cli('verify')
            before = query('AxionERP_App', 'SELECT count(*),sum("Cantidad") FROM "MovimientosProducto"')
            self.assertEqual('1|100.000000', before)
            users = query('AxionERP_Identity', 'SELECT count(*),md5(string_agg("PasswordHash",\',\' ORDER BY "Id")) FROM "AspNetUsers"')
            second = cli('seed')
            self.assertTrue(any('created=0' in (s.get('version') or '') for s in second['stages']))
            owned(identifier)
            docker('restart', '--time', '10', identifier)
            restarted_port = docker('port', identifier, '5432/tcp').split(':')[-1]
            for key in ['ConnectionStrings__DefaultConnection', 'ConnectionStrings__IdentityConnection']:
                env[key] = env[key].replace(f'Port={port};', f'Port={restarted_port};')
            # Provisioner waits for authenticated TCP, not an internal Unix-socket probe.
            cli('migrate')
            cli('seed')
            cli('verify')
            cli('seed', {'UserSeed__DefaultPassword': 'weak'}, success=False)
            self.assertEqual(before, query('AxionERP_App', 'SELECT count(*),sum("Cantidad") FROM "MovimientosProducto"'))
            self.assertEqual(users, query('AxionERP_Identity', 'SELECT count(*),md5(string_agg("PasswordHash",\',\' ORDER BY "Id")) FROM "AspNetUsers"'))
            self.assertEqual(original_hash, hashlib.sha256(secret.read_bytes()).hexdigest())
            with (private / 'persistent-volume.json').open('x') as output:
                json.dump({'volume': volume, 'run': run, 'retained': True, 'stock': before}, output)
        finally:
            owned(identifier)
            docker('rm', '-f', identifier)
            # Preserve the exact persistent volume; no volume deletion or global cleanup.


if __name__ == '__main__':
    unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
