"""Smoke a local frontend image's login HTML and exact current assets.
Not authentication, Production, release, image-security or TLS acceptance.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import time
import urllib.request
ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', required=True)
    args = parser.parse_args()
    os.umask(0o077)
    run = 'ui-image-' + secrets.token_hex(5)
    out = ROOT / '.local/parte3/recovery-20261117' / run
    out.mkdir(parents=True, mode=0o700)
    command = ['docker', 'run', '-d', '--name', 'axion-parte3-' + run,
        '--label', 'axion-parte3.run=' + run, '--label', 'axion-parte3.scope=ui-image-check',
        '--memory', '512m', '--memory-swap', '768m', '--cpus', '1', '--pids-limit', '128',
        '--read-only', '--tmpfs', '/tmp:rw,size=67108864', '--tmpfs', '/app/storage:rw,size=67108864',
        '-e', 'HOME=/tmp', '-e', 'ASPNETCORE_ENVIRONMENT=Development',
        '-e', 'ASPNETCORE_URLS=http://+:8080', '-e', 'AllowedHosts=127.0.0.1;localhost',
        '-p', '127.0.0.1::8080', args.image]
    cid = subprocess.check_output(command, text=True).strip()
    result = {'scope': __doc__, 'command': command, 'container': cid, 'checks': [], 'status': 'failed'}
    try:
        info = json.loads(subprocess.check_output(['docker', 'inspect', cid], text=True))[0]
        result['image_id'] = info['Image']
        port = info['NetworkSettings']['Ports']['8080/tcp'][0]['HostPort']
        url = 'http://127.0.0.1:' + port
        http = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        deadline = time.monotonic() + 30
        while True:
            try:
                with http.open(url + '/health/live', timeout=2) as r:
                    assert r.status == 200
                break
            except Exception:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(.25)
        for relative in ['account/login', 'app.css', 'ui.css', 'app.forms.js', 'vendor/chart.umd.js']:
            with http.open(url + '/' + relative, timeout=5) as r:
                data, status = r.read(), r.status
            assert status == 200 and len(data) > 100
            digest = hashlib.sha256(data).hexdigest()
            record = {'url': url + '/' + relative, 'status': status, 'bytes': len(data), 'sha256': digest}
            if relative == 'account/login':
                assert b'userNameOrEmail' in data and b'password' in data
            else:
                expected = hashlib.sha256((ROOT / 'src/OpenSource1.Blazor/wwwroot' / relative).read_bytes()).hexdigest()
                assert digest == expected, (relative, digest, expected)
                record['equals_current_source'] = True
            result['checks'].append(record)
        result['status'] = 'passed'
    except Exception as error:
        result['error'] = str(error)
    finally:
        labels = json.loads(subprocess.check_output(['docker', 'inspect', '--format', '{{json .Config.Labels}}', cid], text=True))
        if labels.get('axion-parte3.run') != run or labels.get('axion-parte3.scope') != 'ui-image-check':
            raise RuntimeError('Refusing cleanup of a different container')
        subprocess.run(['docker', 'stop', '--time', '10', cid], check=True, stdout=subprocess.DEVNULL)
        (out / 'runtime.log').write_text(subprocess.check_output(['docker', 'logs', cid], text=True, stderr=subprocess.STDOUT))
        info = json.loads(subprocess.check_output(['docker', 'inspect', cid], text=True))[0]
        result['owned_container_stopped'] = not info['State']['Running']
        (out / 'receipt.json').write_text(json.dumps(result, indent=2))
    print(json.dumps({'receipt': str(out / 'receipt.json'), 'status': result['status'], 'checks': len(result['checks']), 'error': result.get('error')}))
    return int(result['status'] != 'passed')

if __name__ == '__main__':
    raise SystemExit(main())
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
