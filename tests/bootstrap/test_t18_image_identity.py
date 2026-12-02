"""R-T18-02 UNIT: explicitly simulated inspect; never release-tag mutation."""
import copy,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
from parte3 import runtime
from parte3.config import ConfigError
from parte3.release import create_context
import parte3_image_audit as audit

class ImageIdentityTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        (self.root/'src/OpenSource1.Api').mkdir(parents=True)
        (self.root/'src/OpenSource1.Api/unit.txt').write_text('UNIT source, never built')
        manifest=create_context(self.root,self.root/'context.tar')
        self.lock={'schemaVersion':1,'sourceManifestSha256':manifest['sourceManifestSha256'],'releaseId':'p3-'+manifest['sourceManifestSha256'][:16],'publication':{'verified':True,'receipt':'synthetic-publication-metadata-not-real'}}
        self.lock['images']={s:{'localTag':'axionerp-'+('blazor' if s=='web' else s)+':'+self.lock['releaseId'],'localImageId':'sha256:'+str(i)*64,'effectiveReference':'sha256:'+str(i)*64,'repository':'unit.invalid/'+s,'registryDigest':'sha256:'+'f'*64,'publicationReceipt':'preserve-unit-metadata'} for i,s in enumerate(runtime.IMAGE_SERVICES,1)}
        self.path=self.root/'deploy/parte3/images.lock.json';self.path.parent.mkdir(parents=True);self.path.write_text(json.dumps(self.lock))
        self.data=self.root/'data';(self.data/'unit').mkdir(parents=True)
        self.tag_drift=False;self.missing=False;self.calls=[]
    def inspect(self,args,**kw):
        self.calls.append(args)
        self.assertEqual(['image','inspect'],args[:2],'UNIT must not execute other Docker commands')
        ref=args[2];entry=next((v for v in self.lock['images'].values() if ref in (v['localTag'],v['localImageId'])),None)
        self.assertIsNotNone(entry)
        if self.missing and ref==self.lock['images']['api']['localImageId']:return subprocess.CompletedProcess(args,1,b'',b'absent')
        identity=entry['localImageId']
        if self.tag_drift and ref==self.lock['images']['api']['localTag']:identity=self.lock['images']['web']['localImageId']
        return subprocess.CompletedProcess(args,0,json.dumps([{'Id':identity}]).encode(),b'')
    def reuse(self):
        with patch.object(runtime,'ROOT',self.root),patch.object(runtime,'docker',side_effect=self.inspect),patch.object(runtime.subprocess,'run',side_effect=AssertionError('No build allowed in UNIT')):
            return runtime.images_for({'instance':'unit'},self.data,'build','unit-builder')
    def test_wrong_tag_rejected_without_rewriting_release_lock(self):
        self.tag_drift=True;before=self.path.read_bytes()
        with self.assertRaises(ConfigError):self.reuse()
        self.assertEqual(before,self.path.read_bytes())
    def test_expected_id_absent_fails_closed(self):
        self.missing=True
        with self.assertRaises(ConfigError):self.reuse()
    def test_valid_cache_returns_exact_ids_preserves_publication_metadata(self):
        before=copy.deepcopy(self.lock);refs=self.reuse()
        self.assertEqual({s:v['localImageId'] for s,v in before['images'].items()},refs)
        self.assertEqual(before,json.loads(self.path.read_text()))
        self.assertEqual(before,json.loads((self.data/'unit/images.lock.json').read_text()))
    def test_auditor_rejects_tag_drift(self):
        self.tag_drift=True
        with patch.object(runtime,'docker',side_effect=self.inspect):
            with self.assertRaises(ConfigError):audit.final_image_ids(self.lock)
    def test_auditor_rejects_missing_expected_id(self):
        self.missing=True
        with patch.object(runtime,'docker',side_effect=self.inspect):
            with self.assertRaises(ConfigError):audit.final_image_ids(self.lock)
    def test_auditor_valid_cache_selects_same_immutable_ids(self):
        with patch.object(runtime,'docker',side_effect=self.inspect):refs=audit.final_image_ids(self.lock)
        self.assertEqual({s:v['localImageId'] for s,v in self.lock['images'].items()},refs)

if __name__=='__main__':unittest.main()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
