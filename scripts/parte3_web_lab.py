"""Owned candidate HTTP lab. No production/TLS claim. Keep private state and data.

Usage: python3 scripts/parte3_web_lab.py [--evidence DIRECTORY] [--lifetime SECONDS]
Requires current Debug/net10.0 API, Bootstrap and Blazor builds, Docker PostgreSQL,
and dotnet on PATH. Prints READY only after real migrate/seed/verify and HTTP probes.
"""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import threading
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, default=ROOT / '.local/parte3/recovery-20261117')
    parser.add_argument('--lifetime', type=int, default=10800)
    args = parser.parse_args()
    os.umask(0o077)
    private = args.evidence.resolve() / ('ui-lab-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S') + '-' + secrets.token_hex(3))
    private.mkdir(parents=True, mode=0o700)
    run = 'ui-' + secrets.token_hex(8)
    name = 'axion-parte3-' + run
    env = dict(os.environ, DOTNET_PROCESSOR_COUNT='2', DOTNET_GCHeapHardLimit='0x18000000')
    children, streams = [], []
    pg = None
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    def write(name, value):
        with (private / name).open('x') as f:
            json.dump(value, f, indent=2)
    def docker(*parts):
        result = subprocess.run(['docker', *parts], env=env, capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError('owned_docker_' + parts[0] + '_failed: ' + result.stderr.replace(password, '[PRIVATE]'))
        return result.stdout.strip()
    def port():
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            return s.getsockname()[1]
    def http(url):
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            if any(c.poll() is not None for c in children):
                raise RuntimeError('owned_http_process_exited')
            try:
                with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url + '/health/live', timeout=2) as r:
                    if r.status == 200:
                        return
            except Exception:
                pass
            time.sleep(.2)
        raise TimeoutError('owned_http_readiness_failed')
    password = 'Ax3_' + secrets.token_urlsafe(36) + 'a9Z'
    jwt = 'Ax3_' + secrets.token_urlsafe(48)
    try:
        pgport, apiport, webport = port(), port(), port()
        with (private / 'postgres.env').open('x') as f:
            f.write('POSTGRES_PASSWORD=' + password + '\nPOSTGRES_USER=postgres\n')
        labels = ['--label', 'axion-parte3.run=' + run, '--label', 'axion-parte3.scope=candidate-web']
        volume = name + '-data'
        docker('volume', 'create', *labels, volume)
        pg = docker('run', '-d', '--name', name, *labels, '--memory', '512m', '--memory-swap', '768m', '--cpus', '1', '--pids-limit', '128',
                    '--mount', f'type=volume,src={volume},dst=/var/lib/postgresql/data', '--env-file', str(private / 'postgres.env'),
                    '-p', f'127.0.0.1:{pgport}:5432', 'postgres:17-alpine')
        deadline = time.monotonic() + 60
        while subprocess.run(['docker', 'exec', pg, 'pg_isready', '-h', '127.0.0.1', '-U', 'postgres'], env=env, capture_output=True).returncode:
            if time.monotonic() > deadline:
                raise TimeoutError('owned_pg_readiness_failed')
            time.sleep(.2)
        common = dict(env, ConnectionStrings__DefaultConnection=f'Host=127.0.0.1;Port={pgport};Database=AxionWeb_App;Username=postgres;Password={password}',
                      ConnectionStrings__IdentityConnection=f'Host=127.0.0.1;Port={pgport};Database=AxionWeb_Identity;Username=postgres;Password={password}',
                      Jwt__SigningKey=jwt, Jwt__Issuer='Axion.OwnedWebLab', Jwt__Audience='Axion.OwnedWebLab',
                      UserSeed__Enabled='true', UserSeed__DefaultPassword=password, UserSeed__ResetPasswords='false',
                      Database__ApplyMigrationsOnStartup='false', Database__RecreateOnPendingModelChangesInDevelopment='false',
                      ASPNETCORE_ENVIRONMENT='Development', AllowedHosts='localhost;127.0.0.1',
                      Cors__AllowedOrigins__0=f'http://127.0.0.1:{webport}', OpenApi__Enabled='true')
        lockpath = Path(os.environ.get('AXION_SCRATCH', ROOT / '.local/parte3')) / 'serial.lock'
        lockpath.parent.mkdir(parents=True, exist_ok=True)
        with lockpath.open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            for action in ['migrate', 'seed', 'verify']:
                with (private / (action + '.json')).open('x') as log:
                    code = subprocess.run(['dotnet', str(ROOT / 'src/OpenSource1.Bootstrap/bin/Debug/net10.0/OpenSource1.Bootstrap.dll'), action, 'demo'],
                                          env=common, cwd=private, stdout=log, stderr=subprocess.STDOUT).returncode
                if code:
                    raise RuntimeError('owned_bootstrap_' + action + '_failed')
        binaries = {}
        for kind, number in [('api', apiport), ('web', webport)]:
            project = 'OpenSource1.Api' if kind == 'api' else 'OpenSource1.Blazor'
            binary = ROOT / 'src' / project / 'bin/Debug/net10.0' / (project + '.dll')
            binaries[kind] = {'path': str(binary), 'sha256': hashlib.sha256(binary.read_bytes()).hexdigest()}
            log = (private / (kind + '.log')).open('x')
            streams.append(log)
            child = subprocess.Popen(['dotnet', str(binary), '--contentRoot', str(ROOT / 'src' / project)],
                                     env=dict(common, ASPNETCORE_URLS=f'http://127.0.0.1:{number}', Api__BaseAddress=f'http://127.0.0.1:{apiport}/'),
                                     cwd=private, stdout=log, stderr=subprocess.STDOUT)
            children.append(child)
            http(f'http://127.0.0.1:{number}')
        state = {'run': run, 'scope': 'candidate-web', 'controller_pid': os.getpid(), 'postgres_id': pg, 'volume': volume,
                 'api_pid': children[0].pid, 'web_pid': children[1].pid, 'api': f'http://127.0.0.1:{apiport}', 'web': f'http://127.0.0.1:{webport}',
                 'password': password, 'private': str(private), 'binaries': binaries, 'scope_note': 'synthetic HTTP lab, not production TLS or external delivery'}
        write('state.json', state)
        assets = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT / 'src/OpenSource1.Blazor/wwwroot').rglob('*') if p.is_file()}
        write('assets.json', assets)
        print('WEB_LAB_READY ' + json.dumps({k: state[k] for k in ['controller_pid', 'api', 'web', 'private']}), flush=True)
        deadline = time.monotonic() + args.lifetime
        while not stop.wait(timeout=.5):
            if (private / 'api-down.request').exists() and not (private / 'api-down.json').exists():
                api_child = children[0]
                if api_child.poll() is not None:
                    raise RuntimeError('API exited before outage request; not an attested controlled stop')
                api_child.terminate()
                api_child.wait(timeout=15)
                with socket.socket() as probe:
                    probe.settimeout(2)
                    refused = probe.connect_ex(('127.0.0.1', apiport)) != 0
                write('api-down.json', {'run': run, 'pid': api_child.pid, 'url': state['api'],
                                       'exit_code': api_child.returncode, 'connection_refused': refused,
                                       'binary': binaries['api'], 'scope': 'controlled own API outage only'})
                print('API_DOWN_ATTESTED', flush=True)
            if (private / 'close.request').exists() or time.monotonic() >= deadline:
                break
    finally:
        for child in reversed(children):
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
        for stream in streams:
            stream.close()
        if pg:
            labels = json.loads(docker('inspect', '--format', '{{json .Config.Labels}}', pg))
            if labels.get('axion-parte3.run') != run or labels.get('axion-parte3.scope') != 'candidate-web':
                raise RuntimeError('owned_cleanup_refused')
            docker('stop', '--time', '10', pg)  # retain container + volume + private credentials for the successor
        print('WEB_LAB_CLOSED (data retained)', flush=True)

if __name__ == '__main__':
    main()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
