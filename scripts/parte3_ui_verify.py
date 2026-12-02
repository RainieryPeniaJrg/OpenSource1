"""Portable executable browser gates for T10-T13, on an attested current lab.
Supply AXION_UI_LAB=<private directory from scripts/parte3_web_lab.py>.
Heavy resources are bounded by the caller; all batches are serial.
"""
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
TASKS = {
    'T10': ['parte3-foundation.mjs'],
    'T11': ['parte3-test_shell_browser.mjs', 'parte3-slow-feedback.mjs', 'parte3-fix-skip.mjs'],
    'T12': ['parte3-forms-dom.mjs', 'parte3-test_masters_browser.mjs', 'parte3-control-contrast.mjs', 'parte3-palette-contrast.mjs'],
    'T13': ['parte3-business.mjs', 'parte3-document-flow.mjs', 'parte3-files-zoom.mjs', 'parte3-routes.mjs', 'parte3-test_messaging_browser.mjs'],
}

def run(task, env):
    from parte3.receipts import sha256, write_receipt
    from parte3.durable import preserve_artifact
    import parte3_verify as proof
    private = Path(env.get('AXION_UI_LAB', '')).resolve()
    statefile = private / 'state.json'
    if not env.get('AXION_UI_LAB') or not statefile.is_file():
        raise RuntimeError('AXION_UI_LAB must identify a running owned lab; run scripts/parte3_web_lab.py first')
    state = json.loads(statefile.read_text())
    if state.get('scope') != 'candidate-web':
        raise RuntimeError('Wrong browser lab scope')
    for kind, binary in state['binaries'].items():
        if sha256(Path(binary['path'])) != binary['sha256']:
            raise RuntimeError('Lab binary is stale for ' + kind + '; preserve old proof and launch a current lab')
        command = Path('/proc', str(state[kind + '_pid']), 'cmdline').read_text()
        if binary['path'] not in command:
            raise RuntimeError('Owned process mismatch')
    for relative, digest in json.loads((private / 'assets.json').read_text()).items():
        if sha256(ROOT / relative) != digest:
            raise RuntimeError('Lab assets changed after launch: ' + relative)
    failures, receipts = [], []
    for script in TASKS[task]:
        log = private / f'{task}-{script}-{time.time_ns()}.log'
        command = ['node', str(ROOT / 'tests/e2e' / script), str(private)]
        source = proof.source_snapshot()
        with log.open('x') as output:
            process = subprocess.run(command, cwd=ROOT, env=env, stdout=output, stderr=subprocess.STDOUT)
        messages = []
        for line in log.read_text().splitlines():
            try:
                item = json.loads(line)
                if isinstance(item, dict) and 'receipt' in item:
                    messages.append(item)
                elif isinstance(item, dict) and 'records' in item and 'expected' in item:
                    messages.append({'receipt': str(Path(item['records']).parent / 'receipt.json')})
            except json.JSONDecodeError:
                pass
        paths = [Path(m['receipt']) for m in messages]
        if process.returncode or not paths:
            failures.append(script)
        for path in paths:
            data = json.loads(path.read_text())
            cases = data.get('cases', [])
            if cases:
                if any(c.get('outcome') != 'passed' for c in cases):
                    failures.append(script)
            elif not (data.get('expected', 0) > 0 and data['expected'] == data.get('observed') and data.get('failed') == 0 and not data.get('missing')):
                failures.append(script)
            receipts.append({'path': str(path), 'sha256': sha256(path)})
        record = write_receipt(proof.EVIDENCE, task + '-browser-' + script, {
            'command': command, 'exit_code': process.returncode, 'source_manifest': source,
            'binary_identity': state['binaries'], 'raw_log': preserve_artifact(log, proof.DURABLE),
            'browser_reports': [{'path': str(p), 'sha256': sha256(p)} for p in paths],
            'status': 'failed' if script in failures else 'passed', 'original_integrity': proof.check_originals()})
        print(script, 'exit=', process.returncode, 'receipt=', record, flush=True)
        print('\n'.join(log.read_text().splitlines()[-6:]), flush=True)
    final = write_receipt(proof.EVIDENCE, task + '-browser-summary', {
        'status': 'failed' if failures else 'passed', 'failures': sorted(set(failures)), 'reports': receipts,
        'scope': 'local HTTP UI gate only; no remote, image or full 2093-case acceptance'})
    print('UI task summary:', final, flush=True)
    return int(bool(failures))
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
