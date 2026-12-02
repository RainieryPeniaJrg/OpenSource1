"""Run every frozen browser case, fail on skips or identity losses. Owned HTTP only.
Usage: python3 scripts/parte3_original_browser.py --state <private lab dir> --phase main|api-down
The API-down phase requires the supervisor's actual controlled-stop attestation.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]

def parse(report):
    cases = []
    def walk(suite, parents):
        for spec in suite.get('specs', []):
            for test in spec.get('tests', []):
                results = test.get('results', [])
                cases.append({'id': spec['id'] + ':' + test.get('projectId', test.get('projectName', '')),
                              'name': '/'.join(parents + [spec['title']]), 'expected': test.get('expectedStatus'),
                              'outcome': results[-1].get('status') if results else 'not-executed'})
        for child in suite.get('suites', []):
            walk(child, parents + [child.get('title', '')])
    for suite in report.get('suites', []):
        walk(suite, [suite.get('title', '')])
    return cases

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('--phase', choices=['main', 'api-down'], required=True)
    args = parser.parse_args()
    os.umask(0o077)
    private = args.state.resolve()
    state = json.loads((private / 'state.json').read_text())
    import parte3_verify as proof
    from parte3.receipts import sha256
    integrity = proof.check_originals()
    if integrity['differences']:
        raise RuntimeError('Frozen original inputs changed')
    run = private / ('original-browser-' + args.phase + '-' + str(time.time_ns()))
    run.mkdir(mode=0o700)
    captures = run / 'captures'
    captures.mkdir()
    environment = dict(os.environ, AXION_UI_LAB=str(private), E2E_BASE_URL=state['web'], E2E_API_URL=state['api'],
                       E2E_PASSWORD=state['password'], E2E_PARTE2='1', E2E_TRACE='0', E2E_CAPTURAS=str(captures),
                       E2E_API_CAIDA='1' if args.phase == 'api-down' else '0', NODE_OPTIONS='--max-old-space-size=384')
    options = ['specs/07-errores.spec.ts', '--grep', '@api-caida'] if args.phase == 'api-down' else ['--grep-invert', '@api-caida']
    executable = ROOT / 'tests/e2e/node_modules/.bin/playwright'
    command = [str(executable), 'test', '-c', 'parte3-candidate.config.ts', '--workers=1', '--retries=0', '--trace=off',
               '--update-snapshots=none', '--output', str(run / 'artifacts'), *options]
    source = proof.source_snapshot()
    # First discover the exact immutable case identities using the same grep/project/config.
    expected = []
    # Outage guard must remain active in both discovery and execution.
    for listing in [True, False]:
        log = run / ('discovery.log' if listing else 'execution.log')
        env = dict(environment, AXION_UI_PHASE=args.phase)
        with log.open('x') as output:
            result = subprocess.run(command + (['--list'] if listing else []), cwd=ROOT / 'tests/e2e', env=env, stdout=output, stderr=subprocess.STDOUT)
        report = private / ('original-' + args.phase + '.json')
        if not report.exists():
            print(log.read_text()[-6000:])
            raise RuntimeError('No browser JSON report; inspect ' + str(log))
        target = run / ('discovery.json' if listing else 'execution.json')
        target.write_bytes(report.read_bytes())
        if listing:
            expected = parse(json.loads(target.read_text()))
            if result.returncode or not expected:
                raise RuntimeError('Frozen browser discovery failed: ' + str(log))
    observed = parse(json.loads(target.read_text()))
    expected_ids = Counter(c['id'] for c in expected)
    observed_ids = Counter(c['id'] for c in observed)
    differences = list((expected_ids - observed_ids).elements()) + list((observed_ids - expected_ids).elements())
    failures = [c for c in observed if c['outcome'] != 'passed' or c['expected'] != 'passed']
    files = {str(p.relative_to(run)): sha256(p) for p in run.rglob('*') if p.is_file()}
    receipt = {'scope': 'full frozen Parte1/2 browser main' if args.phase == 'main' else 'separate controlled own API-down batch',
               'command': command, 'exit_code': result.returncode, 'source_manifest': source, 'original_integrity': integrity,
               'binary_identity': state['binaries'], 'run': state['run'], 'cases': observed,
               'expected_count': len(expected), 'observed_count': len(observed), 'identity_differences': differences,
               'passed': sum(c['outcome'] == 'passed' for c in observed), 'failed': len(failures), 'files': files}
    if args.phase == 'api-down':
        receipt['controlled_outage'] = json.loads((private / 'api-down.json').read_text())
    (run / 'receipt.json').write_text(json.dumps(receipt, indent=2))
    print(json.dumps({k: receipt[k] for k in ['exit_code', 'expected_count', 'observed_count', 'passed', 'failed', 'identity_differences']}))
    print('receipt=' + str(run / 'receipt.json'))
    for case in failures:
        print(case)
    return int(bool(result.returncode or differences or failures or not observed))

if __name__ == '__main__':
    raise SystemExit(main())
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
