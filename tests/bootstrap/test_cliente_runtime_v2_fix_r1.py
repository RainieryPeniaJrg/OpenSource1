"""R1/R2/R3 regressions. Boundary interceptions are UNIT, never readiness.

Backup controls use real legacy producer/cipher with substituted DB output:
CONTRACT FIXTURES, not genuine backups/restore receipts. No operative inputs.
"""
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import axion
from parte3 import backup,config_v2,ingress_v2,runtime,runtime_v2,release_v2
from parte3.config import ConfigError,private_write


def lock_fixture():
    return {'schemaVersion':2,'releaseId':'p3c-'+'a'*16,'sourceManifestSha256':'a'*64,'platform':'linux/amd64','images':{role:{'repository':'fixture.invalid/'+role,'registryDigest':None,'localImageId':'sha256:'+str(n)*64,'effectiveReference':'sha256:'+str(n)*64} for n,role in enumerate(release_v2.ROLES,1)}}


def fixture(data,name='fix-unit',enabled=True):
    selected=data/'release.json';runtime.write_json(selected,lock_fixture())
    ingress={'mode':'local-https','webOrigin':'https://localhost:18443/','apiOrigin':'https://localhost:18444/','proxyIp':'172.31.250.2','tlsCertFile':'/own/leaf.pem','tlsKeyFile':'/own/leaf.key','tlsCaFile':'/own/ca.pem'}
    c=config_v2.fresh_config(name,'demo','local-id',18443,18444,'172.31.250.0/24',ingress,selected,enabled)
    c.update(disposable=True,executionRun='unit145')
    return c,selected


def render_unit(c,data):
    # Only read-only Compose config and environmental network/TLS dependencies
    # are replaced here; generated files/selection validation remain real.
    with patch.object(ingress_v2,'validate_tls'),patch.object(runtime,'network_inventory',return_value=[]),patch.object(runtime,'choose_subnet',return_value='172.31.249.0/24'),patch.object(runtime,'compose',return_value=SimpleNamespace(stdout=b'',returncode=0)):
        return ingress_v2.render(c,data,release_v2.resolve(lock_fixture(),c['cliente']['enabled'],False))


def save_installed(c,data):
    root=render_unit(c,data)
    runtime.write_json(root/'instance.json',c);runtime.write_json(root/'images.lock.json',lock_fixture())
    runtime.write_json(root/'selection.json',{'releaseId':c['release']['id'],'lockSha256':c['release']['lockSha256'],'enabled':c['cliente']['enabled'],'roles':list(release_v2.resolve(lock_fixture(),c['cliente']['enabled'],False)),'state':'installed' if c['cliente']['enabled'] else 'disabled'})
    return root


class BoundaryReached(Exception):pass


class PreparationRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.data=Path(self.tmp.name);self.c,self.selected=fixture(self.data)

    def cli(self,action,*extra):
        out=io.StringIO();err=io.StringIO()
        with contextlib.redirect_stdout(out),contextlib.redirect_stderr(err):code=axion.main([action,'--instance',self.c['instance'],'--data-dir',str(self.data),*extra])
        return code,json.loads(out.getvalue() or err.getvalue())

    def test_R1_public_fresh_render_failure_status_and_same_selection_recovery(self):
        # Missing pre-render persistence must fail these assertions on FIXBASE.
        captured=[]
        def fresh(*args):
            captured.append(copy.deepcopy(self.c));return copy.deepcopy(self.c)
        args=['--profile','demo','--source','local-id','--release-lock',str(self.selected),'--cliente','enabled','--local-https-port','18443','--local-api-https-port','18444','--tls-cert-file','/own/leaf.pem','--tls-key-file','/own/leaf.key','--tls-ca-file','/own/ca.pem']
        with patch.object(runtime,'preflight'),patch.object(runtime_v2,'preflight'),patch.object(runtime,'choose_subnet',return_value=self.c['subnet']),patch.object(runtime_v2,'prepare_images',return_value=release_v2.resolve(lock_fixture(),True,False)),patch.object(ingress_v2,'validate_tls'),patch.object(config_v2,'fresh_config',fresh),patch.object(ingress_v2,'render',side_effect=ConfigError('UNIT intentional preparation failure')):
            code,_=self.cli('up',*args)
        self.assertEqual(code,2)
        root=self.data/self.c['instance'];self.assertTrue((root/'transition.json').is_file(),'render failure must retain its private preparation journal')
        j=json.loads((root/'transition.json').read_text());stage=Path(j['stage'])
        self.assertEqual(j['state'],'failed');self.assertEqual(j['phase'],'preparing')
        self.assertTrue(json.loads((stage/'instance.json').read_text())==captured[0],'original private configuration must survive without logging it')
        self.assertTrue((stage/'images.lock.json').read_bytes()==self.selected.read_bytes())
        with patch.object(runtime,'container_infos',return_value=[]):
            code,result=self.cli('status')
        self.assertEqual((code,result['status'],result['ready']),(0,'failed',False))
        seen=[]
        def execute(c,data,stage,journal):
            seen.append(c);self.assertTrue((stage/'compose.json').is_file());return {'status':'UNIT-prepared-only'}
        real_render=ingress_v2.render
        with patch.object(runtime_v2,'preflight'),patch.object(runtime_v2,'prepare_images',return_value=release_v2.resolve(lock_fixture(),True,False)),patch.object(config_v2,'fresh_config',side_effect=AssertionError('Recovery must not regenerate')),patch.object(ingress_v2,'validate_tls'),patch.object(runtime,'network_inventory',return_value=[]),patch.object(runtime,'choose_subnet',return_value='172.31.249.0/24'),patch.object(runtime,'compose',return_value=SimpleNamespace(stdout=b'',returncode=0)),patch.object(runtime_v2,'_execute',execute):
            code,_=self.cli('up')
        self.assertEqual(code,0);self.assertTrue(seen[0]==captured[0])

    def test_R1_compose_config_failure_keeps_preparation_for_api_recovery(self):
        images=release_v2.resolve(lock_fixture(),True,False)
        with patch.object(runtime_v2,'preflight'),patch.object(runtime_v2,'prepare_images',return_value=images),patch.object(ingress_v2,'validate_tls'),patch.object(runtime,'network_inventory',return_value=[]),patch.object(runtime,'choose_subnet',return_value='172.31.249.0/24'),patch.object(runtime,'compose',side_effect=ConfigError('UNIT config-q failure')):
            with self.assertRaises(ConfigError):runtime_v2.install(self.c,self.data,self.selected)
        root=self.data/self.c['instance'];self.assertTrue((root/'transition.json').is_file(),'config-q failure must retain preparation')
        saved=config_v2.load_v2(self.data,self.c['instance']);self.assertTrue(saved==self.c)
        with patch.object(runtime_v2,'preflight'),patch.object(runtime_v2,'prepare_images',return_value=images),patch.object(ingress_v2,'validate_tls'),patch.object(runtime,'network_inventory',return_value=[]),patch.object(runtime,'choose_subnet',return_value='172.31.249.0/24'),patch.object(runtime,'compose',return_value=SimpleNamespace(stdout=b'',returncode=0)),patch.object(runtime_v2,'_execute',side_effect=BoundaryReached):
            with self.assertRaises(BoundaryReached):runtime_v2.up(saved,self.data)
        self.assertEqual(json.loads((root/'transition.json').read_text())['phase'],'executing')

    def test_R1_post_start_failure_is_not_rerendered_on_recovery(self):
        images=release_v2.resolve(lock_fixture(),True,False)
        real_render=ingress_v2.render
        calls=[]
        def boundary(c,data,args,**kw):
            if 'config' in args:return SimpleNamespace(stdout=b'',returncode=0)
            calls.append(args);raise ConfigError('UNIT first runtime mutation fails')
        with patch.object(runtime_v2,'preflight'),patch.object(runtime_v2,'prepare_images',return_value=images),patch.object(ingress_v2,'validate_tls'),patch.object(runtime,'network_inventory',return_value=[]),patch.object(runtime,'choose_subnet',return_value='172.31.249.0/24'),patch.object(runtime,'container_infos',return_value=[]),patch.object(runtime,'compose',boundary):
            with self.assertRaises(ConfigError):runtime_v2.install(self.c,self.data,self.selected)
        j=json.loads((self.data/self.c['instance']/'transition.json').read_text());self.assertEqual(j['state'],'failed');self.assertTrue(calls)
        with patch.object(runtime_v2,'preflight'),patch.object(runtime_v2,'prepare_images',return_value=images),patch.object(ingress_v2,'render',side_effect=AssertionError('executing must not rerender')),patch.object(runtime_v2,'_execute',side_effect=BoundaryReached):
            with self.assertRaises(BoundaryReached):runtime_v2.up(config_v2.load_v2(self.data,self.c['instance']),self.data)

    def test_R1_preparing_state_loads_original_owned_target(self):
        with patch.object(runtime_v2,'preflight'),patch.object(runtime_v2,'prepare_images',return_value=release_v2.resolve(lock_fixture(),True,False)),patch.object(ingress_v2,'render',side_effect=ConfigError('UNIT preparation injection')):
            with self.assertRaises(ConfigError):runtime_v2.install(self.c,self.data,self.selected)
        root=self.data/self.c['instance'];j=json.loads((root/'transition.json').read_text());j['state']='preparing';runtime.write_json(root/'transition.json',j)
        self.assertTrue(config_v2.load_v2(self.data,self.c['instance'])==self.c)
        with patch.object(runtime,'container_infos',return_value=[]):self.assertEqual(self.cli('status')[1]['status'],'preparing')
        Path(j['stage'],'instance.json').chmod(0o644)
        with self.assertRaises(ConfigError):config_v2.load_v2(self.data,self.c['instance'])

    def test_R1_partial_directory_status_never_claims_not_installed(self):
        (self.data/self.c['instance']).mkdir(mode=0o700)
        code,result=self.cli('status');self.assertEqual((code,result['status']),(0,'partial'))


class BackupContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.data=Path(self.tmp.name);self.c,self.selected=fixture(self.data)
        self.root=save_installed(self.c,self.data)
        # Actual approved producer. DB/Compose substitution is explicit UNIT.
        def docker(args,**kw):return SimpleNamespace(stdout=b'PGDMP'+b'CONTRACT-FIXTURE-NOT-A-DATABASE'*4,returncode=0)
        with patch.object(runtime,'container_infos',return_value=[]),patch.object(runtime,'compose',return_value=SimpleNamespace(stdout=b'unit-postgres',returncode=0)),patch.object(runtime,'docker',docker):self.receipt=backup.backup(self.c,self.data)
        self.receipt_path=Path(self.receipt['archive']).parent/'receipt.json'
        self.work=self.data/'contract-payload';self.work.mkdir(mode=0o700)
        plain=self.data/'fixture.tar';backup.run_cipher(['-d','-pass','file:'+self.receipt['keyFile'],'-in',self.receipt['archive'],'-out',str(plain)])
        with tarfile.open(plain) as t:t.extractall(self.work,filter='data')
        plain.unlink()

    def repack(self,change=None,extra=None):
        m=json.loads((self.work/'manifest.json').read_text())
        if change:change(m)
        runtime.write_json(self.work/'manifest.json',m)
        plain=self.data/'changed.tar'
        with tarfile.open(plain,'w') as t:
            for p in self.work.rglob('*'):t.add(p,arcname=str(p.relative_to(self.work)),recursive=False)
            if extra:
                data=(self.work/extra).read_bytes() if (self.work/extra).is_file() else b'x'
                info=tarfile.TarInfo(extra);info.size=len(data);t.addfile(info,io.BytesIO(data))
        archive=Path(self.receipt['archive']);backup.run_cipher(['-salt','-pass','file:'+self.receipt['keyFile'],'-in',str(plain),'-out',str(archive)]);archive.chmod(0o600);plain.unlink()
        self.receipt['sha256']=hashlib.sha256(archive.read_bytes()).hexdigest();runtime.write_json(self.receipt_path,self.receipt)

    def rejects(self):
        with patch.object(runtime,'docker',side_effect=AssertionError('No Docker before backup validation')):
            with self.assertRaises(ConfigError):runtime_v2.upgrade(self.c,self.data,self.selected,True,self.receipt_path)

    def test_R2_producer_contract_fixture_accepted_not_a_real_backup(self):
        self.assertTrue(runtime_v2.validate_backup(self.c,self.data,self.receipt_path))

    def test_R2_empty_manifest_inventory_rejected(self):
        self.repack(lambda m:m.update(files={}));self.rejects()

    def test_R2_missing_database_dump_rejected(self):
        (self.work/'axion_app.dump').unlink();self.repack(lambda m:m['files'].pop('axion_app.dump'));self.rejects()

    def test_R2_empty_database_dump_rejected(self):
        (self.work/'axion_identity.dump').write_bytes(b'');self.repack(lambda m:m['files'].update({'axion_identity.dump':hashlib.sha256(b'').hexdigest()}));self.rejects()

    def test_R2_manifest_contract_rejected(self):
        self.repack(lambda m:m.update(scope='config-only',platform='linux/arm64',tailnetIdentity='INCLUDED',brokerNodeName='foreign',schemaVersion=99));self.rejects()

    def test_R2_unmanifested_regular_member_rejected(self):
        self.repack(extra='unmanifested');self.rejects()

    def test_R2_duplicate_member_rejected(self):
        self.repack(extra='instance.json');self.rejects()

    def test_R2_unsafe_member_rejected(self):
        self.repack(extra='../escape');self.rejects()

    def test_R2_private_payload_missing_rejected(self):
        (self.work/'private/api.json').unlink();self.repack(lambda m:m['files'].pop('private/api.json'));self.rejects()

    def test_R2_storage_directory_missing_rejected(self):
        (self.work/'storage/uploads').rmdir();self.repack();self.rejects()

    def test_R2_wrong_instance_config_rejected(self):
        wrong=copy.deepcopy(self.c);wrong['instance']='wrong-instance';runtime.write_json(self.work/'instance.json',wrong)
        self.repack(lambda m:m['files'].update({'instance.json':hashlib.sha256((self.work/'instance.json').read_bytes()).hexdigest()}));self.rejects()

    def test_R2_wrong_config_same_instance_rejected(self):
        wrong=copy.deepcopy(self.c);wrong['source']='registry';runtime.write_json(self.work/'instance.json',wrong)
        self.repack(lambda m:m['files'].update({'instance.json':hashlib.sha256((self.work/'instance.json').read_bytes()).hexdigest()}));self.rejects()

    def test_R2_wrong_lock_rejected(self):
        raw=(self.work/'images.lock.json').read_bytes()+b'\n';(self.work/'images.lock.json').write_bytes(raw)
        self.repack(lambda m:m['files'].update({'images.lock.json':hashlib.sha256(raw).hexdigest()}));self.rejects()

    def test_R2_symlink_member_rejected(self):
        (self.work/'storage/uploads/alias').symlink_to('/foreign/payload');self.repack();self.rejects()

    def test_R2_minimal_config_only_archive_rejected(self):
        # Exact shape of the review144 reproduction, genuinely encrypted.
        import shutil
        for p in list(self.work.iterdir()):
            if p.is_dir():shutil.rmtree(p)
            elif p.name not in ('instance.json','images.lock.json','manifest.json'):p.unlink()
        self.repack(lambda m:m.update(files={n:hashlib.sha256((self.work/n).read_bytes()).hexdigest() for n in ('instance.json','images.lock.json')}));self.rejects()

    def test_R2_each_manifest_contract_field_is_enforced(self):
        original=json.loads((self.work/'manifest.json').read_text())
        for field,value in [('schemaVersion',99),('scope','config-only'),('platform','linux/arm64'),('tailnetIdentity','INCLUDED'),('brokerNodeName','foreign')]:
            with self.subTest(field=field):
                runtime.write_json(self.work/'manifest.json',original);self.repack(lambda m:m.update({field:value}));self.rejects()

    def test_R2_checksum_mismatch_rejected(self):
        self.repack(lambda m:m['files'].update({'axion_app.dump':'0'*64}));self.rejects()

    def test_R2_target_flags_do_not_replace_installed_source_binding(self):
        target=copy.deepcopy(self.c);target['source']='registry';target['ingress']['webOrigin']='https://localhost:19443/'
        self.assertTrue(runtime_v2.validate_backup(target,self.data,self.receipt_path))

    def test_R2_receipt_symlink_rejected(self):
        link=self.receipt_path.parent/'alias.json';link.symlink_to(self.receipt_path)
        with self.assertRaises(ConfigError):runtime_v2.validate_backup(self.c,self.data,link)


class ComposeSelectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.data=Path(self.tmp.name);self.c,self.selected=fixture(self.data);self.root=save_installed(self.c,self.data)

    def boundary(self,action='up'):
        # Reaching this boundary is enough for the positive UNIT; no fake ready.
        with patch.object(runtime_v2,'preflight'),patch.object(runtime_v2,'prepare_images',return_value=release_v2.resolve(lock_fixture(),True,False)),patch.object(runtime,'compose',side_effect=BoundaryReached),patch.object(runtime,'container_infos',return_value=[]),patch.object(ingress_v2,'validate_tls'),patch.object(runtime,'network_inventory',return_value=[]),patch.object(runtime,'choose_subnet',return_value='172.31.249.0/24'):
            if action=='up':return runtime_v2.up(self.c,self.data)
            return runtime_v2.set_cliente(self.c,self.data,False)

    def drift(self,change,file='compose.json',action='up'):
        value=json.loads((self.root/file).read_text());change(value);runtime.write_json(self.root/file,value)
        before={str(p.relative_to(self.root)):p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        rejected=False
        try:self.boundary(action)
        except ConfigError:rejected=True
        except BoundaryReached:pass
        self.assertTrue(rejected,'Drift must reject before the first mutating Compose boundary')
        self.assertTrue(all((self.root/p).read_bytes()==b for p,b in before.items()),'No silent repair or selection rewrite')

    def test_R3_valid_installed_warm_reaches_boundary(self):
        with self.assertRaises(BoundaryReached):self.boundary()

    def test_R3_wrong_role_image_rejected_before_up(self):
        self.drift(lambda d:d['services']['api'].update(image=lock_fixture()['images']['bootstrap']['localImageId']))

    def test_R3_shared_worker_image_rejected_before_up(self):
        self.drift(lambda d:d['services']['consumer'].update(image=lock_fixture()['images']['api']['localImageId']))

    def test_R3_activation_service_set_rejected_before_up(self):
        self.drift(lambda d:d['services'].pop('cliente'))

    def test_R3_selection_activation_rejected_before_up(self):
        self.drift(lambda d:d.update(enabled=False),file='selection.json')

    def test_R3_selection_roles_rejected_before_up(self):
        self.drift(lambda d:d.update(roles=['api']),file='selection.json')

    def test_R3_ownership_label_rejected_before_up(self):
        self.drift(lambda d:d['services']['api']['labels'].update({'axion.parte3.owner':'foreign'}))

    def test_R3_admin_bootstrap_profile_rejected_before_up(self):
        self.drift(lambda d:d['services']['bootstrap'].update(profiles=[]))

    def test_R3_private_mount_foreign_path_rejected_before_up(self):
        self.drift(lambda d:d['services']['api'].update(volumes=['/foreign/api.json:/app/appsettings.Production.json:ro']))

    def test_R3_gateway_route_drift_rejected_without_repair(self):
        p=self.root/'private/Caddyfile';private_write(p,p.read_text().replace('reverse_proxy cliente:8080','reverse_proxy web:8080'))
        with self.assertRaises(ConfigError):self.boundary()

    def test_R3_mounted_private_config_drift_rejected(self):
        p=self.root/'private/api.json';value=json.loads(p.read_text());value['Runtime']['LocalHttps']=False;runtime.write_json(p,value)
        with self.assertRaises(ConfigError):self.boundary()

    def test_R3_failed_executing_stage_rejects_drift_before_recovery(self):
        parent=self.root/'generations/123';stage=render_unit({**self.c,'_instanceRoot':str(self.root)},parent)
        runtime.write_json(stage/'instance.json',self.c);private_write(stage/'images.lock.json',self.selected.read_text())
        private_write(stage/'selection.json',(self.root/'selection.json').read_text())
        runtime.write_json(self.root/'transition.json',{'state':'failed','phase':'executing','stage':str(stage),'targetConfigSha256':hashlib.sha256((stage/'instance.json').read_bytes()).hexdigest(),'targetLockSha256':self.c['release']['lockSha256']})
        value=json.loads((stage/'compose.json').read_text());value['services']['api']['image']=lock_fixture()['images']['bootstrap']['localImageId'];runtime.write_json(stage/'compose.json',value)
        before=(stage/'compose.json').read_bytes()
        with self.assertRaises(ConfigError):self.boundary()
        self.assertTrue((stage/'compose.json').read_bytes()==before)
        self.assertEqual(json.loads((self.root/'transition.json').read_text())['state'],'failed')

    def test_R3_legal_generation_mounts_pass_activation_boundary(self):
        parent=self.root/'generations/123';stage=render_unit({**self.c,'_instanceRoot':str(self.root)},parent)
        # Persisted Compose can legally retain its own earlier generation paths.
        private_write(self.root/'compose.json',(stage/'compose.json').read_text())
        with self.assertRaises(BoundaryReached):self.boundary()

    def test_R3_activation_does_not_copy_installed_drift(self):
        self.drift(lambda d:d['services']['api'].update(image=lock_fixture()['images']['bootstrap']['localImageId']),action='disable')


if __name__=='__main__':unittest.main()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
