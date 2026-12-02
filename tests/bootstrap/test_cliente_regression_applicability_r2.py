"""Applicability controls: a native pass is not a current-input observation."""
import unittest
from pathlib import Path

from parte3 import cliente_regression_evidence as evidence


class RegressionApplicabilityTests(unittest.TestCase):
    def classify(self, current, observed):
        decide = getattr(evidence, 'compare_inputs', None)
        self.assertIsNotNone(decide, 'the compositor must decide required input applicability')
        return decide({'build.csproj', 'runtime.dll', 'fixture.cs'}, current, observed)

    def test_required_missing_dependency_is_not_equivalent(self):
        files = dict.fromkeys(('build.csproj', 'runtime.dll', 'fixture.cs'), 'old')
        historical = dict(files)
        del historical['runtime.dll']
        self.assertEqual(self.classify(files, historical)['notObserved'], ['runtime.dll'])

    def test_changed_fixture_and_selection_are_not_equivalent(self):
        historical = dict.fromkeys(('build.csproj', 'runtime.dll', 'fixture.cs'), 'old')
        current = dict(historical, **{'fixture.cs': 'new', 'build.csproj': 'new'})
        self.assertEqual(self.classify(current, historical)['changed'], ['build.csproj', 'fixture.cs'])

    def test_irrelevant_change_does_not_invalidate_component(self):
        historical = dict.fromkeys(('build.csproj', 'runtime.dll', 'fixture.cs', 'other.py'), 'old')
        self.assertEqual(self.classify(dict(historical, **{'other.py': 'new'}), historical),
                         {'changed': [], 'notObserved': [], 'equal': ['build.csproj', 'fixture.cs', 'runtime.dll']})
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
