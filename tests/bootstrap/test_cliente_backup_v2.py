"""T5 UNIT: real filesystem/cipher; only Docker/DB/TLS boundaries are doubles.

These tests never establish real PostgreSQL, broker, login or restore readiness.
"""
import contextlib,copy,hashlib,io,json,os,sys,tarfile,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
from parte3 import backup_v2,runtime,runtime_v2,backup as legacy
from parte3.config import ConfigError,private_write
from test_cliente_runtime_v2_fix_r1 import fixture,save_installed,axion,ingress_v2,release_v2

class BackupV2UnitTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.data=Path(self.tmp.name);self.c,self.selected=fixture(self.data,name='backup-unit')
        self.root=save_installed(self.c,self.data);self.events=[]
        for name in ('storage/keys/erp.xml','storage/cliente-keys/client.xml','storage/uploads/sentinel'):
            private_write(self.root/name,'synthetic-own-unit-not-a-production-key')
        self.infos=[{'Id':str(n)*64,'Config':{'Labels':{'com.docker.compose.service':s,'com.docker.compose.project':'axion-parte3-'+self.c['instance'],'axion.parte3.owner':self.c['instance']}},'State':{'Running':s!='consumer','Status':'running' if s!='consumer' else 'exited','Pid':100 if s!='consumer' else 0}} for n,s in enumerate(('postgres','api','web','cliente','relay','consumer','gateway','rabbitmq'),1)]
    def compose(self,c,d,args,**kw):
        self.events.append(('compose',list(args)))
        if args[:2]==['ps','-q']:return SimpleNamespace(stdout=b'1'*64,returncode=0)
        return SimpleNamespace(stdout=b'',returncode=0)
    def docker(self,args,**kw):
        self.events.append(('docker',list(args)))
        if args[0] in ('stop','start'):
            for x in self.infos:
                if x['Id'] in args:x['State'].update(Running=args[0]=='start',Status='running' if args[0]=='start' else 'exited',Pid=100 if args[0]=='start' else 0)
        if args[0]=='inspect':
            return SimpleNamespace(stdout=json.dumps(self.infos).encode(),returncode=0)
        return SimpleNamespace(stdout=b'PGDMP'+b'UNIT-DATABASE-DOUBLE'*8,returncode=0)
    def produce(self):
        with patch.object(runtime,'container_infos',return_value=self.infos),patch.object(runtime,'compose',self.compose),patch.object(runtime,'docker',self.docker),patch.object(runtime_v2,'wait_public',return_value=True):return backup_v2.backup(self.c,self.data)
    def unpack(self,r):
        plain=self.data/'inspect.tar';legacy.run_cipher(['-d','-pass','file:'+r['keyFile'],'-in',r['archive'],'-out',str(plain)])
        work=self.data/'unpacked';work.mkdir(mode=0o700)
        with tarfile.open(plain) as t:t.extractall(work,filter='data')
        return work,json.loads((work/'manifest.json').read_text())
    def test_BackupQuiescesClienteAndProtectsPayload(self):
        # Missing v2 producer must fail manifest identity, not import/setup.
        r=self.produce();work,m=self.unpack(r)
        self.assertEqual(m['schemaVersion'],2,'schema2 backup must have its own explicit manifest2 producer')
        self.assertEqual(m['vaultJWT'],'EXCLUDED');self.assertEqual(m['activation'],True)
        self.assertEqual(json.loads((work/'selection.json').read_text())['enabled'],True)
        stopped=[a for kind,a in self.events if kind=='docker' and a[0]=='stop']
        self.assertTrue(any(self.infos[3]['Id'] in a for a in stopped),'cliente writer must quiesce by exact owned ID')
        resumed=[a for kind,a in self.events if kind=='docker' and a[0]=='start']
        self.assertFalse(any(self.infos[5]['Id'] in a for a in resumed),'previously stopped consumer must stay stopped')
        self.assertFalse(r['restoreTested']);self.assertEqual(Path(r['archive']).stat().st_mode&0o777,0o600)
        self.assertEqual(Path(r['keyFile']).stat().st_mode&0o777,0o600)
        self.assertNotIn('vault',m['files'])
    def test_RestoreKeepsActivationAndReads_manifest_is_source_bound(self):
        r=self.produce();work,m=self.unpack(r)
        self.assertEqual(m['schemaVersion'],2,'explicit manifest2 required before restore can preserve activation')
        self.assertEqual(m['source']['instance'],self.c['instance'])
        self.assertEqual(m['source']['configSha256'],hashlib.sha256((self.root/'instance.json').read_bytes()).hexdigest())
        self.assertEqual(m['source']['selectionSha256'],hashlib.sha256((self.root/'selection.json').read_bytes()).hexdigest())
        self.assertTrue(runtime_v2.validate_backup(self.c,self.data,Path(r['archive']).parent/'receipt.json'))

    def test_Manifest2RejectsMalformedForeignIncompleteAndUnsafePayloads(self):
        r=self.produce();work,original=self.unpack(r)
        variants=[('activation',lambda m:m.update(activation=False)),('source-binding',lambda m:m['source'].update(instance='foreign')),('manifest1-masquerade',lambda m:m.update(schemaVersion=1)),('empty-inventory',lambda m:m.update(files={})),('missing-source',lambda m:m.pop('source')),('bad-checksum',lambda m:m['files'].update({'axion_app.dump':'0'*64}))]
        for name,change in variants:
            with self.subTest(case=name):
                m=copy.deepcopy(original);change(m);runtime.write_json(work/'manifest.json',m)
                p=self.data/(name+'.tar')
                with tarfile.open(p,'w') as t:
                    for f in work.rglob('*'):t.add(f,arcname=str(f.relative_to(work)),recursive=False)
                with tarfile.open(p) as t:
                    with self.assertRaises(ConfigError):backup_v2.validate_tar(t)
        runtime.write_json(work/'manifest.json',original)
        (work/'storage/uploads/link').symlink_to('/foreign/file')
        p=self.data/'symlink.tar'
        with tarfile.open(p,'w') as t:
            for f in work.rglob('*'):t.add(f,arcname=str(f.relative_to(work)),recursive=False)
        with tarfile.open(p) as t:
            with self.assertRaises(ConfigError):backup_v2.validate_tar(t)
    def test_BackupSymlinkRejectedBeforeStoppingAnyService(self):
        (self.root/'storage/uploads/link').symlink_to('/foreign/file')
        with patch.object(runtime,'docker',side_effect=AssertionError('no effects before tree validation')):
            with self.assertRaises(ConfigError):backup_v2.backup(self.c,self.data)
    def test_CipherFailurePublishesNoReceiptAndResumesOnlyPriorActiveIds(self):
        with patch.object(runtime,'container_infos',return_value=self.infos),patch.object(runtime,'compose',self.compose),patch.object(runtime,'docker',self.docker),patch.object(runtime_v2,'wait_public',return_value=True),patch.object(legacy,'run_cipher',side_effect=ConfigError('UNIT cipher boundary failure')):
            with self.assertRaises(ConfigError):backup_v2.backup(self.c,self.data)
        self.assertFalse(list((self.root/'backups').rglob('receipt.json')))
        resumed={x for kind,args in self.events if kind=='docker' and args[0]=='start' for x in args[1:]}
        self.assertEqual(resumed,{x['Id'] for x in self.infos if x['State']['Running'] and x['Config']['Labels']['com.docker.compose.service']!='postgres'})
    def test_ExistingTargetAndArchiveSymlinkRejectBeforeDestinationEffects(self):
        r=self.produce();target=self.data/'existing';target.mkdir(mode=0o700)
        with patch.object(runtime,'docker',side_effect=AssertionError('No destination effects')):
            with self.assertRaises(ConfigError):backup_v2.restore(self.c,self.data,Path(r['archive']),'existing',{})
            link=Path(r['archive']).parent/'alias.enc';link.symlink_to(r['archive'])
            with self.assertRaises(ConfigError):backup_v2.restore(self.c,self.data,link,'new-own',{})
        self.assertFalse((self.data/'new-own').exists())
    def test_UpgradeManifest2BindsInstalledSourceNotRequestedTargetFlags(self):
        r=self.produce();target=copy.deepcopy(self.c);target.update(source='registry');target['ingress']['webOrigin']='https://localhost:19443/'
        self.assertTrue(runtime_v2.validate_backup(target,self.data,Path(r['archive']).parent/'receipt.json'))
        changed=json.loads((self.root/'selection.json').read_text());changed['enabled']=False;runtime.write_json(self.root/'selection.json',changed)
        with self.assertRaises(ConfigError):runtime_v2.validate_backup(target,self.data,Path(r['archive']).parent/'receipt.json')

    def test_LegacyUpgradeQuiescesOldDynamicEndpointsBeforeStaticPostgres(self):
        # Both Compose phases and graph readbacks, not a first-up command oracle.
        model=TopologyModel(self.data/'legacy-upgrade');infos=copy.deepcopy(model.infos)
        error=model.run();events=model.events
        first=next(a for kind,a in events if kind=='docker' and a[0]=='stop')
        expected={x['Id'] for x in infos if x['State']['Running']}
        self.assertTrue(expected<=set(first),'legacy upgrade must quiesce all old dynamic network endpoints, not gateway only')
        self.assertIsNone(error,'complete transition must reach strict TLS/auth readback: '+str(error))
        self.assertEqual(model.journal['state'],'installed')
        self.assertTrue(model.public and model.promoted)
        self.assertEqual(model.pg_replacements,1,'prepared PostgreSQL cannot be replaced by later app/gateway up')
        self.assertTrue(model.graph_reads>=3,'preparation, apps and gateway require actual graph readback')

    def test_CampaignRejectsForeignOrIncompleteLabBeforeMutation(self):
        import parte3_cliente_campaign as campaign
        p=self.data/'foreign-lab.json';runtime.write_json(p,{'schemaVersion':2,'owner':'foreign','runId':'foreign','imageIds':{}})
        rejected=False
        try:campaign.validate_lab(p)
        except ConfigError:rejected=True
        self.assertTrue(rejected,'install campaign must reject incomplete/foreign lab before effects')

class TopologyModel:
    """UNIT only: Docker/Compose/TLS/DB doubles; real runtime and private files.

    Model the tagged5.8 network reconciliation and stopped endpoint reservations.
    Mutations caught: resource-label drift, ignored detach/reconnect errors,
    missing readback, second PG replacement, promotion before graph/TLS readiness.
    """
    def __init__(self,data):
        from test_cliente_runtime_v2_fix_r1 import render_unit,lock_fixture
        self.data=data;data.mkdir(parents=True,mode=0o700)
        self.c,self.selected=fixture(data,name='copy-unit');self.root=save_installed(self.c,data)
        self.stage=render_unit({**self.c,'_instanceRoot':str(self.root)},self.root/'generations/123')
        for name in ('instance.json','images.lock.json','selection.json'):
            private_write(self.stage/name,(self.root/name).read_text())
        old=copy.deepcopy(self.c);old.update(schema=1,source='build')
        for k in ('ingress','release','cliente'):old.pop(k)
        runtime.write_json(self.root/'instance.json',old)
        selected=lock_fixture();selected['schemaVersion']=1;selected['images'].pop('cliente')
        runtime.write_json(self.root/'images.lock.json',selected)
        self.project='axion-parte3-copy-unit';self.backend=self.project+'-backend'
        labels={'axion.parte3.owner':'copy-unit'}
        self.shared={'networks':{'backend':{'name':self.backend,'internal':True,'ipam':{'config':[{'subnet':self.c['subnet']}]},'labels':labels},'local':{'name':self.project+'-local','internal':False,'ipam':{'config':[{'subnet':'172.31.249.0/24'}]},'labels':labels}},'volumes':{'postgres':{'name':self.project+'_postgres','labels':labels}}}
        src={'services':{},**self.shared};runtime.write_json(self.root/'compose.json',src)
        self.networks={}
        for k,v in self.shared['networks'].items():
            self.networks[v['name']]={'Name':v['name'],'Id':k+'-stable-id','Driver':'bridge','Internal':v['internal'],'EnableIPv6':False,'Options':{},'IPAM':{'Driver':'default','Config':[{'Subnet':v['ipam']['config'][0]['subnet']}]},'Labels':{**labels,'com.docker.compose.project':self.project,'com.docker.compose.network':k},'Containers':{}}
        self.volume={'Name':self.project+'_postgres','Driver':'local','Mountpoint':'/own/volume','Options':{},'Labels':{**labels,'com.docker.compose.project':self.project,'com.docker.compose.volume':'postgres'}}
        self.infos=[]
        for n,role in enumerate(('postgres','api','web','rabbitmq','relay','consumer'),1):
            ep={'NetworkID':'backend-stable-id','IPAddress':'172.31.250.'+str(n+1),'IPAMConfig':{'IPv4Address':'172.31.250.'+str(n+1)},'Aliases':[role]}
            mounts=[]
            if role=='postgres':mounts=[{'Type':'volume','Name':self.volume['Name'],'Source':'/own/volume','Destination':'/var/lib/postgresql/data','RW':True}]
            if role=='rabbitmq':mounts=[{'Type':'bind','Source':str(self.root/'broker'),'Destination':'/var/lib/rabbitmq','RW':True}]
            self.infos.append({'Id':str(n)*64,'Name':'/'+self.project+'-'+role+'-1','Config':{'Labels':{**labels,'com.docker.compose.project':self.project,'com.docker.compose.service':role}},'State':{'Running':True,'Status':'running','Pid':100},'NetworkSettings':{'Networks':{self.backend:ep}},'Mounts':mounts})
        self.events=[];self.ddl=[];self.pg_replacements=0;self.graph_reads=0
        self.public=False;self.promoted=False;self.failure: str|None=None;self.corrupt_alias=False
        self.journal={'state':'transitioning','phase':'executing','migrate':True,'fresh':False,'legacyUpgrade':True}
    def infos_read(self,*a):
        if any(k=='compose' for k,_ in self.events):self.graph_reads+=1
        return copy.deepcopy(self.infos)
    def docker(self,args,**kw):
        self.events.append(('docker',list(args)))
        result=lambda value:SimpleNamespace(stdout=json.dumps(value).encode(),returncode=0)
        if args[0]=='stop':
            for x in self.infos:
                if x['Id'] in args:x['State'].update(Running=False,Pid=0,Status='exited')
            return result([])
        if args[:2]==['network','inspect']:return result([self.networks[n] for n in args[2:]])
        if args[:2]==['volume','inspect']:return result([self.volume])
        if args[0]=='ps':
            ids=['f'*64] if self.failure=='foreign-writer' else [x['Id'] for x in self.infos if x['Config']['Labels']['com.docker.compose.service']==('postgres' if args[-1].endswith('_postgres') else 'rabbitmq')]
            width=64 if '--no-trunc' in args else 12
            return SimpleNamespace(stdout=('\n'.join(i[:width] for i in ids)).encode(),returncode=0)
        if args[:2] in (['inspect'],['container','inspect']):return result([x for x in self.infos if x['Id'] in args])
        if args[:2]==['network','disconnect']:
            if self.failure=='disconnect':return SimpleNamespace(stdout=b'',returncode=1)
            next(x for x in self.infos if x['Id']==args[-1])['NetworkSettings']['Networks'].pop(args[-2],None)
            return result([])
        if args[:2]==['network','connect']:
            if self.failure=='reconnect':return SimpleNamespace(stdout=b'',returncode=1)
            ip=args[args.index('--ip')+1];aliases=[args[i+1] for i,x in enumerate(args) if x=='--alias']
            next(x for x in self.infos if x['Id']==args[-1])['NetworkSettings']['Networks'][args[-2]]={'NetworkID':'backend-stable-id','IPAddress':'','IPAMConfig':{'IPv4Address':ip},'Aliases':aliases}
            return result([])
        raise AssertionError('Unexpected UNIT Docker effect: '+str(args))
    def compose(self,c,data,args,**kw):
        self.events.append(('compose',list(args)))
        desc=json.loads((self.stage/'compose.json').read_text())
        shared={k:desc[k] for k in ('networks','volumes')}
        roles=[a for a in args if a in desc['services']]
        if shared!=self.shared and roles!=['postgres']:
            raise ConfigError('UNIT tagged5.8 divergent shared resource reconciler rejects detached graph')
        if roles!=['postgres'] and self.failure=='apps':raise ConfigError('UNIT post-DDL app failure')
        if '--no-deps' not in args and roles!=['postgres'] and 'postgres' not in roles:roles.insert(0,'postgres')
        for role in roles:
            old=next((x for x in self.infos if x['Config']['Labels']['com.docker.compose.service']==role),None)
            ip=desc['services'][role]['networks']['backend']['ipv4_address']
            for x in self.infos:
                ep=x['NetworkSettings']['Networks'].get(self.backend,{})
                if x is not old and (ep.get('IPAddress') or (ep.get('IPAMConfig') or {}).get('IPv4Address'))==ip:raise ConfigError('UNIT address reservation collision')
            if old and role=='postgres' and old['Id'].startswith('a') and '--force-recreate' not in args:
                old['State'].update(Running=True,Pid=100,Status='running');continue
            if old:self.infos.remove(old)
            if role=='postgres':self.pg_replacements+=1
            ident=(hex(10+len(self.events))[2:]*64)[:64] if role!='postgres' else 'a'*64
            mounts=old['Mounts'] if old else []
            networks={self.backend:{'NetworkID':'backend-stable-id','IPAddress':ip,'IPAMConfig':{'IPv4Address':ip},'Aliases':[] if self.corrupt_alias and role=='postgres' else [role]}}
            if role=='gateway':networks[self.project+'-local']={'NetworkID':'local-stable-id','IPAddress':'172.31.249.2','Aliases':['gateway']}
            self.infos.append({'Id':ident,'Config':{'Labels':{'axion.parte3.owner':'copy-unit','com.docker.compose.project':self.project,'com.docker.compose.service':role}},'State':{'Running':True,'Pid':100,'Status':'running'},'NetworkSettings':{'Networks':networks},'Mounts':mounts})
        return SimpleNamespace(stdout=b'',returncode=0)
    def run(self):
        def boot(c,d,mode):self.ddl.append(mode)
        def public(*a):self.public=True
        def promote(*a):self.promoted=True
        error=None
        with contextlib.ExitStack() as stack:
            for obj,name,fn in ((runtime,'container_infos',self.infos_read),(runtime,'docker',self.docker),(runtime,'compose',self.compose),(runtime,'bootstrap',boot),(runtime,'grant_runtime',lambda *a:self.ddl.append('grants')),(runtime_v2,'wait_public',public),(runtime_v2,'verify',lambda *a:{'ready':True}),(runtime_v2,'_promote',promote)):
                stack.enter_context(patch.object(obj,name,fn))
            try:runtime_v2._execute(self.c,self.data,self.stage,self.journal)
            except ConfigError as e:error=str(e)
        return error

class TopologyReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.data=Path(self.tmp.name)
    def test_shared_resources_stay_equal_to_legacy_across_release_labels(self):
        from parte3 import ingress_v2,release_v2
        c,selected=fixture(self.data);images=release_v2.resolve(json.loads(selected.read_text()),True,False)
        a=ingress_v2.compose_description(c,self.data/'one',images,self.data,'172.31.249.0/24')
        c=copy.deepcopy(c);c['executionRun']='different';c['release']['id']='p3c-'+'b'*16
        b=ingress_v2.compose_description(c,self.data/'two',images,self.data,'172.31.249.0/24')
        for k in ('networks','volumes'):self.assertEqual(a[k],b[k],'release metadata must not recreate persistent resources')
        self.assertEqual(a['volumes']['postgres'],{'name':'axion-parte3-fix-unit_postgres','labels':{'axion.parte3.owner':'fix-unit'}})
        self.assertEqual(a['networks']['local']['internal'],False)
    def test_disconnect_failure_aborts_before_postgres_and_DDL(self):
        m=TopologyModel(self.data/'disconnect');m.failure='disconnect';error=m.run()
        self.assertIsNotNone(error);self.assertEqual(m.ddl,[])
        self.assertFalse(any(k=='compose' for k,a in m.events),'failed detach must never reach Compose/DDL')
        self.assertEqual(m.journal['state'],'failed');self.assertFalse(m.promoted)
    def test_reconnect_failure_aborts_and_explicit_recovery_uses_same_plan(self):
        m=TopologyModel(self.data/'reconnect');m.failure='reconnect';self.assertIsNotNone(m.run())
        self.assertEqual(m.ddl,[]);self.assertFalse(any(k=='compose' for k,a in m.events))
        self.assertEqual(m.journal['state'],'failed');m.failure=None
        self.assertIsNone(m.run());self.assertEqual(m.pg_replacements,1)
        self.assertTrue(m.promoted)
    def test_alias_readback_failure_blocks_before_DDL(self):
        m=TopologyModel(self.data/'alias');m.corrupt_alias=True;self.assertIsNotNone(m.run())
        self.assertEqual(m.ddl,[],'missing postgres alias must reject before migration');self.assertFalse(m.promoted)
    def test_foreign_and_shared_drift_reject_before_endpoint_effects(self):
        for kind in ('foreign-network','foreign-label','volume-mount','source-description'):
            with self.subTest(kind=kind):
                m=TopologyModel(self.data/kind)
                if kind=='foreign-network':m.infos[1]['NetworkSettings']['Networks']['foreign']={}
                elif kind=='foreign-label':m.infos[1]['Config']['Labels']['axion.parte3.owner']='foreign'
                elif kind=='volume-mount':m.infos[0]['Mounts'][0]['Name']='foreign'
                else:
                    d=json.loads((m.root/'compose.json').read_text());d['volumes']['postgres']['labels']['extra']='drift';runtime.write_json(m.root/'compose.json',d)
                self.assertIsNotNone(m.run());self.assertEqual(m.ddl,[])
                self.assertFalse(any(k=='compose' or (k=='docker' and a[0] in ('stop','network') and a[:2]!=['network','inspect']) for k,a in m.events))
    def test_post_DDL_failure_preserves_stage_failed_closed_and_prepared_postgres(self):
        m=TopologyModel(self.data/'postddl');m.failure='apps';self.assertIsNotNone(m.run())
        self.assertIn('migrate',m.ddl);self.assertEqual(m.journal['state'],'failed');self.assertFalse(m.promoted or m.public)
        self.assertTrue((m.stage/'compose.json').exists());m.failure=None
        self.assertIsNone(m.run());self.assertEqual(m.pg_replacements,1);self.assertEqual(m.ddl.count('migrate'),1)

    def test_foreign_persistent_writer_blocks_before_quiescence(self):
        m=TopologyModel(self.data/'foreign-writer');m.failure='foreign-writer'
        self.assertIsNotNone(m.run());self.assertEqual(m.ddl,[])
        self.assertFalse(any(k=='compose' or (k=='docker' and a[0]=='stop') for k,a in m.events))
    def test_upgrade_recovery_keeps_bound_failed_generation_not_new_transition(self):
        m=TopologyModel(self.data/'same-stage');c=m.c
        from parte3 import release_v2
        raw=m.selected.read_bytes();j=m.journal
        j.update(schemaVersion=2,stage=str(m.stage),targetConfigSha256=runtime_v2.sha(m.stage/'instance.json'),targetLockSha256=runtime_v2.sha(m.stage/'images.lock.json'),state='failed')
        runtime.write_json(m.root/'transition.json',j)
        # UNIT source backup, image and dispatch boundaries only; pending stage is real.
        with patch.object(runtime_v2,'validate_backup',return_value=True),patch.object(runtime_v2,'preflight'),patch.object(runtime_v2,'prepare_images',return_value=release_v2.resolve(json.loads(raw),True,False)),patch.object(runtime_v2,'_execute',return_value={'sameStage':True}) as execute,patch.object(runtime_v2,'_transition',return_value={'wrongNewStage':True}):
            result=runtime_v2.upgrade(c,m.data,m.selected,True,m.root/'own-receipt')
        self.assertEqual(result,{'sameStage':True},'explicit recovery must not discard prior endpoint/DDL journal')
        self.assertEqual(execute.call_args.args[2],m.stage)

class ConsumerIdentityModel(TopologyModel):
    """UNIT Docker CLI seam: default12, full64 only on explicit request.

    Real _execute/_mounts and journal/selection files; Docker/DB/TLS are doubles.
    Catch ID representation mismatch and any prefix/unknown/error adoption.
    """
    def __init__(self,data,variant='own'):
        super().__init__(data);self.variant=variant;self.ps_requests=[]
    def docker(self,args,**kw):
        if args[0]!='ps':return super().docker(args,**kw)
        self.events.append(('docker',list(args)));self.ps_requests.append(list(args))
        role='postgres' if args[-1].endswith('_postgres') else 'rabbitmq'
        ids=[x['Id'] for x in self.infos if x['Config']['Labels']['com.docker.compose.service']==role]
        full=ids[0] if ids else '0'*64
        if self.variant=='foreign':ids=['f'*64]
        elif self.variant=='same-prefix-foreign':ids=[full[:12]+'e'*52]
        elif self.variant=='unknown':ids=['0'*64]
        elif self.variant=='truncated':ids=[full[:12]]
        elif self.variant=='malformed':ids=['not-a-docker-id']
        elif self.variant=='mixed-malformed':ids=[full,'invalid-response']
        width=64 if '--no-trunc' in args else 12
        return SimpleNamespace(stdout=('\n'.join(i[:width] for i in ids)).encode(),returncode=1 if self.variant=='cli-error' else 0)

class ConsumerIdentityTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.data=Path(self.tmp.name)
    def test_owned_full_ID_consumers_complete_both_phases_without_prefix_adoption(self):
        m=ConsumerIdentityModel(self.data/'own');error=m.run()
        self.assertIsNone(error,'full owned identities must be requested before comparison: '+str(error))
        self.assertEqual(m.journal['state'],'installed');self.assertTrue(m.promoted and m.public)
        self.assertTrue(m.ps_requests);self.assertTrue(all('--no-trunc' in a for a in m.ps_requests))
        self.assertEqual(m.pg_replacements,1)
    def test_foreign_unknown_and_same_prefix_full_IDs_abort_before_effects(self):
        for variant in ('foreign','unknown','same-prefix-foreign'):
            with self.subTest(variant=variant):
                m=ConsumerIdentityModel(self.data/variant,variant);self.assertIsNotNone(m.run())
                self.assertEqual(m.ddl,[]);self.assertFalse(m.promoted or m.public)
                self.assertFalse(any(kind=='compose' or (kind=='docker' and a[0]=='stop') for kind,a in m.events))
                self.assertEqual(m.journal['state'],'failed')
    def test_truncated_malformed_and_mixed_responses_abort_before_effects(self):
        for variant in ('truncated','malformed','mixed-malformed'):
            with self.subTest(variant=variant):
                m=ConsumerIdentityModel(self.data/variant,variant);self.assertIsNotNone(m.run())
                self.assertEqual(m.ddl,[]);self.assertFalse(m.promoted or m.public)
                self.assertFalse(any(kind=='compose' or (kind=='docker' and a[0]=='stop') for kind,a in m.events))
                self.assertEqual(m.journal['state'],'failed')
    def test_Docker_consumer_query_error_aborts_before_mutation_even_with_owned_output(self):
        m=ConsumerIdentityModel(self.data/'cli-error','cli-error');self.assertIsNotNone(m.run())
        self.assertEqual(m.ddl,[]);self.assertFalse(m.promoted or m.public)
        self.assertFalse(any(kind=='compose' or (kind=='docker' and a[0]=='stop') for kind,a in m.events))
        self.assertEqual(m.journal['state'],'failed')

class RestoreLifecyclePublicTests(unittest.TestCase):
    """C UNIT: real public dispatch/files; Docker, DB and HTTP are doubles only."""
    def setUp(self):
        from test_cliente_runtime_v2_fix_r1 import lock_fixture
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.data=Path(self.tmp.name);self.c,self.selected=fixture(self.data,name='restore-state-unit')
        self.root=save_installed(self.c,self.data);self.events=[];self.lock=lock_fixture()
        self.infos=self.running_infos(self.c)
        self.journal={'schemaVersion':2,'state':'failed','phase':'restore','archive':str(self.data/'healthy-source/backups/own.enc'),'source':{**backup_v2.source_binding(*[(self.root/n).read_bytes() for n in ('instance.json','images.lock.json','selection.json')]),'instance':'healthy-source'},'started':10,'ended':20,'postDDL':True}
        runtime.write_json(self.root/'restore-state.json',self.journal)
    def running_infos(self,c,roles=None):
        roles=roles or [*runtime.SERVICES,'cliente','gateway']
        return [{'Id':format(n,'x')*64,'Image':self.lock['images']['worker' if role in ('relay','consumer') else role]['localImageId'] if role!='postgres' and role!='rabbitmq' else 'sha256:'+'a'*64,'Config':{'Labels':{'com.docker.compose.project':'axion-parte3-'+c['instance'],'axion.parte3.owner':c['instance'],'com.docker.compose.service':role}},'State':{'Running':True,'Status':'running','Pid':100,'Health':{'Status':'healthy'}}} for n,role in enumerate(roles,1)]
    def compose(self,c,data,args,**kw):
        self.events.append(('compose',list(args)))
        if args[:2]==['up','-d']:
            roles=['postgres'] if args[-1]=='postgres' else [*runtime.SERVICES,*(['cliente'] if c['cliente']['enabled'] else []),'gateway']
            self.infos=self.running_infos(c,roles)
        return SimpleNamespace(stdout=b'1'*64 if args[:2]==['ps','-q'] else b'',returncode=0)
    def docker(self,args,**kw):
        self.events.append(('docker',list(args)))
        if args[0]=='stop':
            for x in self.infos:
                if x['Id'] in args:x['State'].update(Running=False,Status='exited',Pid=0)
        return SimpleNamespace(stdout=json.dumps(self.infos).encode() if args[0]=='inspect' else b'PGDMP'+b'UNIT-BOUNDARY-ONLY'*8,returncode=0)
    def request(self,c,path,**kw):
        self.events.append(('http',path))
        raw=b'{"token":"synthetic-unit-only"}' if path=='/api/auth/login' else b'{}'
        return (404 if path=='/cliente/acceso' and not c['cliente']['enabled'] else 200),raw,{}
    def boundaries(self):
        stack=contextlib.ExitStack()
        pairs=[(runtime,'container_infos',lambda *a:copy.deepcopy(self.infos)),(runtime,'docker',self.docker),(runtime,'compose',self.compose),(runtime,'bootstrap',lambda *a:self.events.append(('db',a[-1])) or {}),(runtime,'sql',lambda *a:self.events.append(('sql','DDL-boundary')) or ''),(runtime,'grant_runtime',lambda *a:self.events.append(('grants',True))),(runtime,'preflight',lambda *a,**k:None),(runtime,'validate_resources',lambda *a,**k:None),(runtime,'network_inventory',lambda:[]),(runtime,'choose_subnet',lambda *a:'172.31.249.0/24' if len(a)>1 else '172.31.250.0/24'),(runtime_v2,'preflight',lambda *a,**k:None),(runtime_v2,'prepare_images',lambda lock,enabled,source:self.events.append(('images',True)) or release_v2.resolve(lock,enabled,source=='registry')),(runtime_v2,'request',self.request),(ingress_v2,'validate_tls',lambda *a:None)]
        for obj,name,fn in pairs:stack.enter_context(patch.object(obj,name,fn))
        return stack
    def cli(self,action,*args):
        out=io.StringIO();err=io.StringIO()
        with contextlib.redirect_stdout(out),contextlib.redirect_stderr(err):code=axion.main([action,'--instance',self.c['instance'],'--data-dir',str(self.data),*map(str,args)])
        return code,json.loads(out.getvalue() or err.getvalue())
    def test_failed_restore_public_status_is_failed_not_ready_even_if_all_services_look_healthy(self):
        with self.boundaries():result=runtime_v2.status(self.c,self.data)
        self.assertEqual(result['status'],'failed','ordinary status must consume the failed restore journal')
        self.assertFalse(result['ready']);self.assertEqual((self.root/'restore-state.json').read_text(),json.dumps(self.journal,indent=2)+'\n')
        self.assertFalse(any(k=='http' for k,_ in self.events),'partial restore cannot be certified by public TLS liveness')
    def test_public_cli_start_activation_upgrade_seed_verify_backup_reject_before_effects(self):
        actions=[('up',[]),('cliente-enable',[]),('cliente-disable',[]),('seed',[]),('verify',[]),('backup',[]),('upgrade',['--release-lock',self.selected,'--cliente','enabled','--backup-receipt',self.root/'own-receipt.json'])]
        for action,args in actions:
            with self.subTest(action=action),self.boundaries():
                self.events.clear();code,_=self.cli(action,*args)
                self.assertEqual(code,2,'failed restore must not enter an ordinary successful public action')
                self.assertEqual(self.events,[],'reject before image/Compose/DB/traffic effects')
    def test_direct_runtime_and_backup_callers_cannot_bypass_failed_restore(self):
        calls=[lambda:runtime_v2.up(self.c,self.data),lambda:runtime_v2.set_cliente(self.c,self.data,False),lambda:runtime_v2.upgrade(self.c,self.data,self.selected,True,self.root/'own-receipt.json'),lambda:runtime_v2.verify(self.c,self.data),lambda:backup_v2.backup(self.c,self.data),lambda:runtime_v2.validate_backup(self.c,self.data,self.root/'own-receipt.json'),lambda:runtime_v2._promote(self.root,self.root)]
        for n,call in enumerate(calls):
            with self.subTest(caller=n),self.boundaries():
                self.events.clear()
                with self.assertRaises(ConfigError):call()
                self.assertEqual(self.events,[],'public API and promotion must use the same pre-effect barrier')
    def test_invalid_and_nonterminal_journals_fail_closed_through_public_dispatch(self):
        variants=[b'{',b'[]',b'{"state":"installed"}',json.dumps({**self.journal,'state':'unknown'}).encode(),json.dumps({**self.journal,'state':'transitioning'}).encode(),json.dumps({**self.journal,'schemaVersion':99}).encode(),json.dumps({**self.journal,'postDDL':'yes'}).encode(),json.dumps({**self.journal,'state':'installed','ended':None}).encode()]
        for n,raw in enumerate(variants):
            with self.subTest(variant=n),self.boundaries():
                private_write(self.root/'restore-state.json',raw.decode());self.events.clear()
                code,result=self.cli('status');self.assertEqual(code,0);self.assertFalse(result['ready']);self.assertIn(result['status'],('failed','restoring'))
                code,_=self.cli('up');self.assertEqual(code,2);self.assertEqual(self.events,[])
    def test_failed_partial_target_without_config_keeps_status_and_safe_stop_observable(self):
        (self.root/'instance.json').unlink();before=(self.root/'restore-state.json').read_bytes()
        with self.boundaries():
            code,result=self.cli('status');self.assertEqual((code,result['status'],result.get('ready')),(0,'failed',False))
            code,result=self.cli('stop');self.assertEqual((code,result['status'],result.get('ready')),(0,'failed',False))
            code,_=self.cli('up');self.assertEqual(code,2)
        self.assertEqual((self.root/'restore-state.json').read_bytes(),before)
        self.assertTrue(all(not x['State']['Running'] and x['State']['Pid']==0 for x in self.infos))
    def test_safe_stop_retains_failed_journal_and_rejects_failed_stop_command(self):
        before=(self.root/'restore-state.json').read_bytes()
        with self.boundaries():
            result=runtime_v2.stop(self.c,self.data);self.assertEqual((result['status'],result['ready']),('failed',False))
        self.assertEqual((self.root/'restore-state.json').read_bytes(),before)
        self.infos=self.running_infos(self.c)
        with self.boundaries(),patch.object(runtime,'docker',return_value=SimpleNamespace(stdout=b'',returncode=1)):
            with self.assertRaises(ConfigError):runtime_v2.stop(self.c,self.data)
        self.assertEqual((self.root/'restore-state.json').read_bytes(),before)
    def test_complete_nonrestore_and_terminal_restore_remain_compatible_without_public_bypass(self):
        for state in ('absent','installed'):
            with self.subTest(state=state),self.boundaries():
                if state=='absent':(self.root/'restore-state.json').unlink()
                else:runtime.write_json(self.root/'restore-state.json',{**self.journal,'state':'installed'})
                self.events.clear();code,result=self.cli('up');self.assertEqual(code,0);self.assertTrue(result['ready'])
        runtime.write_json(self.root/'restore-state.json',self.journal)
        spoof={**self.c,'_restore_in_progress':True,'internalRestore':True}
        with self.boundaries(),patch.dict(os.environ,{'AXION_RESTORE_INTERNAL':'1'}):
            with self.assertRaises(ConfigError):runtime_v2.up(spoof,self.data)
    def test_actual_restore_internal_validation_completes_without_exposing_public_bypass(self):
        producer=BackupV2UnitTests();producer.setUp();self.addCleanup(producer.doCleanups)
        receipt=producer.produce();self.data=producer.data;self.c=producer.c;self.root=producer.root
        ingress=copy.deepcopy(self.c['ingress']);ingress.update(webOrigin='https://localhost:19443/',apiOrigin='https://localhost:19444/')
        with self.boundaries():
            result=backup_v2.restore(self.c,self.data,Path(receipt['archive']),'new-restored-unit',ingress)
            self.assertTrue(result['ready'] and result['restoreTested'])
            restored=json.loads((self.data/'new-restored-unit/instance.json').read_text())
            self.assertTrue(runtime_v2.verify(restored,self.data)['ready'])
        self.assertEqual(json.loads((self.data/'new-restored-unit/restore-state.json').read_text())['state'],'installed')

    def test_unsafe_journal_handles_and_terminal_selection_drift_remain_closed(self):
        journal=self.root/'restore-state.json';original=journal.read_bytes()
        for kind in ('public-mode','symlink','dangling-symlink','directory','terminal-selection-drift'):
            with self.subTest(kind=kind),self.boundaries():
                if journal.is_dir() and not journal.is_symlink():journal.rmdir()
                elif journal.is_symlink() or journal.exists():journal.unlink()
                private_write(journal,original.decode())
                if kind=='public-mode':journal.chmod(0o644)
                elif kind in ('symlink','dangling-symlink'):
                    other=self.data/('synthetic-'+kind)
                    if kind=='symlink':private_write(other,original.decode())
                    journal.unlink();journal.symlink_to(other)
                elif kind=='directory':journal.unlink();journal.mkdir(mode=0o700)
                else:runtime.write_json(journal,{**self.journal,'state':'disabled'})
                self.events.clear();code,result=self.cli('status');self.assertEqual(code,0);self.assertFalse(result['ready'])
                code,_=self.cli('up');self.assertEqual(code,2);self.assertEqual(self.events,[])

    def test_generation_path_still_observes_failed_parent_restore(self):
        stage=self.root/'generations/123';stage.mkdir(parents=True,mode=0o700)
        with self.boundaries():
            with self.assertRaises(ConfigError):runtime_v2.up(self.c,stage)
        self.assertEqual(self.events,[],'selecting a generation data-dir must not bypass the parent journal')

    def test_completed_restore_can_use_later_source_bound_activation_without_rewriting_restore_history(self):
        runtime.write_json(self.root/'restore-state.json',{**self.journal,'state':'installed'})
        before=(self.root/'restore-state.json').read_bytes()
        with self.boundaries():
            for action in ('cliente-disable','up','cliente-enable','up'):
                code,result=self.cli(action);self.assertEqual(code,0,'a completed restore must permit a later normally journaled selection: '+action+'; '+result.get('cause',''))
                self.assertTrue(result['ready'])
        self.assertEqual((self.root/'restore-state.json').read_bytes(),before,'restore history is not normalized into a later activation')

    def test_shallow_data_root_does_not_break_nonrestore_compatibility(self):
        # UNIT-only synthetic nonexistence; never create or inspect real /unit data.
        error=None;result=None
        with patch.object(Path,'lstat',side_effect=FileNotFoundError):
            try:result=runtime_v2.restore_lifecycle('synthetic-unit','/')
            except Exception as exc:error=type(exc).__name__
        self.assertIsNone(error,'ordinary non-restore roots must not acquire a depth-dependent exception')
        self.assertIsNone(result)

if __name__=='__main__':unittest.main()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
