"""Live owned tag fixture. No release tags moved, image built or binary deployed."""
import copy,json,sys,time,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'scripts'))
from parte3 import runtime
from parte3.config import ConfigError,private_write
from parte3.release import create_context
from parte3.receipts import sha256
import parte3_image_audit as audit

class LiveIdentityFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out=ROOT/'.local/parte3/recovery-20261117'/('t18-owned-image-fixture-'+str(time.time_ns()));cls.out.mkdir(mode=0o700)
        cls.root=cls.out/'source';(cls.root/'src/OpenSource1.Api').mkdir(parents=True);(cls.root/'src/OpenSource1.Api/fixture.txt').write_text('Synthetic source ONLY for live immutable-ID boundary fixture. Never built/deployed.')
        cls.data=cls.out/'data';(cls.data/'owned').mkdir(parents=True)
        manifest=create_context(cls.root,cls.out/'context.tar');cls.lock=copy.deepcopy(json.loads((ROOT/'deploy/parte3/images.lock.json').read_text()))
        cls.lock['sourceManifestSha256']=manifest['sourceManifestSha256'];cls.lock['fixturePublicationMarker']='synthetic fixture metadata, not registry evidence'
        cls.tags=[]
        for service,entry in cls.lock['images'].items():
            entry['localTag']='axion-t18-owned-fixture-'+service+':'+str(time.time_ns());cls.tags.append(entry['localTag'])
            runtime.docker(['tag',entry['localImageId'],entry['localTag']])
        cls.path=cls.root/'deploy/parte3/images.lock.json';cls.path.parent.mkdir(parents=True);private_write(cls.path,json.dumps(cls.lock,indent=2))
        cls.releaseBefore=sha256(ROOT/'deploy/parte3/images.lock.json')
    def reuse(self):
        with patch.object(runtime,'ROOT',self.root):return runtime.images_for({'instance':'owned'},self.data,'build','not-used-owned-fixture')
    def test_01_real_cache_valid_same_ids_and_metadata(self):
        before=self.path.read_bytes();refs=self.reuse();self.assertEqual(before,self.path.read_bytes())
        self.assertEqual({s:e['localImageId'] for s,e in self.lock['images'].items()},refs)
        self.assertEqual(refs,audit.final_image_ids(self.lock))
    def test_02_real_wrong_owned_tag_rejected_no_release_mutation(self):
        tag=self.lock['images']['api']['localTag'];before=self.path.read_bytes();runtime.docker(['tag',self.lock['images']['web']['localImageId'],tag])
        try:
            with self.assertRaises(ConfigError):self.reuse()
            with self.assertRaises(ConfigError):audit.final_image_ids(self.lock)
            self.assertEqual(before,self.path.read_bytes())
        finally:runtime.docker(['tag',self.lock['images']['api']['localImageId'],tag])
    def test_03_real_missing_id_rejected_no_build(self):
        lock=copy.deepcopy(self.lock);lock['images']['api']['localImageId']='sha256:'+'0'*64
        private_write(self.path,json.dumps(lock))
        try:
            with self.assertRaises(ConfigError):self.reuse()
            with self.assertRaises(ConfigError):audit.final_image_ids(lock)
        finally:private_write(self.path,json.dumps(self.lock,indent=2))
    def test_04_release_and_installed_binary_ids_untouched(self):
        self.assertEqual(self.releaseBefore,sha256(ROOT/'deploy/parte3/images.lock.json'))
        for x in runtime.container_infos('tailnet'):
            service=x['Config']['Labels']['com.docker.compose.service'];key={'web':'web','api':'api','relay':'worker','consumer':'worker','gateway':'gateway'}.get(service)
            if key:self.assertEqual(self.lock['images'][key]['localImageId'],x['Image'])
    @classmethod
    def tearDownClass(cls):
        private_write(cls.out/'receipt.json',json.dumps({'scope':'Live OWNED tag/immutable-ID fixture; synthetic source/metadata; no build, install, deploy or release tag mutation','releaseLockUnchanged':sha256(ROOT/'deploy/parte3/images.lock.json')==cls.releaseBefore,'imageIds':{s:e['localImageId'] for s,e in cls.lock['images'].items()},'ownedTagsRetained':cls.tags},indent=2))
        print(json.dumps({'receipt':str(cls.out/'receipt.json')}),flush=True)

if __name__=='__main__':unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
