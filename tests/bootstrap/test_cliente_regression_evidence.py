import unittest
from pathlib import Path
from parte3.cliente_regression_evidence import Evidence, identities, require_selection
from parte3.config import ConfigError

class RegressionEvidenceTests(unittest.TestCase):
    def test_selection_is_a_multiset_not_count(self):
        require_selection(['x','y'],['y','x'])
        for bad in (['y','y'], ['x'], ['x','z']):
            with self.subTest(bad=bad),self.assertRaises(ConfigError):require_selection(bad,['x','y'])

    def test_duplicate_native_pair_rejected_but_theory_rows_preserved(self):
        self.assertEqual({('same','a'),('same','b')}, identities([{'id':'same','name':'a'},{'id':'same','name':'b'}]))
        with self.assertRaises(ConfigError):identities([{'id':'same','name':'a'}]*2)

    def test_foreign_evidence_ref_rejected_before_read(self):
        with self.assertRaises(ConfigError):Evidence(Path('/work')).artifact({'path':'/foreign/evidence.json','sha256':'0'*64})
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
