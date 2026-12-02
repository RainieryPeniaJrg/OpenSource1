import unittest

from parte3.cliente_regression_callers import API, DB, FACTORY, PG
from parte3.cliente_regression_resolution import api_applicability
from parte3.config import ConfigError


class ApiCaptureApplicabilityTests(unittest.TestCase):
    prefix = 'tests/OpenSource1.Parte3Tests/bin/Debug/net10.0/'
    manifest = prefix+'MvcTestingAppManifest.json'
    loader = prefix+'Microsoft.AspNetCore.Mvc.Testing.dll'
    app = prefix+'OpenSource1.Api.dll'
    test = prefix+'OpenSource1.Parte3Tests.dll'
    installer = 'scripts/parte3/runtime_v2.py'
    observed = {manifest, loader, app, test}
    edges = observed | {API, DB, FACTORY, PG}

    def compare(self, changed=(), runner=(), omit=(), extra=()):
        historical = dict.fromkeys(self.edges | {self.installer}, 'captured')
        return api_applicability(historical, historical | dict.fromkeys(changed, 'different'),
                                 (self.edges-set(omit))|set(extra), self.observed, set(runner))

    def test_retained_capture_separates_installer_from_observed_host(self):
        result = self.compare([self.installer])
        self.assertEqual(result['pending'], [])
        self.assertEqual(result['sourceProvenNonUse'], [self.installer])
        self.assertEqual(set(result['sharedObserved']), self.observed)

    def test_changed_host_fixture_and_runner_attributes_remain_pending(self):
        for path in (API, FACTORY, PG, DB, self.manifest, self.loader, self.app):
            with self.subTest(path=path):
                result = self.compare([path,self.installer])
                self.assertEqual(set(result['pending']), {path,self.installer})
                self.assertEqual(result['sourceProvenNonUse'], [])
        self.assertEqual(self.compare(runner=['vstest.console.dll'])['pending'], ['vstest.console.dll'])

    def test_missing_mandatory_edge_and_consumed_installer_are_not_non_use(self):
        with self.assertRaisesRegex(ConfigError, 'Omitted API capture edge'):
            self.compare(omit=[DB])
        self.assertEqual(self.compare([self.installer],extra=[self.installer])['pending'], [self.installer])
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
#
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
