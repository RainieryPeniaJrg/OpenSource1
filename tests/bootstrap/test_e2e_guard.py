"""Stopped owned API is allowed only for the explicitly attested outage batch."""
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class BrowserLabGuardTests(unittest.TestCase):
    def check(self, *, running=False, phase='api-down', service='api', run='owned', proof=True, host='127.0.0.1'):
        module = ROOT / 'tests/e2e/parte3-lab-guard.cjs'
        data = dict(service=service, phase=phase, run=run, id='a' * 64, url='http://127.0.0.1:49155',
                    lab={'run_id': 'owned', 'api_down': {'id': 'a'*64, 'url': 'http://127.0.0.1:49155'} if proof else None},
                    labels={'axion-parte3.run': 'owned', 'axion-parte3.scope': 'baseline-e2e'},
                    state={'Running': running, 'Status': 'running' if running else 'exited'},
                    ports={'8080/tcp': [{'HostIp': host, 'HostPort': '49155'}]} if running else {},
                    bindings={'8080/tcp': [{'HostIp': host, 'HostPort': ''}]})
        result = subprocess.run(['node', '-e',
            "const g=require(process.argv[1]);process.exit(g.validService(JSON.parse(process.argv[2]))?0:1)",
            str(module), json.dumps(data)], capture_output=True, text=True)
        # Missing modules/errors do not count as the negative assertion.
        self.assertEqual('', result.stderr)
        return result.returncode == 0

    def test_owned_stopped_api_accepts_only_explicit_outage_and_loopback(self):
        self.assertTrue(self.check())
        self.assertTrue(self.check(running=True, phase='main'))
        for changes in [dict(phase='main'), dict(service='web'), dict(run='foreign'),
                        dict(proof=False), dict(host='0.0.0.0')]:
            with self.subTest(changes=changes):
                self.assertFalse(self.check(**changes))
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
