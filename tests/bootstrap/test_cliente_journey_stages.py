import unittest
from parte3.cliente_journey_stages import catalogue_pair
from parte3.config import ConfigError

class CatalogueStages(unittest.TestCase):
    def test_same_identity_and_exact_totals_required(self):
        case={'id':'native-id','name':'T6_F6_06_EmptyCatalogueBeforeProductSeedAndSeededControl','nativeResults':[{'status':'passed','retry':0}]}
        rows=[{'stage':name,'sqlTotal':i,'apiTotal':i,'command':{'exit':0},'native':[dict(case)]} for i,name in enumerate(('empty','seeded'))]
        self.assertEqual('native-id',catalogue_pair(rows))
        for changes in ({'stage':'empty'},{'apiTotal':0},{'native':[dict(case,id='different')]},{'command':{'exit':1}}):
            with self.subTest(changes=changes),self.assertRaises(ConfigError):catalogue_pair([rows[0],{**rows[1],**changes}])
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
