"""An authenticated readiness probe is not permission to reset existing identities."""
import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
from parte3.config import create,validate,ConfigError
from parte3 import runtime

class VerificationCredentialsTests(unittest.TestCase):
    def test_existing_identity_probe_uses_explicit_private_credentials_not_seed_default(self):
        with tempfile.TemporaryDirectory() as directory:
            c=create(directory,'it-probe','base','build',18080,18081,'10.249.1.0/24');seed=c['secrets']['seed']
            c['verificationCredentials']={'userNameOrEmail':'existing-admin','password':'Legacy#1'};validate(c);requests=[]
            def request(url,*args,**kw):
                if url.endswith('/api/auth/login'):requests.append(json.loads(args[1]));return b'{"accessToken":"synthetic_unit_token"}'
                return b'{"items":[]}'
            with patch.object(runtime,'bootstrap'),patch.object(runtime,'status',return_value={'status':'ready'}),patch('parte3.tailnet.request',side_effect=request):result=runtime.verify(c,Path(directory))
            self.assertEqual([c['verificationCredentials']],requests);self.assertEqual(seed,c['secrets']['seed']);self.assertEqual('verified',result['login']);self.assertNotIn('Legacy#1',json.dumps(result))
    def test_malformed_private_probe_credentials_fail_before_effects(self):
        with tempfile.TemporaryDirectory() as directory:
            c=create(directory,'it-probe','base','build',18080,18081,'10.249.1.0/24')
            for value in ({},{'userNameOrEmail':'admin'},{'userNameOrEmail':'','password':'old'}, {'userNameOrEmail':'admin','password':3},{'userNameOrEmail':'admin','password':'old','unexpected':'x'}):
                with self.subTest(partition=str(value)):
                    with self.assertRaises(ConfigError):validate({**c,'verificationCredentials':value})

if __name__=='__main__':unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
