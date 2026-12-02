import unittest

from parte3.cliente_regression_resolution import N1_LOCAL_DELTAS, N1_LOCAL_JOURNEY, n1_local_equivalence


class LocalN1PrerequisiteTests(unittest.TestCase):
    def test_local_journey_projects_only_the_audited_pairs(self):
        source = {p:v[0] for p,v in N1_LOCAL_DELTAS.items()}
        current = {p:v[1] for p,v in N1_LOCAL_DELTAS.items()}
        result = n1_local_equivalence(N1_LOCAL_JOURNEY, True, source, current, set(source))
        self.assertEqual(result['scripts/parte3/runtime_v2.py'], 'LOCAL_BRANCH_EQUIVALENT')
        self.assertEqual(result['scripts/parte3/backup.py'], 'NOT_INVOKED')
        self.assertEqual(len(result), 5)

    def test_changed_request_or_borrowed_journey_cannot_hide_drift(self):
        source = {p:v[0] for p,v in N1_LOCAL_DELTAS.items()}
        current = {p:v[1] for p,v in N1_LOCAL_DELTAS.items()}
        self.assertEqual(n1_local_equivalence('0'*64, True, source, current, set(source)), {})
        self.assertEqual(n1_local_equivalence(N1_LOCAL_JOURNEY, False, source, current, set(source)), {})
        current['scripts/parte3/runtime_v2.py'] = '1'*64
        self.assertEqual(n1_local_equivalence(N1_LOCAL_JOURNEY, True, source, current, set(source)), {})
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
#
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
