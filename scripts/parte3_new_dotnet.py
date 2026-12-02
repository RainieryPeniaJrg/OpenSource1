"""Execute every discovered Parte3 xUnit class serially with a fresh fixture.

The ephemeral PostgreSQL lifetime is bounded to a class; no original test is edited.
Raw build/discovery/TRX/log files remain private and durable, including failures.
"""
from collections import Counter
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
from parte3.receipts import read_trx, reconcile_discovery, validate_execution
import parte3_verify as proof

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / '.local/parte3/recovery-20261117'


def main():
    os.umask(0o077)
    out = BASE / ('new-dotnet-partitions-' + str(time.time_ns()))
    out.mkdir(mode=0o700)
    env = dict(os.environ, DOTNET_PROCESSOR_COUNT='2', DOTNET_GCHeapHardLimit='0x20000000', MSBUILDDISABLENODEREUSE='1')
    scratch = Path(env['AXION_SCRATCH'])
    scratch.mkdir(parents=True, exist_ok=True)
    env.update(TMPDIR=str(scratch), DOTNET_CLI_HOME=str(scratch / 'dotnet-home'), NUGET_PACKAGES=str(scratch / 'packages'))
    before = proof.source_snapshot()
    records = []
    def run(label, command, timeout=600):
        path = out / (label + '.log')
        with path.open('x') as stream:
            try:
                code = subprocess.run(command, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT, timeout=timeout).returncode
            except subprocess.TimeoutExpired:
                stream.write('\nHARNESS: command exceeded bounded deadline. NOT a passing test.\n')
                code = 124
        record = {'label': label, 'command': command, 'exit_code': code, 'log': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
        records.append(record)
        (out / 'progress.json').write_text(json.dumps({'before': before, 'commands': records}, indent=2))
        print(label + ': exit=' + str(code), flush=True)
        print('\n'.join(path.read_text().splitlines()[-8:]), flush=True)
        return code, path

    with (scratch / 'serial.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        build, _ = run('build', ['dotnet', 'build', 'tests/OpenSource1.Parte3Tests/OpenSource1.Parte3Tests.csproj', '--disable-build-servers', '-m:1', '-p:UseSharedCompilation=false'])
        if build:
            return build
        assembly = ROOT / 'tests/OpenSource1.Parte3Tests/bin/Debug/net10.0/OpenSource1.Parte3Tests.dll'
        discovery, log = run('discovery', ['dotnet', 'vstest', str(assembly), '/ListTests'])
        if discovery:
            return discovery
        groups = {}
        for line in log.read_text().split('\n'):
            name = line.strip()
            if name.startswith('OpenSource1.Parte3Tests.'):
                owner = name.split('(', 1)[0].rsplit('.', 1)[0]
                groups.setdefault(owner, []).append(name)
        if not groups:
            raise RuntimeError('No Parte3 classes discovered; refusing an empty suite')
        (out / 'discovered.json').write_text(json.dumps(groups, indent=2, ensure_ascii=False))
        errors, all_cases = [], []
        for i, (owner, expected) in enumerate(sorted(groups.items()), 1):
            results = out / ('class-' + str(i))
            trx = results / 'new.trx'
            code, _ = run('class-' + str(i), ['dotnet', 'vstest', str(assembly), '/TestCaseFilter:FullyQualifiedName~' + owner + '.', '/Logger:trx;LogFileName=new.trx', '/ResultsDirectory:' + str(results)])
            cases = read_trx(trx) if trx.exists() else []
            differences = validate_execution(code, cases) + reconcile_discovery(expected, cases)
            if differences:
                errors.append({'class': owner, 'errors': differences})
            all_cases.extend(cases)
            print(f'Class {i}/{len(groups)}: {owner}, cases={len(cases)}, errors={len(differences)}', flush=True)
            # A failed partition is retained; never spend minutes repeating a dead
            # shared endpoint. Resume with a fresh execution after fixing cause.
            if differences:
                break
        errors.extend(reconcile_discovery([n for names in groups.values() for n in names], all_cases))
        after = proof.source_snapshot()
        integrity = proof.check_originals()
        if before['sha256'] != after['sha256'] or integrity['differences']:
            errors.append('source/frozen-input drift')
        receipt = {'scope': 'current candidate all new .NET tests; per-class bounded fixtures', 'before': before, 'after': after, 'commands': records, 'assembly_sha256': hashlib.sha256(assembly.read_bytes()).hexdigest(), 'classes': sorted(groups), 'cases': all_cases, 'outcomes': dict(Counter(c['outcome'] for c in all_cases)), 'errors': errors, 'original_integrity': integrity, 'status': 'failed' if errors else 'passed'}
        target = out / 'receipt.json'
        target.write_text(json.dumps(receipt, indent=2, ensure_ascii=False))
        print(json.dumps({'receipt': str(target), 'classes': len(groups), 'outcomes': receipt['outcomes'], 'errors': len(errors)}), flush=True)
        return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
