"""REAL serial T5 install methods. No mocks, no operational instance access.

Only the campaign admits an owned private lab. HTTP clients use its explicit CA;
credentials, cookies, DB contents and key material stay in process/private files.
"""
import copy,hashlib,http.cookiejar,ipaddress,json,os,re,shutil,subprocess,sys,tarfile,time,unittest,urllib.error,urllib.parse,urllib.request,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts'))
from parte3 import runtime,runtime_v2,config_v2,backup as legacy,backup_v2,ingress_v2
from parte3.config import ConfigError,private_write,lock,load

METHODS=['test_fresh_legacy_five','test_fresh_enabled_and_disabled','test_warm_repeat_seed_partial_concurrent','test_explicit_upgrade_copy_preserves_identity_and_read_history','test_enable_disable_repeat','test_partial_pull_keeps_prior_release','test_restore_enabled_disabled_https_and_grants']

class ClienteRuntimeV2InstallTests(unittest.TestCase):
    lab=None
    @classmethod
    def setUpClass(cls):
        if cls.lab is None:raise ConfigError('Native T5 campaign and verified private lab required; no default operational target.')
        cls.data=Path(cls.lab['dataDir']);cls.out=Path(cls.lab['outputDir']);cls.names=cls.lab['instances'];cls.commands=[];cls.observations=[]
        cls.legacy_root=Path(cls.lab['legacyWorkspace'])
    @classmethod
    def record(cls,name,**safe):
        cls.observations.append({'name':name,'epoch':time.time_ns(),**safe});runtime.write_json(cls.out/'runtime-observations.json',cls.observations)
    @classmethod
    def cli(cls,action,*args,name=None,legacy_cli=False,expect=0):
        target=name or cls.names['enabled'];base=cls.legacy_root if legacy_cli else ROOT
        cmd=[sys.executable,str(base/'scripts/axion.py'),action,'--instance',target,'--data-dir',str(cls.data),*map(str,args)]
        epoch=time.time_ns();p=subprocess.run(cmd,cwd=base,capture_output=True,timeout=480,env={**os.environ,'DOCKER_CONTEXT':'default','DOCKER_CONFIG':'/home/ray/.hermes/cache/scratch/docker-nocreds'})
        raw=cls.out/('cli-'+str(epoch)+'.log');private_write(raw,(p.stdout+p.stderr).decode(errors='replace'))
        cls.commands.append({'command':cmd,'epoch':epoch,'exit':p.returncode,'raw':str(raw),'cliSha256':hashlib.sha256((base/'scripts/axion.py').read_bytes()).hexdigest()});runtime.write_json(cls.out/'commands.json',cls.commands)
        if p.returncode!=expect:raise AssertionError('CLI '+action+' unexpected exit; inspect private '+str(raw))
        return json.loads(p.stdout or p.stderr)
    @classmethod
    def tls_args(cls,restore=False):
        tls=cls.lab['restoreTls' if restore else 'tls'];ports=(19443,19444) if restore else (18443,18444)
        return ['--local-https-port',ports[0],'--local-api-https-port',ports[1],'--tls-cert-file',tls['tlsCertFile'],'--tls-key-file',tls['tlsKeyFile'],'--tls-ca-file',tls['tlsCaFile']]
    @classmethod
    def cfg(cls,key='enabled'):return config_v2.load_v2(cls.data,cls.names[key])
    @classmethod
    def stop_name(cls,name):
        infos=runtime.container_infos(name);ids=[x['Id'] for x in infos if x['State']['Running']]
        if ids:runtime.docker(['stop','--time','30',*ids])
        values=runtime.container_infos(name)
        if any(x['State']['Running'] or x['State'].get('Pid',0)!=0 for x in values):raise AssertionError('Owned stop readback failed')
        cls.record('exact-owned-stop',instance=name,ids=[x['Id'] for x in values],exitedPid0=True)
    @classmethod
    def role_sql(cls,c,role,db,query,check=True):
        pg=next(x['Id'] for x in runtime.container_infos(c['instance']) if x['Config']['Labels']['com.docker.compose.service']=='postgres')
        password=c['secrets'][role.removeprefix('axion_')]
        return runtime.docker(['exec','-i',pg,'sh','-c','read -r PGPASSWORD; export PGPASSWORD; exec psql -h 127.0.0.1 -U "$1" -d "$2" -v ON_ERROR_STOP=1 -At','sh',role,db],stdin=(password+'\n'+query).encode(),check=check)
    @classmethod
    def snapshot(cls,c):
        # Password/Identity hashes are compared only in process, never serialized.
        result={}
        for db in ('axion_app','axion_identity'):
            for table in runtime.sql(c,cls.data,db,"SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename;").splitlines():
                if table.startswith(('Bootstrap','Integration')):continue
                quoted='"'+table.replace('"','""')+'"'
                result[db+'/'+table]=runtime.sql(c,cls.data,db,'SELECT coalesce(jsonb_agg(to_jsonb(t) ORDER BY to_jsonb(t)::text)::text,\'[]\') FROM '+quoted+' t;')
        return result
    @classmethod
    def keys(cls,c):
        r=cls.data/c['instance'];return {str(p.relative_to(r/'storage')):p.read_bytes() for p in (r/'storage').rglob('*') if p.is_file()}
    @classmethod
    def seed_reads(cls,c):
        event=str(uuid.uuid4());other=str(uuid.uuid4())
        ids=runtime.sql(c,cls.data,'axion_identity','SELECT "Id" FROM "AspNetUsers" WHERE "NormalizedUserName" IN (\'ADMIN\',\'SUPERVISOR\') ORDER BY "NormalizedUserName";').splitlines()
        if len(ids)!=2:raise AssertionError('Own seeded A/B identity prerequisite absent')
        q=f'''INSERT INTO "NotificacionesVenta" ("EventId","VentaId","FacturaId","ClienteId","ClienteFacturarAId","Total","Fecha","CreatedAtUtc") VALUES ('{event}','{other}','T5-OWN','{other}','{other}',1.0000,now(),now()); INSERT INTO "NotificacionesVentaLecturas" VALUES ('{ids[0]}','{event}','2026-01-01T00:00:00Z'),('{ids[1]}','{event}','2026-01-02T00:00:00Z');'''
        runtime.sql(c,cls.data,'axion_app',q)
        cls.record('owned-distinct-first-reads',instance=c['instance'],twoReaders=True,distinctTimes=True)
    @classmethod
    def browser_http(cls,c,jar=None):
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self,*args,**kw):return None
        jar=jar or http.cookiejar.CookieJar()
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=ingress_v2.validate_tls(c['ingress'])),urllib.request.HTTPCookieProcessor(jar),NoRedirect())
        def request(path,data=None):
            req=urllib.request.Request(c['ingress']['webOrigin'].rstrip('/')+path,data=data,headers={'Content-Type':'application/x-www-form-urlencoded'} if data else {})
            try:
                with opener.open(req,timeout=20) as r:return r.status,r.read(),dict(r.headers)
            except urllib.error.HTTPError as r:
                try:return r.code,r.read(),dict(r.headers)
                finally:r.close()
        return jar,request
    @classmethod
    def bff_login(cls,c,jar=None):
        jar,req=cls.browser_http(c,jar);code,body,_=req('/cliente/acceso')
        if code!=200:raise AssertionError('TLS login form unavailable')
        token=re.search(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"',body.decode())
        if not token:raise AssertionError('Real antiforgery token absent')
        data=urllib.parse.urlencode({'UserNameOrEmail':'admin','Password':c['secrets']['seed'],'ReturnUrl':'/cliente/','__RequestVerificationToken':token.group(1)}).encode()
        code,_,h=req('/cliente/acceso',data)
        if code!=302 or h.get('Location')!='/cliente/':raise AssertionError('Real HTTPS BFF login failed')
        code,body,_=req('/cliente/')
        if code!=200 or b'Password' in body:raise AssertionError('Authenticated catalog unavailable')
        auth=next((x for x in jar if x.name=='AxionERP.Cliente.Auth'),None)
        if auth is None or not auth.secure or auth.path!='/cliente':raise AssertionError('Secure scoped auth cookie absent')
        cls.record('real-https-bff-login',instance=c['instance'],status=200,secureCookie=True,explicitCA=True)
        return jar
    @classmethod
    def grants(cls,c):
        q='BEGIN; INSERT INTO "NotificacionesVentaLecturas" ("UserId","EventId","LeidaAtUtc") SELECT \'T5-owned-grant\',"EventId",now() FROM "NotificacionesVenta" LIMIT 1 ON CONFLICT DO NOTHING; SELECT count(*) FROM "NotificacionesVentaLecturas"; SELECT rolsuper FROM pg_roles WHERE rolname=current_user; ROLLBACK;'
        p=cls.role_sql(c,'axion_api','axion_app',q)
        if b'f' not in p.stdout.splitlines():raise AssertionError('API must be nonsuperuser with receipt SELECT/INSERT')
        p=cls.role_sql(c,'axion_api','axion_identity','SELECT count(*) FROM "AspNetUsers";')
        if p.returncode:raise AssertionError('Identity runtime grant missing')
        if cls.role_sql(c,'axion_api','axion_app','CREATE TABLE t5_forbidden(id int);',False).returncode==0:raise AssertionError('API DDL unexpectedly granted')
        for role in ('axion_relay','axion_consumer'):
            if cls.role_sql(c,role,'axion_app','SELECT * FROM "NotificacionesVentaLecturas" LIMIT 1;',False).returncode==0:raise AssertionError('Worker receipt access unexpectedly granted')
            if cls.role_sql(c,role,'axion_identity','SELECT 1;',False).returncode==0:raise AssertionError('Worker Identity access unexpectedly granted')
        cls.record('real-effective-grants',instance=c['instance'],apiReceiptAndIdentity=True,apiDDL=False,workerReceiptAndIdentity=False)
    def test_fresh_legacy_five(self):
        n=self.names['legacy'];self.cli('up','--profile','demo','--source','registry','--web-port','18443','--api-port','18444',name=n,legacy_cli=True)
        c=load(self.data,n);selected=json.loads((self.data/n/'images.lock.json').read_text())
        self.assertEqual(set(selected['images']),{'api','web','worker','bootstrap','gateway'});self.assertEqual(c['schema'],1)
        self.seed_reads(c);self.legacy_snapshot=self.snapshot(c)
        self.record('fresh-real-legacy-five',instance=n,declared=5,clienteAbsent=not any(x['Config']['Labels']['com.docker.compose.service']=='cliente' for x in runtime.container_infos(n)))
        self.stop_name(n)
    def test_fresh_enabled_and_disabled(self):
        for k,enabled in [('enabled',True),('disabled',False)]:
            self.cli('up','--profile','demo','--source','local-id','--release-lock',self.lab['releaseLock'],'--cliente','enabled' if enabled else 'disabled',*self.tls_args(),name=self.names[k])
            c=self.cfg(k);result=self.cli('verify',name=c['instance']);self.assertTrue(result['ready']);self.assertEqual(result['cliente']['enabled'],enabled)
            self.assertEqual(len(json.loads((self.data/c['instance']/'images.lock.json').read_text())['images']),6)
            self.assertEqual(runtime_v2.request(c,'/cliente/acceso')[0],200 if enabled else 404)
            if enabled:self.bff_login(c);self.seed_reads(c)
            self.grants(c);self.stop_name(c['instance'])
    def test_warm_repeat_seed_partial_concurrent(self):
        self.cli('up');c=self.cfg();before=self.snapshot(c);raw=(self.data/c['instance']/'instance.json').read_bytes()
        self.cli('seed');self.cli('up');self.cli('up')
        self.assertTrue(before==self.snapshot(c),'warm/reseed mutated data/Identity/read history')
        self.assertTrue(raw==(self.data/c['instance']/'instance.json').read_bytes(),'warm rotated configuration')
        with lock(self.data,c['instance']):self.cli('up',expect=2)
        receipt=self.cli('backup');selected=json.loads(Path(self.lab['releaseLock']).read_text());selected['images']['worker']['localImageId']='sha256:'+'0'*64;selected['images']['worker']['effectiveReference']='sha256:'+'0'*64
        bad=self.out/'missing-local-id.json';runtime.write_json(bad,selected)
        prior={n:(self.data/c['instance']/n).read_bytes() for n in ('instance.json','images.lock.json','selection.json','compose.json')}
        self.cli('upgrade','--source','local-id','--release-lock',bad,'--cliente','enabled','--backup-receipt',Path(receipt['archive']).parent/'receipt.json',expect=2)
        self.assertTrue(all((self.data/c['instance']/n).read_bytes()==b for n,b in prior.items()))
        self.record('warm-seed-concurrent-and-local-id-negative',dataPreserved=True,concurrentExit=2,missingLocalIdExit=2,notRegistryPull=True)
        self.stop_name(c['instance'])
    def test_explicit_upgrade_copy_preserves_identity_and_read_history(self):
        n=self.names['legacy'];self.cli('up',name=n,legacy_cli=True);source=load(self.data,n);before=self.snapshot(source)
        receipt=self.cli('backup',name=n,legacy_cli=True);self.stop_name(n)
        # Own copied-source destination, not the old random-port restore helper.
        target=self.names['copy'];root=self.data/target;self.assertFalse(root.exists());runtime.preflight(target,[18443,18444],fresh=True)
        work=self.out/'legacy-copy';work.mkdir(mode=0o700);plain=work/'payload.tar'
        legacy.run_cipher(['-d','-pass','file:'+receipt['keyFile'],'-in',receipt['archive'],'-out',str(plain)])
        with tarfile.open(plain) as t:
            for m in t.getmembers():
                if Path(m.name).is_absolute() or '..' in Path(m.name).parts or not(m.isdir() or m.isfile()):raise AssertionError('Unsafe owned copy archive')
            t.extractall(work/'payload',filter='data')
        payload=work/'payload';legacy.validate_payload(payload)
        c=copy.deepcopy(source);c.update(instance=target,subnet=runtime.choose_subnet(target),tailnet=None)
        root.mkdir(mode=0o700);runtime.write_json(root/'instance.json',c)
        for name in ('storage','broker'):shutil.copytree(payload/name,root/name)
        private_write(root/'images.lock.json',(payload/'images.lock.json').read_text());selected=json.loads((root/'images.lock.json').read_text())
        # Same legacy renderer/SQL contract in the isolated source workspace.
        oldroot=runtime.ROOT;runtime.ROOT=self.legacy_root
        try:
            runtime.render(c,self.data,runtime.image_references(selected));runtime.compose(c,self.data,['up','-d','--wait','--wait-timeout','120','postgres'])
            pg=runtime.compose(c,self.data,['ps','-q','postgres']).stdout.decode().strip()
            for db in ('axion_app','axion_identity'):
                runtime.sql(c,self.data,'postgres','CREATE DATABASE '+db+' TEMPLATE template0;')
                runtime.docker(['exec','-i',pg,'sh','-c','export PGPASSWORD="$(cat /run/secrets/db-password)"; exec pg_restore -h 127.0.0.1 -U axion_owner --exit-on-error --no-owner --no-acl -d "$1"','sh',db],stdin=(payload/(db+'.dump')).read_bytes())
            runtime.grant_runtime(c,self.data)
        finally:runtime.ROOT=oldroot
        self.cli('up',name=target,legacy_cli=True);copy_receipt=self.cli('backup',name=target,legacy_cli=True)
        self.assertTrue(before==self.snapshot(c),'copied source changed App/Identity/read histories')
        keys=self.keys(c)
        self.cli('upgrade','--source','local-id','--release-lock',self.lab['releaseLock'],'--cliente','enabled','--backup-receipt',Path(copy_receipt['archive']).parent/'receipt.json',*self.tls_args(),name=target)
        upgraded=config_v2.load_v2(self.data,target);self.assertTrue(before==self.snapshot(upgraded),'upgrade changed App/Identity/read histories')
        self.assertTrue(all(self.keys(upgraded).get(k)==v for k,v in keys.items()),'upgrade lost existing ERP keys/uploads')
        self.grants(upgraded);self.bff_login(upgraded)
        # Refresh real source backup2 for strict identical-selection no-op.
        r=self.cli('backup',name=target)
        result=self.cli('upgrade','--release-lock',self.lab['releaseLock'],'--cliente','enabled','--backup-receipt',Path(r['archive']).parent/'receipt.json',name=target)
        self.assertTrue(result['noop']);self.record('copied-source-explicit-upgrade',identityAndReadHistoryPreserved=True,keysPreserved=True,repeatNoop=True)
        self.stop_name(target)
    def test_enable_disable_repeat(self):
        self.cli('up');c=self.cfg();before=self.snapshot(c);keys=self.keys(c);ids={x['Config']['Labels']['com.docker.compose.service']:x['Id'] for x in runtime.container_infos(c['instance'])}
        self.cli('cliente-disable');self.assertTrue(self.cli('cliente-disable')['noop']);disabled=self.cfg();self.assertEqual(runtime_v2.request(disabled,'/cliente/acceso')[0],404)
        self.cli('cliente-enable');self.assertTrue(self.cli('cliente-enable')['noop']);c=self.cfg();self.assertTrue(before==self.snapshot(c));self.assertTrue(all(self.keys(c).get(k)==v for k,v in keys.items()))
        after={x['Config']['Labels']['com.docker.compose.service']:x['Id'] for x in runtime.container_infos(c['instance'])}
        self.assertTrue(all(after[k]==v for k,v in ids.items() if k not in ('gateway','cliente')))
        self.bff_login(c);self.stop_name(c['instance'])
    def test_partial_pull_keeps_prior_release(self):
        self.cli('up');c=self.cfg();r=self.cli('backup');prior={n:(self.data/c['instance']/n).read_bytes() for n in ('instance.json','images.lock.json','selection.json','compose.json','compose.env')}
        selected=json.loads(Path(self.lab['registryLock']).read_text());selected['images']['worker']['registryDigest']='sha256:'+'0'*64;selected['images']['worker']['effectiveReference']=selected['images']['worker']['repository']+'@sha256:'+'0'*64
        bad=self.out/'partial-registry-lock.json';runtime.write_json(bad,selected)
        start=time.time_ns();self.cli('upgrade','--source','registry','--release-lock',bad,'--cliente','enabled','--backup-receipt',Path(r['archive']).parent/'receipt.json',expect=2)
        self.assertTrue(all((self.data/c['instance']/n).read_bytes()==b for n,b in prior.items()),'partial pull promoted selection')
        p=runtime.docker(['logs',self.lab['registry']['id']]);private_write(self.out/'registry-transport.log',p.stdout.decode(errors='replace')+p.stderr.decode(errors='replace'))
        text=(p.stdout+p.stderr).decode(errors='replace')
        self.assertTrue('manifest unknown' in text.lower() or 'manifest_unknown' in text.lower(),'real registry manifest failure absent')
        resolved=[]
        for role in ('api','web'):
            entry=selected['images'][role];uri='/v2/'+entry['repository'].split('/',1)[1]+'/manifests/'+entry['registryDigest']
            resolved.append(any(uri in line and 'http.response.status=200' in line for line in text.splitlines()))
        missing='/v2/'+selected['images']['worker']['repository'].split('/',1)[1]+'/manifests/sha256:'+'0'*64
        rejected=any(missing in line and 'http.response.status=404' in line for line in text.splitlines())
        self.assertTrue(all(resolved) and rejected,'exact two successful real registry manifests and third404 required')
        self.record('real-partial-registry-pull',firstTwoManifestResolutions=all(resolved),thirdMissingManifest=rejected,selectionUnchanged=True,transport='HTTP-loopback-owned-registry; cached layers, real manifest requests',started=start)
        self.cli('verify');self.stop_name(c['instance'])
    def test_restore_enabled_disabled_https_and_grants(self):
        for key,enabled in [('enabled',True),('disabled',False)]:
            self.cli('up',name=self.names[key]);c=self.cfg(key);root=self.data/c['instance'];private_write(root/'storage/uploads/T5-sentinel','synthetic-own-T5-upload')
            jar=self.bff_login(c) if enabled else None
            queued=('OWN T5 cold broker '+str(uuid.uuid4())).encode()
            depth=self.broker(c,'depth');self.assertEqual(self.broker(c,'publish',queued),depth+1)
            before=self.snapshot(c);keys=self.keys(c)
            # Previously stopped consumer must remain stopped through genuine backup.
            consumer=next(x['Id'] for x in runtime.container_infos(c['instance']) if x['Config']['Labels']['com.docker.compose.service']=='consumer');runtime.docker(['stop',consumer])
            r=self.cli('backup',name=c['instance']);self.assertFalse(r['restoreTested'])
            actual=next(x for x in runtime.container_infos(c['instance']) if x['Id']==consumer);self.assertFalse(actual['State']['Running'])
            target=self.names['restoredEnabled' if enabled else 'restoredDisabled']
            result=self.cli('restore','--archive',r['archive'],'--restore-to',target,*self.tls_args(True),name=c['instance']);self.assertTrue(result['restoreTested'])
            restored=config_v2.load_v2(self.data,target);self.assertTrue(restored['tailnet'] is None);self.assertEqual(restored['cliente']['enabled'],enabled)
            self.assertEqual(restored['ingress']['webOrigin'],'https://localhost:19443/');self.assertEqual(restored['ingress']['apiOrigin'],'https://localhost:19444/')
            self.assertTrue(before==self.snapshot(restored),'restore changed either DB/Identity/read histories');self.assertTrue(all(self.keys(restored).get(k)==v for k,v in keys.items()),'restore lost keys/uploads')
            self.assertEqual(self.broker(restored,'depth'),depth+1)
            self.assertTrue(self.broker(restored,'read',queued));self.assertEqual(self.broker(c,'depth'),depth+1)
            self.record('real-cold-broker-persistent-payload',activation=enabled,restoredPayloadEqual=True,sourceQueueRetained=True)
            gateway=next(x for x in runtime.container_infos(target) if x['Config']['Labels']['com.docker.compose.service']=='gateway')
            self.assertEqual(gateway['NetworkSettings']['Networks']['axion-parte3-'+target+'-backend']['IPAddress'],restored['ingress']['proxyIp'])
            self.grants(restored)
            if enabled:
                # Same localhost cookie decrypts with restored keys, but memory vault is empty.
                _,req=self.browser_http(restored,jar);code,_,_=req('/cliente/');self.assertEqual(code,302,'restored old session must require relogin')
                self.bff_login(restored)
                _,source_req=self.browser_http(c,jar);self.assertEqual(source_req('/cliente/')[0],302,'source restart must invalidate memory vault')
                self.bff_login(c)
            else:self.assertEqual(runtime_v2.request(restored,'/cliente/acceso')[0],404);self.assertFalse(any(x['State']['Running'] and x['Config']['Labels']['com.docker.compose.service']=='cliente' for x in runtime.container_infos(target)))
            self.cli('restore','--archive',r['archive'],'--restore-to',target,*self.tls_args(True),name=c['instance'],expect=2)
            self.record('real-restore',activation=enabled,bothDBsPreserved=True,identityRolesActivityReadsPreserved=True,keysUploadsPreserved=True,destinationHTTPSAndPeer=True,reloginRequired=enabled,previouslyInactiveConsumerStayedStopped=True)
            self.stop_name(target);self.stop_name(c['instance'])
    @classmethod
    def broker(cls,c,action,payload=None):
        # Existing pinned harness dependency, not an application dependency/build.
        sys.path.insert(0,str(ROOT/'.local/parte3/integral-deps'))
        import pika
        info=next(x for x in runtime.container_infos(c['instance']) if x['Config']['Labels']['com.docker.compose.service']=='rabbitmq')
        host=info['NetworkSettings']['Networks']['axion-parte3-'+c['instance']+'-backend']['IPAddress']
        conn=pika.BlockingConnection(pika.ConnectionParameters(host,5672,'axion',pika.PlainCredentials('consumer',c['secrets']['rabbit']),heartbeat=30,socket_timeout=3,stack_timeout=5,blocked_connection_timeout=5))
        try:
            ch=conn.channel();queue='axion.ventas.notificaciones.dlq';depth=ch.queue_declare(queue,passive=True).method.message_count
            if action=='publish':
                ch.confirm_delivery();ch.basic_publish('',queue,payload,pika.BasicProperties(content_type='text/plain',delivery_mode=2,message_id=str(uuid.uuid4())),mandatory=True)
                return ch.queue_declare(queue,passive=True).method.message_count
            if action=='read':
                method,props,body=ch.basic_get(queue,auto_ack=False)
                if method is None or body!=payload or props.delivery_mode!=2:raise AssertionError('Cold broker persistent payload not preserved')
                ch.basic_ack(method.delivery_tag);return True
            return depth
        finally:
            if conn.is_open:conn.close()
    def tearDown(self):
        # A failed case must not occupy the approved ports for later controls.
        for name in self.names.values():self.stop_name(name)
    @classmethod
    def tearDownClass(cls):
        for name in cls.names.values():cls.stop_name(name)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
