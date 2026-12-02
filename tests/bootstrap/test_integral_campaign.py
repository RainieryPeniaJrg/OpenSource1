"""Campaign boundary tests; doubles replace heavy child tools, not results.

These unit receipts live only in TemporaryDirectory and are NOT integration evidence.
A missing TMPDIR or one shared PG fixture for the entire suite breaks recovery.
"""
import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import parte3_integral as campaign
import parte3_verify as proof


class IntegralCampaignTests(unittest.TestCase):
    def commands(self):
        seen = []
        def child(command, **kw):
            seen.append((command, kw['env']))
            return subprocess.CompletedProcess(command, 0)
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as tmp:
            with patch.object(campaign, 'BASE', Path(tmp)), patch.dict(os.environ, {'AXION_SCRATCH': tmp, 'PATH': '/usr/bin:/bin'}, clear=True), patch.object(proof, 'source_snapshot', return_value={'sha256': 'unit-only'}), patch.object(proof, 'check_originals', return_value={'differences': []}), patch.object(campaign.subprocess, 'run', side_effect=child), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(0, campaign.main())
            return seen, tmp

    def test_every_child_gets_private_tmpdir_when_systemd_drops_environment(self):
        seen, tmp = self.commands()
        self.assertTrue(seen)
        for command, env in seen:
            self.assertEqual(tmp, env.get('TMPDIR'), command)

    def test_campaign_includes_every_install_fixture_and_remaining_real_gates(self):
        seen, _ = self.commands()
        install = [c for c, _ in seen if 'tests/bootstrap/install' in c]
        self.assertEqual(1, len(install))
        self.assertIn('test_*.py', install[0])
        for file in ('tests/integral/test_replay_leases.py', 'tests/integral/test_runtime_provenance.py', 'tests/integral/test_composed_bootstrap.py'):
            self.assertTrue(any(file in c for c, _ in seen), file)

    def test_current_distribution_gate_and_nested_private_temp_environment_are_included(self):
        from parte3_runtime_campaign import bounded
        seen, _ = self.commands()
        self.assertTrue(any(c == ['python3', 'scripts/parte3_verify.py', '--task', 'T15'] for c, _ in seen))
        command = bounded(['python3', 'owned-child'], {'TMPDIR':'/owned/tmp', 'AXION_SCRATCH':'/owned/scratch', 'DOTNET_CLI_HOME':'/owned/dotnet'})
        for entry in ('TMPDIR=/owned/tmp', 'AXION_SCRATCH=/owned/scratch', 'DOTNET_CLI_HOME=/owned/dotnet'):
            self.assertIn(entry, command)

    def test_new_dotnet_uses_isolated_serial_partitions_not_one_shared_pg_lifetime(self):
        seen, _ = self.commands()
        runner = [c for c, _ in seen if 'scripts/parte3_new_dotnet.py' in c]
        self.assertEqual(1, len(runner), seen)
        self.assertFalse(any(c[:2] == ['dotnet', 'test'] and 'tests/OpenSource1.Parte3Tests/OpenSource1.Parte3Tests.csproj' in c for c, _ in seen))


if __name__ == '__main__':
    unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
