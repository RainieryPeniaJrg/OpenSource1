import copy,json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
from parte3.config import ConfigError
from parte3.tailnet import validate_tailnet

class TailnetConfigTests(unittest.TestCase):
    def sample(self):
        return dict(container='synthetic-container',node_id='synthetic-node',fqdn='erp.example.ts.net',tail_ip='100.80.1.1',proxy_ip='172.16.230.10',network='owned',state_volume='owned-new-state')
    def test_rejects_missing_and_shared_identity(self):
        for key in self.sample():
            c=self.sample();del c[key]
            with self.subTest(key=key),self.assertRaises(ConfigError):validate_tailnet(c)
        c=self.sample();c['fqdn']='laptop.example.ts.net'
        with self.assertRaises(ConfigError):validate_tailnet(c)
    def test_rejects_gateway_as_proxy(self):
        c=self.sample();c['proxy_ip']='172.16.230.1'
        with self.assertRaises(ConfigError):validate_tailnet(c)
    def test_rejects_malformed_fqdn_and_address_before_render(self):
        for field,value in [('fqdn','erp\nmalformed.ts.net'),('fqdn','.ts.net'),('proxy_ip','not-an-ip'),('tail_ip','not-an-ip')]:
            c=self.sample();c[field]=value
            with self.subTest(field=field,value=value),self.assertRaises(ConfigError):validate_tailnet(c)
    def test_exact_owned_peer_and_persistent_identity_accepted(self):
        self.assertEqual('synthetic-node',validate_tailnet(self.sample())['node_id'])
    def test_serve_template_only_loopback_two_ports(self):
        template=Path(__file__).resolve().parents[2]/'deploy/parte3/tailscale-serve.json.template'
        config=json.loads(template.read_text())
        self.assertEqual({'443','8443'},set(config['TCP']))
        targets={handler['Handlers']['/']['Proxy'] for handler in config['Web'].values()}
        self.assertEqual({'http://127.0.0.1:18080','http://127.0.0.1:18081'},targets)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
