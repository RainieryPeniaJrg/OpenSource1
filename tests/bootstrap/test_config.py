import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from parte3.config import validate, validate_instance, ConfigError

class ConfigTests(unittest.TestCase):
    def sample(self):
        return dict(schema=1, instance='lab', profile='demo', source='build', web_port=18320,
                    api_port=18321, subnet='172.26.99.0/24', secrets={k:'Correct-Synthetic-Pass9!xyz-LongEnough32' for k in
                    ['database','api','relay','consumer','seed','jwt','rabbit','cookie']})
    def test_valid_config(self):
        self.assertEqual('lab',validate(self.sample())['instance'])
    def test_instance_rejects_traversal_and_shell(self):
        for value in ['../lab','A','x;id','x/y','','x'*33,'-x','lab.foo']:
            with self.subTest(value=value),self.assertRaises(ConfigError): validate_instance(value)
    def test_incomplete_config_fails_closed(self):
        for key in self.sample():
            c=self.sample();del c[key]
            with self.subTest(key=key),self.assertRaises(ConfigError):validate(c)
    def test_weak_password_before_mutation(self):
        for key in self.sample()['secrets']:
            c=self.sample();c['secrets'][key]='weak'
            with self.subTest(key=key),self.assertRaises(ConfigError):validate(c)
    def test_component_secret_policies_and_connection_string_injection_rejected(self):
        for key,value in [('jwt','Aa9!'+('x'*27)),('rabbit','Aa9!'+('x'*19)),('seed','Aa9!'+('x'*97)),('database','Safe-Long-Password9!;Host=foreign'),('api','Safe-Long-Password9!\nInjected')]:
            c=self.sample();c['secrets'][key]=value
            with self.subTest(key=key),self.assertRaises(ConfigError):validate(c)
    def test_invalid_profile_source_ports_and_subnet(self):
        for k,v in [('profile','test'),('source','HEAD'),('web_port',80),('api_port',18320),('subnet','0.0.0.0/0')]:
            c=self.sample();c[k]=v
            with self.subTest(key=k),self.assertRaises(ConfigError):validate(c)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
