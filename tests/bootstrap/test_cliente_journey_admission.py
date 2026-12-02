"""T6 producer controls; filesystem/metadata UNIT, never live browser admission."""
import importlib.util,sys,unittest
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
spec=importlib.util.spec_from_file_location('campaign',ROOT/'scripts/parte3_cliente_campaign.py')
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)

class JourneyAdmissionTests(unittest.TestCase):
    def test_private_artifact_creation_is_exclusive_and_private_under_both_masks(self):
        import os,tempfile
        from parte3.runtime_v2 import _owned
        with tempfile.TemporaryDirectory(dir=os.environ['AXION_SCRATCH']) as d:
            root=Path(d);root.chmod(0o700)
            for mask in (0o022,0o077):
                with self.subTest(mask=mask):
                    old=os.umask(mask)
                    try:
                        target=root/str(mask)
                        try:c.create_private_artifact(target,b'owned support only')
                        except c.ConfigError:self.fail('Private producer must create the own admitted0600 artifact')
                    finally:os.umask(old)
                    self.assertEqual(_owned(target),target);self.assertEqual(target.stat().st_mode&0o777,0o600)
                    with self.assertRaises((c.ConfigError,FileExistsError)):c.create_private_artifact(target,b'replacement')
                    self.assertEqual(target.read_bytes(),b'owned support only')
    def test_native_owned_guard_preserves_public_symlink_and_owner_rejections(self):
        import os,tempfile
        from unittest.mock import patch
        from parte3.runtime_v2 import _owned
        with tempfile.TemporaryDirectory(dir=os.environ['AXION_SCRATCH']) as d:
            root=Path(d);root.chmod(0o700);p=root/'owned';p.write_bytes(b'nonsecret-control');p.chmod(0o600)
            self.assertEqual(_owned(p),p)
            link=root/'link';link.symlink_to(p)
            with self.assertRaises(c.ConfigError):_owned(link)
            p.chmod(0o644)
            with self.assertRaises(c.ConfigError):_owned(p)
            self.assertEqual(p.stat().st_mode&0o777,0o644);p.chmod(0o600)
            # UNIT metadata seam, not a privileged foreign-UID runtime experiment.
            with patch('parte3.runtime_v2.os.getuid',return_value=os.getuid()+1):
                with self.assertRaises(c.ConfigError):_owned(p)
            self.assertEqual(p.read_bytes(),b'nonsecret-control');self.assertTrue(link.is_symlink())
    def test_isolated_expiry_never_accepts_boolean_or_arbitrary_lifetime(self):
        self.assertIsNone(c.expiry_minutes({}));self.assertEqual(c.expiry_minutes({'absoluteExpiryMinutes':1}),1)
        for value in (True,False,0,2,'1',1.0):
            with self.subTest(valueType=type(value).__name__,value=value):
                with self.assertRaises(c.ConfigError):c.expiry_minutes({'absoluteExpiryMinutes':value})
    def test_cookie_export_preserves_case_insensitive_native_security_flags(self):
        import http.cookiejar
        cookie=http.cookiejar.Cookie(version=0,name='owned',value='opaque-test-only',port=None,port_specified=False,domain='localhost.local',domain_specified=False,domain_initial_dot=False,path='/',path_specified=True,secure=True,expires=None,discard=True,comment=None,comment_url=None,rest={'httponly':None,'samesite':'Strict'}) # type: ignore[arg-type] -- native CookieJar valueless attributes really are None
        actual=c.playwright_cookie(cookie)
        self.assertTrue(actual['httpOnly']);self.assertEqual(actual['sameSite'],'Strict');self.assertTrue(actual['secure']);self.assertEqual(actual['domain'],'localhost')
    def test_numeric_terms_preserve_owned_decimal_without_float(self):
        self.assertEqual(c.numeric_terms(Decimal('123456789.0123456789'),Decimal('9.1250')),{'productoPrecioVentaInvariant':'123456789.0123456789','productoExistenciaMinimaInvariant':'9.1250'})
    def test_native_browser_observer_keeps_failure_and_rejects_duplicate_identity(self):
        spec={'id':'native-id','title':'native-name','file':'native.spec.mjs','line':7,'tests':[{'projectName':'','expectedStatus':'passed','results':[{'status':'failed','retry':0}]}]}
        document={'suites':[{'specs':[spec]}]};row=c.native_browser_cases(document)[0]
        self.assertEqual(row['id'],'native-id');self.assertEqual(row['nativeResults'],[{'status':'failed','retry':0}])
        document['suites'][0]['specs'].append(spec)
        with self.assertRaises(c.ConfigError):c.native_browser_cases(document)
    def test_postgrant_policy_rejects_preexisting_birth_owner_volume_and_limits(self):
        import copy
        good={'id':'a'*64,'createdNs':200,'name':'/axion-parte3-tests-'+'b'*32,'labels':{'axion-parte3':'true','axion-parte3.run':'123','axion-parte3.scope':'postgres-tests'},'memory':512*1024*1024,'nanoCpus':1000000000,'pids':128,'tmpfs':{'/var/lib/postgresql/data':'rw,size=384m'},'mounts':[{'Type':'tmpfs'}],'ports':{'5432/tcp':[{'HostIp':'127.0.0.1','HostPort':'12345'}]}}
        self.assertTrue(c.authorize_ephemeral_pg(good,'123',100,set()))
        for reason in ('preexisting','birth','owner','volume','memory','cpu','pids','port'):
            with self.subTest(reason=reason):
                bad=copy.deepcopy(good);prior=set()
                if reason=='preexisting':prior.add(bad['id'])
                elif reason=='birth':bad['createdNs']=99
                elif reason=='owner':bad['labels']['axion-parte3.run']='different'
                elif reason=='volume':bad['mounts'].append({'Type':'volume'})
                elif reason=='memory':bad['memory']=0
                elif reason=='cpu':bad['nanoCpus']=0
                elif reason=='pids':bad['pids']=0
                elif reason=='port':bad['ports']['5432/tcp'][0]['HostIp']='0.0.0.0'
                with self.assertRaises(c.ConfigError):c.authorize_ephemeral_pg(bad,'123',100,prior)
    def test_numeric_terms_reject_negative_nonfinite_and_float(self):
        for price,stock in [(Decimal('-1'),Decimal('2')),(Decimal('1'),Decimal('-1')),(Decimal('NaN'),Decimal('1')),(1.5,Decimal('2'))]:
            with self.subTest(type=type(price).__name__):
                with self.assertRaises(c.ConfigError):c.numeric_terms(price,stock)

    def test_output_rejects_escape_symlink_existing_and_insecure_parent(self):
        import os,tempfile
        with tempfile.TemporaryDirectory(dir=os.environ['AXION_SCRATCH']) as d:
            root=Path(d);root.chmod(0o700);work=root/'work';work.mkdir(mode=0o700);outside=root/'outside';outside.mkdir(mode=0o700)
            link=work/'link';link.symlink_to(outside,target_is_directory=True)
            occupied=work/'occupied';occupied.mkdir(mode=0o700)
            insecure=work/'insecure';insecure.mkdir(mode=0o755);insecure.chmod(0o755)
            for target in [outside/'escape',link/'escape',occupied,insecure/'new']:
                with self.subTest(case=target.name,parent=target.parent.name):
                    with self.assertRaises(c.ConfigError):c.journey_output_path(target,work)
            self.assertEqual(c.journey_output_path(work/'new',work),work/'new')
            self.assertTrue(link.is_symlink());self.assertEqual(insecure.stat().st_mode&0o777,0o755)
    def test_retained_bootstrap_keeps_exact_arguments_without_remove(self):
        config={'instance':'t6-owned','profile':'demo'}
        for mode in ('migrate','seed','verify'):
            command=c.retained_bootstrap_command(config,Path('/owned/data'),mode,'t6-own-'+mode)
            self.assertNotIn('--rm',command);self.assertEqual(command[-3:],['bootstrap',mode,'demo'])
            self.assertIn('/owned/data/t6-owned/compose.json',command);self.assertIn('t6-own-'+mode,command)
    def test_private_json_rejects_symlink_and_public_file_without_repair(self):
        import os,tempfile
        with tempfile.TemporaryDirectory(dir=os.environ['AXION_SCRATCH']) as d:
            root=Path(d);root.chmod(0o700);p=root/'source.json';p.write_text('{}');p.chmod(0o600)
            link=root/'alias';link.symlink_to(p)
            with self.assertRaises(c.ConfigError):c.private_json(link)
            p.chmod(0o644)
            with self.assertRaises(c.ConfigError):c.private_json(p)
            self.assertEqual(p.read_text(),'{}');self.assertEqual(p.stat().st_mode&0o777,0o644)
    def test_foreign_workspace_rejected_before_docker(self):
        import os,tempfile,json
        from unittest.mock import patch
        with tempfile.TemporaryDirectory(dir=os.environ['AXION_SCRATCH']) as d:
            root=Path(d);root.chmod(0o700);p=root/'lab.json';p.write_text(json.dumps({'workspace':str(root),'phase':'journey-input'}));p.chmod(0o600)
            with patch.object(c.runtime,'docker') as docker:
                with self.assertRaises(c.ConfigError):c.validate_journey_input(p)
                docker.assert_not_called()

if __name__=='__main__':unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
