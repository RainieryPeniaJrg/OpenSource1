"""R-T18-03 UNIT; fixture receipts/inspect are synthetic, no installs credited."""
import copy,hashlib,json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
from parte3.installation_provenance import verify_reuse
from parte3.config import ConfigError

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class InstallationProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.inputs=['scripts/axion.py','scripts/parte3/config.py','scripts/parte3/runtime.py','scripts/parte3/tailnet.py','scripts/parte3/backup.py','scripts/parte3/release.py','scripts/parte3/installation_provenance.py','scripts/parte3_runtime_campaign.py','scripts/parte3_verify.py','tests/bootstrap/install/test_runtime_install.py','tests/e2e/parte3-local-runtime-smoke.mjs','docker-compose.parte3.yml','deploy/parte3/images.lock.json']
        for p in self.inputs:
            target=self.root/p;target.parent.mkdir(parents=True,exist_ok=True);target.write_text('UNIT input '+p)
        lock=self.root/'deploy/parte3/images.lock.json';lock.write_text(json.dumps({'sourceManifestSha256':'c'*64,'images':{s:{'localImageId':'sha256:'+str(i)*64} for i,s in enumerate(['api','web','worker','bootstrap','gateway'],1)}}))
        self.source=self.root/'execution-source.json';self.snapshot(self.source)
        current=self.root/'.local/parte3/recovery-20261117/receipts/sources-current.json';current.parent.mkdir(parents=True);self.snapshot(current)
        self.raw=self.root/'raw.log';self.raw.write_text('UNIT raw installation result')
        self.manifest={'path':str(self.source),'sha256':sha(self.source)}
        ids={s:v['localImageId'] for s,v in json.loads(lock.read_text())['images'].items()}
        self.binding={'schemaVersion':1,'sourceManifest':self.manifest.copy(),'inputs':{p:sha(self.root/p) for p in self.inputs},'imageIds':ids,'contextSha256':'c'*64,'configurations':[]}
        self.prior={'source_manifest':self.manifest.copy(),'steps':[{'name':'fresh-warm-backup-restore','exit_code':0,'cases':[{'name':'test_'+str(i),'outcome':'Passed'} for i in range(7)],'log':str(self.raw),'sha256':sha(self.raw),'installationBinding':self.binding}]}
    def snapshot(self,path):path.write_text(json.dumps({'files':{p:{'sha256':sha(self.root/p)} for p in self.inputs}}))
    def check(self):return verify_reuse(self.prior,self.root)
    def test_same_execution_epoch_valid(self):self.assertEqual(self.prior['steps'][0],self.check())
    def test_legacy_receipt_without_binding_rejected_despite_current_snapshot(self):
        del self.prior['steps'][0]['installationBinding']
        with self.assertRaises(ConfigError):self.check()
    def test_changed_installer_rejected_despite_new_current_snapshot(self):
        (self.root/'scripts/axion.py').write_text('UNIT changed')
        self.snapshot(self.root/'.local/parte3/recovery-20261117/receipts/sources-current.json')
        with self.assertRaises(ConfigError):self.check()
    def test_foreign_source_manifest_rejected(self):
        other=self.root/'foreign.json';self.snapshot(other)
        self.binding['sourceManifest']={'path':str(other),'sha256':sha(other)}
        with self.assertRaises(ConfigError):self.check()
    def test_absent_source_manifest_rejected(self):
        self.source.unlink()
        with self.assertRaises(ConfigError):self.check()
    def test_corrupt_source_manifest_rejected(self):
        self.source.write_text('{}')
        with self.assertRaises(ConfigError):self.check()
    def test_corrupt_raw_rejected(self):
        self.raw.write_text('corrupted')
        with self.assertRaises(ConfigError):self.check()
    def test_changed_image_id_rejected(self):
        p=self.root/'deploy/parte3/images.lock.json';value=json.loads(p.read_text());value['images']['api']['localImageId']='sha256:'+'e'*64;p.write_text(json.dumps(value))
        with self.assertRaises(ConfigError):self.check()
    def test_config_file_corrupt_rejected(self):
        p=self.root/'private-instance.json';p.write_text('UNIT private config')
        self.binding['configurations']=[{'path':str(p),'sha256':sha(p)}];p.write_text('UNIT drift')
        with self.assertRaises(ConfigError):self.check()

if __name__=='__main__':unittest.main()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
