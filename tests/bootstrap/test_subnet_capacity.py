"""Subnet capacity must not require deleting retained labs or changing global Docker pools."""
import ipaddress,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
from parte3 import runtime
from parte3.config import ConfigError

class SubnetCapacityTests(unittest.TestCase):
    def test_retained_first_pool_uses_another_free_private_24(self):
        occupied=[('retained',ipaddress.ip_network(f'172.16.{i}.0/24')) for i in range(231,256)]
        with patch.object(runtime,'network_inventory',return_value=occupied):
            chosen=ipaddress.ip_network(runtime.choose_subnet('it-capacity'))
        self.assertTrue(chosen.is_private);self.assertEqual(24,chosen.prefixlen)
        self.assertFalse(any(chosen.overlaps(net) for _,net in occupied))
    def test_second_pool_excludes_actual_routes_and_explicit_reservations(self):
        occupied=[('retained',ipaddress.ip_network('172.16.0.0/12')),('route',ipaddress.ip_network('10.240.0.0/16'))]
        with patch.object(runtime,'network_inventory',return_value=occupied):
            chosen=ipaddress.ip_network(runtime.choose_subnet('it-capacity',['10.241.0.0/16']))
        self.assertFalse(any(chosen.overlaps(net) for _,net in occupied));self.assertFalse(chosen.overlaps(ipaddress.ip_network('10.241.0.0/16')))
    def test_all_private_candidate_pools_occupied_fails_closed(self):
        with patch.object(runtime,'network_inventory',return_value=[('route',ipaddress.ip_network('0.0.0.0/0'))]):
            with self.assertRaises(ConfigError):runtime.choose_subnet('it-capacity')

if __name__=='__main__':unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
