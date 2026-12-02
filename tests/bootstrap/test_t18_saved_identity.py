"""UNIT synthetic archive fixtures through the actual audit consumer; no live Docker."""
import hashlib,io,json,os,sys,tarfile,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import parte3_image_audit as audit
from parte3.config import ConfigError
from parte3_runtime_campaign import bounded

class SavedIdentityTests(unittest.TestCase):
    def fixture(self,mode):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name);(root/'.local/parte3/recovery-20261117').mkdir(parents=True)
        (root/'deploy/parte3').mkdir(parents=True)
        (root/'deploy/parte3/images.lock.json').write_text(json.dumps({'releaseId':'UNIT','sourceManifestSha256':'unit'}))
        config=b'{"architecture":"amd64","rootfs":{"type":"layers","diff_ids":[]}}'
        digest=lambda b:'sha256:'+hashlib.sha256(b).hexdigest()
        c=digest(config);blobs={'blobs/sha256/'+c[7:]:config}
        manifest=json.dumps({'schemaVersion':2,'mediaType':'application/vnd.oci.image.manifest.v1+json','config':{'digest':c,'size':len(config)},'layers':[]}).encode();m=digest(manifest)
        blobs['blobs/sha256/'+m[7:]]=manifest
        selected=c if mode=='legacy' else m
        index={'schemaVersion':2,'manifests':[{'digest':m,'size':len(manifest),'mediaType':'application/vnd.oci.image.manifest.v1+json'}]}
        docker_manifest=[{'Config':'blobs/sha256/'+c[7:],'Layers':[],'RepoTags':None}]
        if mode=='wrong-selection':selected='sha256:'+'0'*64
        if mode=='corrupt-config':blobs['blobs/sha256/'+c[7:]]=b'corrupt bytes'
        if mode=='corrupt-manifest':blobs['blobs/sha256/'+m[7:]]=manifest+b' '
        if mode=='wrong-config-link':docker_manifest[0]['Config']='blobs/sha256/'+'1'*64;blobs[docker_manifest[0]['Config']]=b'foreign config'
        blobs['manifest.json']=json.dumps(docker_manifest).encode()
        if mode!='legacy':blobs['index.json']=json.dumps(index).encode()
        def archive(path,entries):
            with tarfile.open(path,'w') as t:
                for name,value in entries.items():
                    info=tarfile.TarInfo(name);info.size=len(value);t.addfile(info,io.BytesIO(value))
        def docker(args,**kw):
            from subprocess import CompletedProcess
            data=b''
            if args[:2]==['image','inspect']:data=json.dumps([{'Id':selected}]).encode()
            if args[:2]==['image','save']:archive(Path(args[3]),blobs)
            if args[0]=='create':data=b'unit-owned-container'
            if args[0]=='export':archive(Path(args[2]),{})
            if args[0]=='inspect':data=json.dumps([{'Config':{'Labels':{'axion.parte3.scope':'image-audit'}}}]).encode()
            return CompletedProcess(args,0,data,b'')
        def context(root,path):archive(path,{});return {'sourceManifestSha256':'unit'}
        with patch.object(audit.runtime,'ROOT',root),patch.object(audit,'load',return_value={}),patch.object(audit,'private_needles',return_value=[b'SYNTHETIC_CANARY']),patch.object(audit,'create_context',side_effect=context),patch.object(audit,'final_image_ids',return_value={'api':selected}),patch.object(audit.runtime,'docker',side_effect=docker),patch.object(audit.subprocess,'run') as stage:
            stage.return_value.returncode=0
            return audit.run('unit','unit-builder')
    def test_oci_manifest_identity_is_bound_to_its_config(self):self.assertEqual(0,self.fixture('oci'))
    def test_legacy_config_identity_remains_supported(self):self.assertEqual(0,self.fixture('legacy'))
    def test_absent_selected_oci_descriptor_rejected(self):
        with self.assertRaises(ConfigError):self.fixture('wrong-selection')
    def test_config_blob_corruption_rejected(self):
        with self.assertRaises(ConfigError):self.fixture('corrupt-config')
    def test_manifest_blob_corruption_rejected(self):
        with self.assertRaises(ConfigError):self.fixture('corrupt-manifest')
    def test_unrelated_docker_config_pointer_rejected(self):
        with self.assertRaises(ConfigError):self.fixture('wrong-config-link')

class DemoInputBoundaryTests(unittest.TestCase):
    def test_private_input_path_forwarded_by_bounded_child(self):
        p='/private/SYNTHETIC-demo-input-file'
        self.assertIn('AXION_DEMO_PASSWORD_FILE='+p,bounded(['python3','-m','unittest'],{'AXION_DEMO_PASSWORD_FILE':p}))

if __name__=='__main__':unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
