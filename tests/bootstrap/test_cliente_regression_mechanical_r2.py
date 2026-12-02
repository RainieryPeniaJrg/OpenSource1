import unittest

from parte3.cliente_regression_resolution import mechanical_projection
from parte3.config import ConfigError


class MechanicalApplicabilityTests(unittest.TestCase):
    fixture = 'tests/OpenSource1.Parte3Tests/TestInfrastructure/Parte3Fixture.cs'
    binary = 'tests/OpenSource1.Parte3Tests/bin/Debug/net10.0/Npgsql.dll'
    script = 'init-postgres.sh'
    tailnet = 'scripts/parte3/runtime_v2.py'
    predecessor = {fixture:'fixture-v1', binary:'copy-v1', script:'script-v1', tailnet:'installer-v1'}
    effective = {fixture,binary,script}

    def project(self, *, current=None, effective=None, runner=(), run='Parte3Init'):
        return mechanical_projection(run,self.predecessor,
            self.predecessor if current is None else current,
            self.effective if effective is None else effective,{self.script},set(runner))

    def test_installer_drift_does_not_supply_or_break_init_coverage(self):
        value=self.project(current={**self.predecessor,self.tailnet:'installer-v2'})
        self.assertEqual(value['covers'],{self.script})
        self.assertEqual(value['applicability']['sourceProvenNonUse'],[self.tailnet])
        self.assertEqual(value['applicability']['pending'],[])

    def test_material_source_binary_script_and_runner_remain_pending(self):
        for edge in (self.fixture,self.binary,self.script):
            with self.subTest(edge=edge):
                value=self.project(current={**self.predecessor,edge:'changed'})
                self.assertIn(edge,value['applicability']['pending'])
                self.assertNotIn(edge,value['covers'])
        value=self.project(runner={'sdk/vstest.console.dll'})
        self.assertEqual(value['applicability']['pending'],['sdk/vstest.console.dll'])
        self.assertEqual(value['covers'],set())

    def test_unknown_or_consumed_installer_drift_is_not_non_use(self):
        value=self.project(current={**self.predecessor,self.tailnet:'v2',self.fixture:'v2'})
        self.assertEqual(value['applicability']['sourceProvenNonUse'],[])
        self.assertIn(self.tailnet,value['applicability']['pending'])
        value=self.project(current={**self.predecessor,self.tailnet:'v2'},effective=self.effective|{self.tailnet})
        self.assertEqual(value['applicability']['pending'],[self.tailnet])

    def test_omitted_observed_edge_or_wrong_role_rejected(self):
        with self.assertRaises(ConfigError):
            self.project(effective={self.fixture,self.binary})
        with self.assertRaises(ConfigError):
            self.project(run='Smoke')
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
#
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
