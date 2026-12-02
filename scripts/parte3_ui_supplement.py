"""Portable supplementary slow-feedback and messaging browser checks.
Uses only its own labelled HTTP lab and preserves all data/logs. No builds,
publication or changes to other services. Run after the serial UI campaign.
"""
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]

def main():
    os.umask(0o077)
    out = ROOT / '.local/parte3/recovery-20261117' / ('ui-supplement-' + str(time.time_ns()))
    out.mkdir(parents=True, mode=0o700)
    env = dict(os.environ, DOTNET_PROCESSOR_COUNT='2', DOTNET_GCHeapHardLimit='0x18000000')
    log = (out / 'lab.log').open('x')
    controller = subprocess.Popen(['python3', 'scripts/parte3_web_lab.py', '--evidence', str(out), '--lifetime', '900'],
                                  cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    results = []
    try:
        deadline = time.monotonic() + 120
        states = []
        while time.monotonic() < deadline:
            states = list(out.glob('ui-lab-*/state.json'))
            if states:
                break
            if controller.poll() is not None:
                raise RuntimeError('Supplementary own lab exited; inspect retained log')
            time.sleep(.2)
        if len(states) != 1:
            raise RuntimeError('No unique ready lab')
        private = states[0].parent
        for script in ['parte3-slow-feedback.mjs', 'parte3-test_messaging_browser.mjs']:
            output = private / (script + '.log')
            command = ['node', 'tests/e2e/' + script, str(private)]
            with output.open('x') as stream:
                run = subprocess.run(command, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT)
            reports = []
            for line in output.read_text().splitlines():
                try:
                    item = json.loads(line)
                    if isinstance(item, dict) and 'receipt' in item:
                        reports.append(item['receipt'])
                except json.JSONDecodeError:
                    pass
            failures = []
            if run.returncode or not reports:
                failures.append('process or missing report')
            for report in reports:
                data = json.loads(Path(report).read_text())
                if not data.get('cases') or any(c['outcome'] != 'passed' for c in data['cases']):
                    failures.append('failed or empty cases')
            result = {'command': command, 'exit_code': run.returncode, 'reports': reports, 'errors': failures}
            results.append(result)
            print(script, result, flush=True)
            print(output.read_text()[-2500:], flush=True)
        state = json.loads(states[0].read_text())
        (out / 'receipt.json').write_text(json.dumps({'scope': 'supplementary real local HTTP UI only',
            'results': results, 'private': str(private), 'binary_identity': state['binaries']}, indent=2))
        print('SUPPLEMENT=' + str(out / 'receipt.json'), flush=True)
        return int(any(r['errors'] for r in results))
    finally:
        for state in out.glob('ui-lab-*/state.json'):
            (state.parent / 'close.request').write_text('supplement complete; keep data and evidence\n')
        try:
            controller.wait(timeout=30)
        except subprocess.TimeoutExpired:
            print('Owned controller still closing; inspect before starting other heavy work', flush=True)
        log.close()

if __name__ == '__main__':
    raise SystemExit(main())
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
