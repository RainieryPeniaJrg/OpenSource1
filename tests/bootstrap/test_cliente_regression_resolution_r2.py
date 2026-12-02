import unittest
from parte3 import cliente_regression_applicability as app


class RegressionResolutionTests(unittest.TestCase):
    def resolve(self, *args):
        rule = getattr(app, 'resolution_status', None)
        self.assertIsNotNone(rule, 'missing per-case resolution rule')
        return rule(*args)

    def test_unused_candidate_does_not_block_observed_required_input(self):
        self.assertEqual(self.resolve({'used'}, {'used':'a','unused':'x'}, {'used':'a'}, set()),
                         {'status':'RETAINED_APPLICABLE','pending':[]})

    def test_unobserved_material_dependency_is_pending(self):
        self.assertEqual(self.resolve({'used'}, {'used':'a'}, {}, set()),
                         {'status':'MATERIAL_PENDING','pending':['used']})

    def test_focal_execution_overrides_only_its_validated_case(self):
        self.assertEqual(self.resolve({'used'}, {'used':'a'}, {}, {'used'}),
                         {'status':'CURRENT_FOCAL','pending':[]})
        self.assertEqual(self.resolve({'used','other'}, {'used':'a','other':'b'}, {}, {'used'}),
                         {'status':'MATERIAL_PENDING','pending':['other']})
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
