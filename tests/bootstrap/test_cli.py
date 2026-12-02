import os
from pathlib import Path
import socket
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
from parte3.runtime import clean_environment,check_ports,owned_container
from parte3.config import ConfigError

class RuntimePolicyTests(unittest.TestCase):
    def test_environment_ignores_inherited_compose_and_app_overrides(self):
        values={k:'hostile' for k in ['COMPOSE_FILE','COMPOSE_PROFILES','COMPOSE_PROJECT_NAME','COMPOSE_ENV_FILES','ConnectionStrings__DefaultConnection','ASPNETCORE_FORWARDEDHEADERS_ENABLED','DOTNET_FORWARDEDHEADERS_ENABLED']}
        with patch.dict(os.environ,values):
            actual=clean_environment()
        for key in values:self.assertNotIn(key,actual)
    def test_occupied_port_rejected_without_killing_listener(self):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));sock.listen()
            port=sock.getsockname()[1]
            with self.assertRaises(ConfigError):check_ports([port])
            self.assertEqual(port,sock.getsockname()[1])
    def test_foreign_route_overlap_rejected_before_network_creation(self):
        import ipaddress
        from types import SimpleNamespace
        from parte3 import runtime
        with patch.object(runtime,'container_infos',return_value=[]),patch.object(runtime,'network_inventory',return_value=[('route',ipaddress.ip_network('172.16.250.0/24'))]),patch.object(runtime,'docker',return_value=SimpleNamespace(stdout=b'linux/x86_64')):
            with self.assertRaises(ConfigError):runtime.preflight('lab',[],'172.16.250.0/24')
    def test_public_runtime_cannot_be_ready_with_crashed_gateway(self):
        rows=[{'Id':s,'Image':'synthetic-image','Config':{'Labels':{'com.docker.compose.service':s}},'State':{'Status':'running','Health':{'Status':'healthy'}}} for s in ['postgres','api','web','rabbitmq','relay','consumer']]
        rows.append({'Id':'gateway','Image':'synthetic','Config':{'Labels':{'com.docker.compose.service':'gateway'}},'State':{'Status':'restarting'}})
        from parte3 import runtime
        with patch.object(runtime,'container_infos',return_value=rows):
            self.assertEqual('degraded',runtime.status({'instance':'lab','tailnet':{'fqdn':'owned.example'}},Path('.'))['status'])
    def test_stop_requires_project_and_exact_owner_labels(self):
        self.assertFalse(owned_container({'Config':{'Labels':{'com.docker.compose.project':'axion-parte3-lab'}}},'lab'))
        self.assertFalse(owned_container({'Config':{'Labels':{'com.docker.compose.project':'foreign','axion.parte3.owner':'lab'}}},'lab'))
        self.assertTrue(owned_container({'Config':{'Labels':{'com.docker.compose.project':'axion-parte3-lab','axion.parte3.owner':'lab'}}},'lab'))
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
