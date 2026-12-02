"""Run immutable browser cases against the attested pristine runtime in an owned lab.

No release/publish claim. Credentials and raw reports stay in private scratch.
Runtime images are reused as runtimes only; the preserved f82ae237 binaries are mounted read-only.
"""
import collections
from datetime import date, timedelta
import fcntl
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from parte3.receipts import sha256, verify_runtime, write_receipt

WORK = ROOT / '.superpowers/sdd/2026-11-12-parte3-implementacion-integral'
RUN = json.loads((WORK / 'run.json').read_text())['run_id']
SCRATCH = Path(os.environ['AXION_SCRATCH']).resolve()
EVIDENCE = ROOT / 'docs/entregable-parte-3/evidencias' / RUN
SNAPSHOT = SCRATCH / 'baseline-f82ae237'
JWT = re.compile(r'eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}')


def private_json(path, value):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'w') as output:
        json.dump(value, output, indent=2)


class Lab:
    def __init__(self):
        self.private = SCRATCH / f'baseline-e2e-{time.time_ns()}'
        self.private.mkdir(mode=0o700)
        self.ids = []
        self.network = f'axion-parte3-{RUN}-baseline'
        self.network_created = False
        self.env = {**os.environ, 'TMPDIR': str(SCRATCH)}
        secret = SCRATCH / 'baseline-e2e-credentials.json'
        if not secret.exists():
            private_json(secret, {name: 'Ax3_' + secrets.token_urlsafe(36) + '9aZ'
                                 for name in ['postgres', 'jwt', 'password']})
        if secret.stat().st_mode & 0o077:
            raise RuntimeError('Private credential permissions are too broad')
        self.secrets = json.loads(secret.read_text())
        if set(self.secrets) != {'postgres', 'jwt', 'password'} or not all(len(v) >= 32 for v in self.secrets.values()):
            raise RuntimeError('Existing private credentials are incomplete; nothing was regenerated')
        self.metadata = json.loads(sorted(EVIDENCE.glob('*-read-only-baseline-metadata.json'))[-1].read_text())
        self.labels = ['--label', 'axion-parte3=true', '--label', f'axion-parte3.run={RUN}',
                       '--label', 'axion-parte3.scope=baseline-e2e']

    def safe(self, text):
        for value in self.secrets.values():
            text = text.replace(value, '[REDACTED]')
        return JWT.sub('[REDACTED_JWT]', text)

    def docker(self, *args):
        result = subprocess.run(['docker', *args], env=self.env, text=True, capture_output=True)
        if result.returncode:
            raise RuntimeError(self.safe(f'Docker lab operation {args[0]} failed: {result.stderr.strip()}'))
        return result.stdout.strip()

    def envfile(self, name, values):
        target = self.private / f'{name}.env'
        descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, 'w') as output:
            for key, value in values.items():
                output.write(f'{key}={value}\n')
        return str(target)

    def create(self, service, image, environment, mounts=(), public=False, command=()):
        # Only images already present locally. No unreviewed pull happens here.
        self.docker('image', 'inspect', '--format', '{{.Id}}', image)
        name = f'axion-parte3-{RUN}-baseline-{service}'
        args = ['run', '-d', '--name', name, *self.labels, '--network', self.network,
                '--network-alias', service, '--memory', '384m' if service == 'postgres' else '512m',
                '--memory-swap', '512m' if service == 'postgres' else '768m', '--cpus', '1', '--pids-limit', '128',
                '--env-file', self.envfile(service, environment)]
        if service == 'postgres':
            args += ['--tmpfs', '/var/lib/postgresql/data:rw,size=192m']
        else:
            args += ['--entrypoint', 'sh', '--workdir', '/app']
        for source, target in mounts:
            args += ['--mount', f'type=bind,src={source},dst={target},readonly']
        if public:
            args += ['-p', '127.0.0.1::8080']
        identifier = self.docker(*args, image, *command)
        self.ids.append(identifier)
        return identifier

    def url(self, identifier):
        port = self.docker('port', identifier, '8080/tcp')
        if not port.startswith('127.0.0.1:'):
            raise RuntimeError('Lab is not bound exclusively to loopback')
        return 'http://' + port

    def owned(self, identifier):
        labels = json.loads(self.docker('inspect', '--format', '{{json .Config.Labels}}', identifier))
        return labels.get('axion-parte3.run') == RUN and labels.get('axion-parte3.scope') == 'baseline-e2e'

    def start(self):
        provenance = json.loads(sorted(EVIDENCE.glob('*-original-runtime-snapshot.json'))[-1].read_text())
        if verify_runtime(SNAPSHOT, provenance['runtime_files']):
            raise RuntimeError('Pristine binaries changed')
        if subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', 'src/OpenSource1.Blazor'], cwd=ROOT).returncode:
            raise RuntimeError('UI changed before pristine browser baseline')
        runtime = SNAPSHOT / 'tests/OpenSource1.SmokeTests/bin/Debug/net10.0'
        roots = json.loads((runtime / 'OpenSource1.Blazor.staticwebassets.runtime.json').read_text())['ContentRoots']
        mounts = [(str(SNAPSHOT), str(ROOT))]
        for item in roots:
            source = Path(item)
            if source.is_relative_to(ROOT):
                target = SNAPSHOT / source.relative_to(ROOT)
                if not target.exists():
                    # Build-only compressed assets, derived from the unchanged original UI sources.
                    if not source.is_relative_to(ROOT / 'src/OpenSource1.Blazor/obj'):
                        raise RuntimeError('Unexpected missing static asset root')
                    shutil.copytree(source, target)
            elif str(source).startswith('/home/ray/.nuget/packages/microsoft.aspnetcore.app.internal.assets/') and source.is_dir():
                mounts.append((str(source), str(source)))
            else:
                raise RuntimeError('Unapproved static asset mount')
        self.docker('network', 'create', *self.labels, self.network)
        self.network_created = True
        pg_image = self.docker('image', 'inspect', '--format', '{{.Id}}', 'postgres:17-alpine')
        self.pg = self.create('postgres', pg_image, {'POSTGRES_USER': 'postgres', 'POSTGRES_PASSWORD': self.secrets['postgres']})
        deadline = time.monotonic() + 90
        while True:
            probe = subprocess.run(['docker', 'exec', self.pg, 'pg_isready', '-h', '127.0.0.1', '-U', 'postgres'],
                                   env=self.env, capture_output=True)
            if probe.returncode == 0:
                break
            if time.monotonic() > deadline:
                raise RuntimeError('Pristine lab PostgreSQL did not reach TCP readiness')
            time.sleep(0.3)
        for database in ['AxionERP_App', 'AxionERP_Identity']:
            self.docker('exec', self.pg, 'psql', '-U', 'postgres', '-d', 'postgres', '-v', 'ON_ERROR_STOP=1',
                        '-c', f'CREATE DATABASE "{database}"')
        images = {r['name'].rsplit('-', 1)[0]: r['image_id'] for r in self.metadata['legacy_installation']}
        api_image = images['/axion-parte2-api']
        web_image = images['/axion-parte2-blazor']
        common = {'ASPNETCORE_ENVIRONMENT': 'Development', 'ASPNETCORE_URLS': 'http://+:8080',
                  'AllowedHosts': '127.0.0.1;localhost;api;web', 'DOTNET_PROCESSOR_COUNT': '2',
                  'DOTNET_GCHeapHardLimit': '0x10000000', 'DOTNET_CLI_TELEMETRY_OPTOUT': '1'}
        binary_root = str(ROOT / 'tests/OpenSource1.SmokeTests/bin/Debug/net10.0')
        def command(assembly):
            return ['-c', f'mkdir -p /lab/content && cd /lab/content && exec dotnet {binary_root}/{assembly}.dll --contentRoot /lab/content']
        self.web = self.create('web', web_image, {**common, 'Api__BaseAddress': 'http://api:8080/'},
                               mounts, True, command('OpenSource1.Blazor'))
        self.web_url = self.url(self.web)
        self.api = self.create('api', api_image, {**common,
            'ConnectionStrings__DefaultConnection': f'Host=postgres;Database=AxionERP_App;Username=postgres;Password={self.secrets["postgres"]}',
            'ConnectionStrings__IdentityConnection': f'Host=postgres;Database=AxionERP_Identity;Username=postgres;Password={self.secrets["postgres"]}',
            'Jwt__Issuer': 'AxionERP.PristineLab', 'Jwt__Audience': 'AxionERP.PristineLab',
            'Jwt__SigningKey': self.secrets['jwt'], 'UserSeed__Enabled': 'true',
            'UserSeed__DefaultPassword': self.secrets['password'], 'UserSeed__ResetPasswords': 'false',
            'Database__ApplyMigrationsOnStartup': 'true', 'Database__RecreateOnPendingModelChangesInDevelopment': 'false',
            'Cors__AllowedOrigins__0': self.web_url}, mounts, True, command('OpenSource1.Api'))
        self.api_url = self.url(self.api)
        for url in [self.api_url, self.web_url]:
            while True:
                try:
                    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url + '/health/live', timeout=3) as response:
                        if response.status == 200:
                            break
                except Exception:
                    pass
                if time.monotonic() > deadline:
                    raise RuntimeError('Pristine lab HTTP readiness failed')
                time.sleep(0.3)
        private_json(self.private / 'attestation.json', {'run_id': RUN,
            'api': {'id': self.api, 'url': self.api_url}, 'web': {'id': self.web, 'url': self.web_url}})
        write_receipt(EVIDENCE, 'baseline-lab-start', {'status': 'started', 'source_head': 'f82ae237e9409ed02f3ab276661abe2698678057',
            'dataset': 'synthetic private lab seed, not owner data', 'images': {'api_runtime_only': api_image, 'web_runtime_only': web_image, 'postgres': pg_image},
            'services': {'api': self.api, 'web': self.web, 'postgres': self.pg}, 'urls': [self.web_url, self.api_url],
            'runtime_version': self.docker('exec', self.api, 'dotnet', '--list-runtimes')})

    def seed_browser_prerequisites(self):
        """Prepare documented original-suite prerequisites through pristine business APIs.

        The immutable cases create and delete their own CRUD clients, then assume a
        persistent client and posted invoice exist for search/contextual navigation.
        No fixture/assertion is modified, and no SQL ledger insertion is used.
        """
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        token = None
        def request(path, data=None):
            headers = {'Content-Type': 'application/json'}
            if token:
                headers['Authorization'] = 'Bearer ' + token
            req = urllib.request.Request(self.api_url + path, headers=headers,
                data=json.dumps(data).encode() if data is not None else None)
            with opener.open(req, timeout=30) as response:
                return json.load(response)
        token = request('/api/auth/login', {'userNameOrEmail': 'admin', 'password': self.secrets['password']})['accessToken']
        client = request('/api/socios-negocio', {'nombreComercial': 'Cliente laboratorio baseline', 'email': 'baseline@lab.invalid'})
        product = request('/api/productos', {'codigo': 'P3BASELINE', 'nombre': 'Producto laboratorio baseline', 'precioVenta': 100})
        warehouse = request('/api/almacenes')['items'][0]
        template = next(p for p in request('/api/diarios-inventario/plantillas') if p['codigo'] == 'ARTICULO')
        batch = request('/api/diarios-inventario/lotes', {'plantillaDiarioId': template['id'], 'codigo': 'P3BASELINE', 'nombre': 'Apertura baseline sintética', 'bloqueado': False})
        today = date.today().isoformat()
        request(f'/api/diarios-inventario/lotes/{batch["id"]}/lineas', {'fechaRegistro': today, 'fechaDocumento': today,
            'tipoMovimiento': 3, 'productoId': product['id'], 'almacenId': warehouse['id'],
            'unidadMedidaId': product['unidadMedidaBaseId'], 'cantidad': 10, 'costoUnitario': 50})
        registration = request(f'/api/diarios-inventario/lotes/{batch["id"]}/registrar', {})
        draft = request('/api/facturas-venta/borradores', {'socioNegocioId': client['id'], 'almacenId': warehouse['id'],
            'fechaRegistro': today, 'fechaDocumento': today, 'fechaVencimiento': (date.today() + timedelta(days=30)).isoformat()})
        request(f'/api/facturas-venta/borradores/{draft["id"]}/lineas', {'tipo': 1, 'productoId': product['id'],
            'cantidad': 1, 'precioUnitario': 100, 'almacenId': warehouse['id']})
        sale = request(f'/api/facturas-venta/borradores/{draft["id"]}/postear', {})
        write_receipt(EVIDENCE, 'baseline-browser-prerequisites', {'status': 'created',
            'dataset': 'synthetic owned lab, pristine business APIs only', 'cliente': client['id'],
            'producto': product['id'], 'registro': registration, 'factura': sale})

    def playwright(self, phase, options, config='parte3-baseline.config.ts'):
        env = {**self.env, 'AXION_RUN_ID': RUN, 'AXION_BASELINE_PRIVATE_DIR': str(self.private),
            'AXION_BASELINE_PHASE': phase, 'E2E_BASE_URL': self.web_url, 'E2E_API_URL': self.api_url,
            'E2E_PASSWORD': self.secrets['password'], 'E2E_PARTE2': '1', 'E2E_TRACE': '0',
            'E2E_API_CAIDA': '1' if phase == 'api-down' else '0',
            'E2E_CAPTURAS': str(self.private / 'captures' / phase), 'NODE_OPTIONS': '--max-old-space-size=384'}
        Path(env['E2E_CAPTURAS']).mkdir(parents=True)
        command = [str(ROOT / 'tests/e2e/node_modules/.bin/playwright'), 'test', '-c', config,
                   '--workers=1', '--retries=0', '--trace=off', '--update-snapshots=none',
                   '--output', str(self.private / (phase + '-artifacts')), *options]
        log = self.private / (phase + '.log')
        with log.open('x') as output:
            result = subprocess.run(command, cwd=ROOT / 'tests/e2e', env=env, stdout=output, stderr=subprocess.STDOUT)
        report = self.private / (phase + '.json')
        cases = []
        if report.exists():
            data = json.loads(report.read_text())
            def visit(suite, parents):
                for spec in suite.get('specs', []):
                    for test in spec.get('tests', []):
                        results = test.get('results', [])
                        cases.append({'id': spec['id'] + ':' + test.get('projectId', test.get('projectName', '')),
                            'name': '/'.join(parents + [spec['title']]), 'expected': test.get('expectedStatus'),
                            'outcome': results[-1].get('status') if results else 'not-executed'})
                for child in suite.get('suites', []):
                    visit(child, parents + [child.get('title', '')])
            for suite in data.get('suites', []):
                visit(suite, [suite.get('title', '')])
        public_log = EVIDENCE / f'{time.time_ns()}-baseline-e2e-{phase}.txt'
        public_log.write_text(self.safe(log.read_text()))
        errors = [f"{c['name']}: {c['outcome']}" for c in cases
                  if c['outcome'] != 'passed' or c['expected'] != 'passed']
        if not cases:
            errors.append('No actual browser cases reported')
        receipt = write_receipt(EVIDENCE, 'baseline-e2e-' + phase, {'command': command, 'exit_code': result.returncode,
            'cases': cases, 'errors': errors, 'log': str(public_log), 'log_sha256': sha256(public_log),
            'private_raw_report': str(report), 'private_raw_report_sha256': sha256(report) if report.exists() else None,
            'captures': [{'path': str(p), 'sha256': sha256(p)} for p in sorted(Path(env['E2E_CAPTURAS']).glob('*.png'))],
            'screenshots_scope': 'Unreviewed private captures; not visual acceptance', 'dataset': 'synthetic lab only'})
        print(f'Baseline E2E {phase}: exit={result.returncode}, cases={len(cases)}, errors={len(errors)}, receipt={receipt}', flush=True)
        print(self.safe('\n'.join(log.read_text().splitlines()[-12:])), flush=True)
        return result.returncode or bool(errors), cases

    def close(self):
        for identifier in reversed(self.ids):
            if not self.owned(identifier):
                raise RuntimeError('Lab ownership changed; cleanup refused')
            log = self.docker('logs', '--tail', '200', identifier)
            (self.private / (identifier[:12] + '.container.log')).write_text(self.safe(log))
            self.docker('rm', '-f', identifier)
        if self.network_created:
            self.docker('network', 'rm', self.network)


def main():
    os.umask(0o077)
    with (SCRATCH / 'serial.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        lab = Lab()
        try:
            lab.start()
            lab.seed_browser_prerequisites()
            if '--families-only' in sys.argv:
                code, _ = lab.playwright('families', [], 'parte3-families.config.ts')
                return int(bool(code))
            code, cases = lab.playwright('main', ['--grep-invert', '@api-caida'])
            if not lab.owned(lab.api):
                raise RuntimeError('API ownership changed; stop refused')
            lab.docker('stop', '--time', '10', lab.api)
            attestation = lab.private / 'attestation.json'
            current = json.loads(attestation.read_text())
            current['api_down'] = {'id': lab.api, 'url': lab.api_url}
            attestation.write_text(json.dumps(current, indent=2))
            failure_code, failure_cases = lab.playwright('api-down', ['specs/07-errores.spec.ts', '--grep', '@api-caida'])
            return int(bool(code or failure_code))
        except Exception as error:
            message = lab.safe(str(error))
            write_receipt(EVIDENCE, 'baseline-lab-failed', {'status': 'failed', 'cause': message, 'private_directory': str(lab.private)})
            print(message, file=sys.stderr)
            return 1
        finally:
            lab.close()


if __name__ == '__main__':
    sys.exit(main())
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
