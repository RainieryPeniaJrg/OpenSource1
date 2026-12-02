"""Rebuild current candidate; run every frozen Blazor/UI original class serially.
No full 2093-case acceptance is implied. Identity reconciliation uses original-cases.json.
"""
import fcntl
import json
import os
from pathlib import Path
import sys
import parte3_verify as proof


def main():
    os.umask(0o077)
    proof.EVIDENCE.mkdir(parents=True, mode=0o700, exist_ok=True)
    proof.SCRATCH.mkdir(parents=True, exist_ok=True)
    cases = json.loads((proof.WORK / 'original-cases.json').read_text())
    owners = sorted({c['name'].split('(', 1)[0].rsplit('.', 1)[0] for c in cases
                     if c['name'].startswith('OpenSource1.SmokeTests.Blazor.')})
    if not owners:
        raise RuntimeError('No frozen UI cases selected')
    env = dict(os.environ, TMPDIR=str(proof.SCRATCH), DOTNET_CLI_HOME=str(proof.SCRATCH / 'dotnet-home'),
               DOTNET_CLI_TELEMETRY_OPTOUT='1', DOTNET_PROCESSOR_COUNT='2', MSBUILDDISABLENODEREUSE='1',
               NUGET_HTTP_CACHE_PATH=str(proof.SCRATCH / 'nuget-http'), NUGET_PACKAGES=str(proof.SCRATCH / 'packages'))
    with (proof.SCRATCH / 'serial.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if proof.check_originals()['differences']:
            raise RuntimeError('Frozen originals changed')
        print('Original UI owners:', len(owners), flush=True)
        return proof.run_candidate_originals(env, owners)

if __name__ == '__main__':
    sys.exit(main())
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
