import importlib,json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
from parte3.config import ConfigError
class ClienteIngressV2Tests(unittest.TestCase):
    def mod(self):
        try:return importlib.import_module('parte3.ingress_v2')
        except ModuleNotFoundError:self.fail('v2 ingress absent (availability, not TLS evidence)')
    def test_LocalCertRequiredAndValidated(self):
        m=self.mod()
        with self.assertRaises(ConfigError):m.validate_tls({'tlsCertFile':'/missing','tlsKeyFile':'/missing','tlsCaFile':'/missing'})
    def test_ExactPrefixAndTrustedHttpsPeer(self):
        m=self.mod()
        text=m.gateway_text({'mode':'local-https','webOrigin':'https://localhost:18443/','apiOrigin':'https://localhost:18444/'},True)
        self.assertIn('path /cliente /cliente/*',text);self.assertNotIn('handle_path',text);self.assertNotIn('/cliente*',text)
        self.assertIn('X-Forwarded-Host',text);self.assertIn('X-Forwarded-Prefix',text)
        disabled=m.gateway_text({'mode':'local-https','webOrigin':'https://localhost:18443/','apiOrigin':'https://localhost:18444/'},False)
        self.assertNotIn('cliente:8080',disabled);self.assertIn('404',disabled)
    def test_RealCertificateChainSanKeyDatesAndTrust(self):
        m=self.mod()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);p.chmod(0o700)
            def run(*args):
                result=subprocess.run(['openssl',*args],cwd=p,capture_output=True,timeout=20)
                self.assertEqual(result.returncode,0,'owned certificate fixture generation')
                for q in p.iterdir():
                    if q.is_file():q.chmod(0o600)
            run('req','-x509','-newkey','rsa:2048','-nodes','-keyout','ca.key','-out','ca.pem','-days','2','-addext','keyUsage=critical,keyCertSign,cRLSign','-subj','/CN=T4 test CA')
            run('req','-new','-newkey','rsa:2048','-nodes','-keyout','leaf.key','-out','leaf.csr','-subj','/CN=localhost')
            (p/'ext').write_text('subjectAltName=DNS:localhost,IP:127.0.0.1\nextendedKeyUsage=serverAuth\nbasicConstraints=critical,CA:false\nsubjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid,issuer\n');(p/'ext').chmod(0o600)
            run('x509','-req','-in','leaf.csr','-CA','ca.pem','-CAkey','ca.key','-CAcreateserial','-out','leaf.pem','-days','1','-extfile','ext')
            i={'tlsCertFile':str(p/'leaf.pem'),'tlsKeyFile':str(p/'leaf.key'),'tlsCaFile':str(p/'ca.pem')}
            self.assertIsNotNone(m.validate_tls(i))
            (p/'incomplete-ext').write_text('subjectAltName=DNS:localhost,IP:127.0.0.1\nextendedKeyUsage=serverAuth\n')
            run('x509','-req','-in','leaf.csr','-CA','ca.pem','-CAkey','ca.key','-CAcreateserial','-out','incomplete.pem','-days','1','-extfile','incomplete-ext')
            with self.assertRaises(ConfigError):m.validate_tls({**i,'tlsCertFile':str(p/'incomplete.pem')})
            with self.assertRaises(ConfigError):m.validate_tls({**i,'tlsKeyFile':str(p/'ca.key')})
            (p/'ext').write_text('subjectAltName=DNS:evil.invalid\nextendedKeyUsage=serverAuth\n')
            run('x509','-req','-in','leaf.csr','-CA','ca.pem','-CAkey','ca.key','-CAcreateserial','-out','wrong.pem','-days','1','-extfile','ext')
            with self.assertRaises(ConfigError):m.validate_tls({**i,'tlsCertFile':str(p/'wrong.pem')})
            (p/'ext').write_text('subjectAltName=DNS:localhost,IP:127.0.0.1\nextendedKeyUsage=serverAuth\n')
            run('x509','-req','-in','leaf.csr','-CA','ca.pem','-CAkey','ca.key','-CAcreateserial','-out','expired.pem','-not_before','20000101000000Z','-not_after','20000102000000Z','-extfile','ext')
            with self.assertRaises(ConfigError):m.validate_tls({**i,'tlsCertFile':str(p/'expired.pem')})
            run('req','-x509','-newkey','rsa:2048','-nodes','-keyout','other.key','-out','other.pem','-days','2','-addext','keyUsage=critical,keyCertSign,cRLSign','-subj','/CN=Other test CA')
            with self.assertRaises(ConfigError):m.validate_tls({**i,'tlsCaFile':str(p/'other.pem')})

    def test_GatewayPeerReservedBeforeBackendServicesStart(self):
        from unittest.mock import patch
        from parte3 import config,runtime
        m=self.mod()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);c=config.create(root,'unit','demo','build',18443,18444,'172.31.250.0/24')
            c.update(schema=2,source='local-id',release={'id':'p3c-'+'a'*16,'lockSha256':'b'*64},cliente={'enabled':True,'pathBase':'/cliente'},ingress={'mode':'local-https','webOrigin':'https://localhost:18443/','apiOrigin':'https://localhost:18444/','proxyIp':'172.31.250.2','tlsCertFile':'/own/cert','tlsKeyFile':'/own/key','tlsCaFile':'/own/ca'})
            with patch.object(m,'validate_tls'),patch.object(runtime,'compose'),patch.object(runtime,'network_inventory',return_value=[]),patch.object(runtime,'choose_subnet',return_value='172.31.249.0/24'):
                p=m.render(c,root,{s:'sha256:'+'a'*64 for s in ['api','web','worker','bootstrap','gateway','cliente']})
            effective=json.loads((p/'compose.json').read_text());addresses=[]
            for role,svc in effective['services'].items():
                address=svc.get('networks',{}).get('backend',{}).get('ipv4_address')
                self.assertIsNotNone(address,'automatic allocation can steal the trusted .2: '+role);addresses.append(address)
            self.assertEqual(len(addresses),len(set(addresses)));self.assertEqual(effective['services']['gateway']['networks']['backend']['ipv4_address'],'172.31.250.2')

if __name__=='__main__':unittest.main()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
