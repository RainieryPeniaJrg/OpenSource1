"""V2 contracts. Docker doubles are unit boundaries, never runtime receipts."""
import copy,hashlib,importlib,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
from parte3 import runtime,release,config

def module(name):
    try:return importlib.import_module('parte3.'+name)
    except ModuleNotFoundError:return None

def lock6():
    return {'schemaVersion':2,'releaseId':'p3c-'+'a'*16,'platform':'linux/amd64','sourceManifestSha256':'a'*64,'images':{s:{'repository':'example.invalid/'+s,'registryDigest':None,'localImageId':'sha256:'+str(i)*64,'effectiveReference':'sha256:'+str(i)*64} for i,s in enumerate(['api','web','worker','bootstrap','gateway','cliente'],1)}}

class ClienteReleaseV2Tests(unittest.TestCase):
    def resolver(self,lock,enabled=True,registry=False):
        m=module('release_v2')
        # Executable pre-v2 baseline; not an import failure or change to legacy.
        return m.resolve(lock,enabled,registry) if m else runtime.image_references(lock,registry=registry)
    def test_LegacyFiveUnchanged(self):
        self.assertEqual(set(runtime.image_references(lock6())),{'api','web','worker','bootstrap','gateway'})
        self.assertEqual(len(release.PROJECTS),7)
    def test_ExplicitV2OptInAndOptOut(self):
        self.assertEqual(set(self.resolver(lock6())),{'api','web','worker','bootstrap','gateway','cliente'})
        self.assertEqual(set(self.resolver(lock6(),False)),{'api','web','worker','bootstrap','gateway'})
    def test_WrongDigestOrReleaseBindingFailsClosed(self):
        for change in ['release','extra','id','digest','platform']:
            x=lock6()
            if change=='release':x['releaseId']='wrong'
            if change=='extra':x['images']['seventh']=x['images']['cliente']
            if change=='id':x['images']['cliente']['localImageId']='latest'
            if change=='digest':x['images']['cliente']['registryDigest']='sha256:bad'
            if change=='platform':x['platform']='linux/arm64'
            with self.subTest(case=change),self.assertRaises(config.ConfigError):self.resolver(x,False)
    def test_RegistryRequiresAllMetadataButPullsActiveOnly(self):
        x=lock6()
        with self.assertRaises(config.ConfigError):self.resolver(x,False,True)
        for v in x['images'].values():v['registryDigest']='sha256:'+'f'*64;v['effectiveReference']=v['repository']+'@'+v['registryDigest']
        self.assertEqual(len(self.resolver(x,False,True)),5)
    def test_ContextContainsEightProjectsAndExcludesPrivate(self):
        m=module('release_v2');self.assertIsNotNone(m,'v2 context not implemented')
        with tempfile.TemporaryDirectory() as d:
            r=Path(d)/'srcroot';r.mkdir()
            for name in release.PROJECTS|{'OpenSource1.Cliente'}:
                p=r/'src'/name;p.mkdir(parents=True);(p/(name+'.csproj')).write_text('<Project/>');(p/'secret.pem').write_text('excluded');(p/'appsettings.Production.json').write_text('excluded')
            for role in ['api','blazor','worker','bootstrap','gateway','cliente']:(r/('Dockerfile.'+role)).write_text('FROM scratch')
            manifest=m.create_context_v2(r,Path(d)/'context.tar')
            self.assertEqual(len([p for p in manifest['files'] if p.endswith('.csproj')]),8)
            self.assertFalse(any('secret.pem' in p or 'appsettings' in p for p in manifest['files']))
    def test_PartialPullPreservesSelection(self):
        m=module('runtime_v2');self.assertIsNotNone(m,'v2 runtime not implemented')
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=root/'unit';p.mkdir()
            for n in ['instance.json','images.lock.json','selection.json','compose.json']:(p/n).write_text('prior-'+n)
            before={q.name:q.read_bytes() for q in p.iterdir()}
            x=lock6()
            for v in x['images'].values():v['registryDigest']='sha256:'+'f'*64;v['effectiveReference']=v['repository']+'@'+v['registryDigest']
            calls=[];pulls=[]
            def docker(args,**kw):
                calls.append(args)
                if args[0]=='pull':
                    pulls.append(args)
                    if len(pulls)==3:raise config.ConfigError('unit third pull failed')
                if args[:2]==['image','inspect']:
                    role=args[2].split('@')[0].split('/')[-1]
                    return type('Result',(),{'stdout':json.dumps([{'Id':x['images'][role]['localImageId'],'Architecture':'amd64'}]).encode(),'returncode':0})()
                return type('Result',(),{'stdout':b'[]','returncode':0})()
            with patch.object(runtime,'docker',docker),self.assertRaises(config.ConfigError):m.prepare_images(x,True,'registry')
            self.assertEqual({q.name:q.read_bytes() for q in p.iterdir()},before)
            self.assertEqual(len(pulls),3)
            self.assertFalse(any(a[0] in ('build','tag','compose') for a in calls))
    def test_ConfigNoImplicitSchemaMigration(self):
        m=module('config_v2');self.assertIsNotNone(m)
        with self.assertRaises(config.ConfigError):m.validate_v2({'schema':1})
    def test_ChangedInputRejectsOldBinding(self):
        m=module('installation_provenance_v2');self.assertIsNotNone(m)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'input').write_text('a')
            with patch.object(m,'input_paths_v2',return_value=['input']):
                manifest=root/'source.json';manifest.write_text(json.dumps({'files':{'input':{'sha256':hashlib.sha256(b'a').hexdigest()}}}))
                source={'path':str(manifest),'sha256':hashlib.sha256(manifest.read_bytes()).hexdigest()}
                selection={'releaseId':lock6()['releaseId'],'lockSha256':'b'*64,'enabled':True,'imageIds':{k:v['localImageId'] for k,v in lock6()['images'].items()},'configSha256':'c'*64,'activationSha256':'d'*64}
                selection['activeRoles']=['api','web','worker','bootstrap','gateway','cliente']
                binding=m.capture_binding_v2(source,root,selection);self.assertEqual(m.verify_reuse_v2(binding,root,selection),binding)
                (root/'input').write_text('b')
                with self.assertRaises(config.ConfigError):m.verify_reuse_v2(binding,root,selection)
                binding['schemaVersion']=1
                with self.assertRaises(config.ConfigError):m.verify_reuse_v2(binding,root,selection)

    def test_LegacyDispatchDoesNotSelectV2(self):
        import axion,contextlib,io
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);c=config.create(root,'legacy','base','build',18881,18882,'172.31.250.0/24')
            before=(root/'legacy/instance.json').read_bytes()
            with patch.object(runtime,'up',return_value={'status':'unit-only'}) as old,contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(axion.main(['up','--instance','legacy','--data-dir',str(root)]),0)
            self.assertEqual(old.call_args.args[2],'build');self.assertEqual((root/'legacy/instance.json').read_bytes(),before)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(axion.main(['up','--instance','legacy','--data-dir',str(root),'--cliente','enabled']),2)
            self.assertEqual((root/'legacy/instance.json').read_bytes(),before)
    def test_UpgradeRejectsUnverifiedBackupBeforeImageOrRuntimeMutation(self):
        m=module('runtime_v2');self.assertIsNotNone(m)
        with tempfile.TemporaryDirectory() as d,patch.object(runtime,'docker',side_effect=AssertionError('no Docker before backup')):
            with self.assertRaises(config.ConfigError):m.upgrade({'instance':'unit'},Path(d),Path(d)/'missing-lock',True,Path(d)/'missing-receipt')
    def test_ConfigV2RequiresActivationAndPreservesSecrets(self):
        m=module('config_v2');self.assertIsNotNone(m)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);legacy=config.create(root,'unit','demo','build',18443,18444,'172.31.250.0/24')
            c={**legacy,'schema':2,'source':'local-id','release':{'id':lock6()['releaseId'],'lockSha256':'b'*64},'cliente':{'enabled':False,'pathBase':'/cliente'},'ingress':{'mode':'local-https','webOrigin':'https://localhost:18443/','apiOrigin':'https://localhost:18444/','proxyIp':'172.31.250.2','tlsCertFile':'/own/cert','tlsKeyFile':'/own/key','tlsCaFile':'/own/ca'}}
            self.assertEqual(m.validate_v2(c)['secrets'],legacy['secrets'])
            for change in ['activation','source','proxy','origin','path']:
                wrong=copy.deepcopy(c)
                if change=='activation':wrong['cliente'].pop('enabled')
                if change=='source':wrong['source']='build'
                if change=='proxy':wrong['ingress']['proxyIp']='172.31.250.3'
                if change=='origin':wrong['ingress']['webOrigin']='https://localhost:18443/cliente/'
                if change=='path':wrong['cliente']['pathBase']='/clientes'
                with self.subTest(case=change),self.assertRaises(config.ConfigError):m.validate_v2(wrong)

    def test_UpgradeExplicitTransportChangeIsNotNoop(self):
        from parte3 import runtime_v2 as m
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);old=config.create(root,'unit','demo','registry',18443,18444,'172.31.250.0/24')
            old.update(schema=2,release={'id':lock6()['releaseId'],'lockSha256':hashlib.sha256(json.dumps(lock6()).encode()).hexdigest()},cliente={'enabled':True,'pathBase':'/cliente'},ingress={'mode':'local-https','webOrigin':'https://localhost:18443/','apiOrigin':'https://localhost:18444/','proxyIp':'172.31.250.2','tlsCertFile':'/own/cert','tlsKeyFile':'/own/key','tlsCaFile':'/own/ca'})
            (root/'unit/instance.json').write_text(json.dumps(old));selected=root/'release.json';selected.write_text(json.dumps(lock6()))
            supplied={**old,'source':'local-id'}
            with patch.object(m,'validate_backup'),patch.object(m,'preflight'),patch.object(m,'prepare_images',return_value={}),patch.object(m,'_transition',return_value={'transitioned':True}),patch.object(m,'verify',return_value={'verified':True}):
                self.assertEqual(m.upgrade(supplied,root,selected,True,root/'receipt'),{'transitioned':True})

if __name__=='__main__':unittest.main()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
