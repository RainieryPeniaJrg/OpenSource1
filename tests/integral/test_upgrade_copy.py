"""Actual cold copy upgrade. Never starts, stops or writes axion-parte2 originals."""
import hashlib,json,os,secrets,shutil,socket,subprocess,sys,tarfile,time,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from lab import ROOT,DATA,BASE,Lab,wait,http,psycopg,q
from parte3 import runtime,backup
from parte3.config import create,private_write,instance_dir
PYTHON='sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df'

def create_copy_network(tag,suffix,internal=False):
    name=tag+'-'+suffix
    subnet=runtime.choose_subnet(name)
    runtime.docker(['network','create',*(['--internal'] if internal else []),'--subnet',subnet,'--label','axion.parte3.owner='+tag,name])
    return name

def run():
    os.umask(0o077);tag='ug-'+uuid.uuid4().hex[:12];out=BASE/(tag+'-cold-upgrade');out.mkdir(mode=0o700);payload=out/'private-backup';payload.mkdir(mode=0o700)
    original=json.loads(runtime.docker(['inspect','axion-parte2-postgres-1','axion-parte2-api-1','axion-parte2-blazor-1']).stdout)
    assert all(x['Config']['Labels']['com.docker.compose.project']=='axion-parte2' and not x['State']['Running'] for x in original)
    pg,api,web=original
    volumes=[m['Name'] for x in (pg,web) for m in x['Mounts'] if m['Type']=='volume']
    assert set(volumes)=={'axion-parte2_parte2-postgres','axion-parte2_parte2-uploads','axion-parte2_parte2-keys'}
    def no_writers():
        ids=runtime.docker(['ps','-q']).stdout.decode().split()
        xs=json.loads(runtime.docker(['inspect',*ids]).stdout) if ids else []
        assert not any(m.get('Name') in volumes for x in xs for m in x['Mounts']),'original volume has a running user'
    no_writers();private_write(payload/'original-config.json',json.dumps(original))
    def helper(volume,args,stdin=None):
        return runtime.docker(['run','--rm','--pull=never','--network','none','--memory','256m','--cpus','0.5','--pids-limit','64','--read-only','--cap-drop','ALL','--cap-add','DAC_OVERRIDE','--cap-add','CHOWN','--cap-add','FOWNER','--security-opt','no-new-privileges:true','--label','axion.parte3.owner='+tag,'--label','axion.parte3.scope=cold-copy','--mount','type=volume,src='+volume+',dst=/source,readonly','--mount','type=bind,src='+str(ROOT/'tests/integral')+',dst=/probe,readonly',PYTHON,*args],stdin=stdin)
    manifests={};tars={}
    for volume in volumes:
        no_writers();before=json.loads(helper(volume,['python3','-B','/probe/cold_manifest.py','/source']).stdout)
        archive=payload/(volume+'.tar');archive.write_bytes(helper(volume,['tar','--numeric-owner','-cpf','-','-C','/source','.']).stdout)
        after=json.loads(helper(volume,['python3','-B','/probe/cold_manifest.py','/source']).stdout)
        assert before==after,'original changed during cold copy';manifests[volume]=before;tars[volume]=archive
    private_write(payload/'source-manifests.json',json.dumps(manifests,indent=2))
    # Cluster state read is explicitly readonly; recovery, if needed, happens ONLY in the copy.
    control=runtime.docker(['run','--rm','--network','none','--memory','128m','--cpus','0.5','--pids-limit','32','--read-only','--cap-drop','ALL','--cap-add','DAC_OVERRIDE','--mount','type=volume,src='+volumes[0]+',dst=/source,readonly','--entrypoint','pg_controldata',pg['Image'],'/source']).stdout.decode()
    private_write(out/'original-pg-control.log',control)
    key=out/'backup-key';private_write(key,secrets.token_urlsafe(64));plain=out/'cold.tar'
    with tarfile.open(plain,'w') as tar:tar.add(payload,arcname='payload')
    encrypted=out/'cold.tar.enc';backup.run_cipher(['-salt','-pass','file:'+str(key),'-in',str(plain),'-out',str(encrypted)]);encrypted.chmod(0o600)
    net=create_copy_network(tag,'cold',internal=True)
    copied=tag+'-pgdata';runtime.docker(['volume','create','--label','axion.parte3.owner='+tag,copied])
    runtime.docker(['run','--rm','-i','--network','none','--memory','256m','--cpus','0.5','--pids-limit','64','--cap-drop','ALL','--cap-add','DAC_OVERRIDE','--cap-add','CHOWN','--cap-add','FOWNER','--mount','type=volume,src='+copied+',dst=/copy',PYTHON,'tar','--numeric-owner','-xpf','-','-C','/copy'],stdin=tars['axion-parte2_parte2-postgres'].read_bytes())
    def volume_manifest(volume):return json.loads(helper(volume,['python3','-B','/probe/cold_manifest.py','/source']).stdout)
    assert volume_manifest(copied)==manifests['axion-parte2_parte2-postgres'],'physical restored copy differs before start'
    pe=dict(x.split('=',1) for x in pg['Config']['Env']);ae=dict(x.split('=',1) for x in api['Config']['Env'])
    def connparts(text):return {k.strip().lower():v for k,v in (x.split('=',1) for x in text.split(';') if '=' in x)}
    olddb=[connparts(ae['ConnectionStrings__'+key])['database'] for key in ('DefaultConnection','IdentityConnection')]
    private_write(out/'pg-password',pe['POSTGRES_PASSWORD'])
    pgid=runtime.docker(['run','-d','--pull=never','--name',tag+'-cold-pg','--network',net,'--network-alias','postgres','--memory','384m','--cpus','1','--pids-limit','128','--label','axion.parte3.owner='+tag,'--mount','type=volume,src='+copied+',dst=/var/lib/postgresql/data','--mount','type=bind,src='+str(out/'pg-password')+',dst=/run/pg-password,readonly',pg['Image']]).stdout.decode().strip()
    legacy_api=None;target=None;report={}
    try:
        info=lambda:json.loads(runtime.docker(['inspect',pgid]).stdout)[0]
        ip=info()['NetworkSettings']['Networks'][net]['IPAddress']
        def connect(db):return psycopg.connect(host=ip,dbname=db,user=pe['POSTGRES_USER'],password=pe['POSTGRES_PASSWORD'],autocommit=True,connect_timeout=3)
        def ready():
            try:
                with connect(olddb[0]) as c:return c.execute('SELECT 1').fetchone()[0]==1
            except psycopg.Error:return False
        wait(ready,60,'cold copy PostgreSQL recovery')
        def snapshot(db):
            result={}
            with connect(db) as c:
                for t, in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename"):
                    cols=[r[0] for r in c.execute('SELECT column_name FROM information_schema.columns WHERE table_schema=\'public\' AND table_name=%s ORDER BY ordinal_position',(t,))]
                    text=c.execute(q.SQL("SELECT coalesce(jsonb_agg(to_jsonb(t) ORDER BY to_jsonb(t)::text COLLATE \"C\")::text,'[]') FROM {} t").format(q.Identifier(t))).fetchone()[0]
                    result[t]={'columns':cols,'count':len(json.loads(text)),'sha256':hashlib.sha256(text.encode()).hexdigest()}
            return result
        baseline={db:snapshot(db) for db in olddb};private_write(out/'baseline-data.json',json.dumps(baseline,indent=2))
        # First run the exact OLD API image against the restored old DBs, no seed/migrate.
        with socket.socket() as s:s.bind(('127.0.0.1',0));oldport=s.getsockname()[1]
        settings={'ConnectionStrings':{k:ae['ConnectionStrings__'+k].replace(connparts(ae['ConnectionStrings__'+k])['host'],'postgres') for k in ('DefaultConnection','IdentityConnection')},'Database':{'ApplyMigrationsOnStartup':False,'RecreateOnPendingModelChangesInDevelopment':False},'UserSeed':{'Enabled':False,'ResetPasswords':False},'Jwt':{k:ae['Jwt__'+k] for k in ('SigningKey','Issuer','Audience')},'AllowedHosts':'api;127.0.0.1;localhost','Cors':{'AllowedOrigins':['http://localhost:'+str(oldport)]},'ReverseProxy':{'KnownProxies':[]}}
        private_write(out/'old-api.json',json.dumps(settings))
        legacy_api=runtime.docker(['run','-d','--pull=never','--network',net,'--memory','384m','--cpus','1','--pids-limit','128','--label','axion.parte3.owner='+tag,'--read-only','--tmpfs','/tmp:size=32m','--tmpfs','/app/logs:size=16m','--tmpfs','/app/storage:size=16m','-p',f'127.0.0.1:{oldport}:8080','-e','ASPNETCORE_ENVIRONMENT=Production','-e','ASPNETCORE_URLS=http://+:8080','--mount','type=bind,src='+str(out/'old-api.json')+',dst=/app/appsettings.Production.json,readonly',api['Image']]).stdout.decode().strip()
        # Docker internal network doesn't expose published ports: diagnostic connection goes via own container IP.
        ingress=create_copy_network(tag,'ingress');runtime.docker(['network','connect',ingress,legacy_api])
        def oldready():
            try:return http(oldport,'GET','/api/productos')[0] in (200,401)
            except OSError:return False
        wait(oldready,45,'old image on copied baseline')
        s,b,_=http(oldport,'POST','/api/auth/login',{'userNameOrEmail':'admin','password':ae['UserSeed__DefaultPassword']});assert s==200,'Existing authorized admin login unavailable; no password reset attempted'
        token=json.loads(b)['accessToken'];s,b,_=http(oldport,'GET','/api/reportes/ventas',token=token);assert s==200;report['oldLoginReport']=True
        runtime.docker(['stop',legacy_api])
        dumps={}
        for db in olddb:
            p=runtime.docker(['exec','--user',str(os.getuid()),pgid,'sh','-c','export PGPASSWORD="$(cat /run/pg-password)"; exec pg_dump -h 127.0.0.1 -U "$1" -Fc --no-owner --no-acl "$2"','sh',pe['POSTGRES_USER'],db]);dest=out/(db+'.dump');dest.write_bytes(p.stdout);dumps[db]=dest
        # Restore the real legacy logical snapshot into NEW current-runtime named databases.
        def port():
            with socket.socket() as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]
        c=create(DATA,tag,'base','build',port(),port(),runtime.choose_subnet(tag));root=instance_dir(DATA,tag)
        c['verificationCredentials']={'userNameOrEmail':'admin','password':ae['UserSeed__DefaultPassword']}
        private_write(root/'instance.json',json.dumps(c,indent=2))
        images=runtime.images_for(c,DATA,'build','axion-parte3-owned-build-20261117');runtime.render(c,DATA,images)
        # Original upload/key bytes enter only the NEW target. Ownership is
        # adapted by tar's data filter to this installation UID, never at source.
        for volume,folder in [('axion-parte2_parte2-uploads','uploads'),('axion-parte2_parte2-keys','keys')]:
            destination=root/'storage'/folder
            with tarfile.open(tars[volume]) as tar:tar.extractall(destination,filter='data')
            for name,entry in manifests[volume].items():
                if 'sha256' in entry:assert hashlib.sha256((destination/name).read_bytes()).hexdigest()==entry['sha256']
        runtime.compose(c,DATA,['up','-d','--wait','postgres']);newpg=runtime.compose(c,DATA,['ps','-q','postgres']).stdout.decode().strip()
        for source,dest in zip(olddb,('axion_app','axion_identity')):
            runtime.sql(c,DATA,'postgres','CREATE DATABASE '+dest+' TEMPLATE template0;')
            runtime.docker(['exec','-i',newpg,'sh','-c','export PGPASSWORD="$(cat /run/secrets/db-password)"; exec pg_restore -h 127.0.0.1 -U axion_owner --no-owner --no-acl --exit-on-error -d "$1"','sh',dest],stdin=dumps[source].read_bytes())
        target=Lab(tag);target.c=c;target.root=root;target.refresh()
        def projected():
            allresults={}
            for old,new in zip(olddb,('axion_app','axion_identity')):
                with target.connect(db=new) as conn:
                    result={}
                    for table,entry in baseline[old].items():
                        columns=q.SQL(',').join(q.Identifier(x) for x in entry['columns'])
                        text=conn.execute(q.SQL("SELECT coalesce(jsonb_agg(to_jsonb(t) ORDER BY to_jsonb(t)::text COLLATE \"C\")::text,'[]') FROM (SELECT {} FROM {}) t").format(columns,q.Identifier(table))).fetchone()[0]
                        result[table]={'columns':entry['columns'],'count':len(json.loads(text)),'sha256':hashlib.sha256(text.encode()).hexdigest()}
                    allresults[old]=result
            return allresults
        assert baseline==projected(),'legacy data differs immediately after logical restore'
        runtime.bootstrap(c,DATA,'migrate');after=projected()
        # Migration history intentionally gains additive migrations; every other pre-existing row/column must stay identical.
        for db in olddb:
            for table,entry in baseline[db].items():
                if table!='__EFMigrationsHistory':assert entry==after[db][table],f'Upgrade changed existing data: {db}/{table}'
        runtime.bootstrap(c,DATA,'migrate');assert after==projected(),'second migration changed data'
        runtime.bootstrap(c,DATA,'seed');runtime.bootstrap(c,DATA,'verify');runtime.grant_runtime(c,DATA)
        runtime.compose(c,DATA,['up','-d','--no-build','--wait','--wait-timeout','240',*runtime.SERVICES]);target.refresh()
        # Existing application passwords are preserved even when weaker than NEW installation policy.
        s,b,_=http(c['api_port'],'POST','/api/auth/login',{'userNameOrEmail':'admin','password':ae['UserSeed__DefaultPassword']});assert s==200,'candidate changed existing credentials'
        target.tokens['admin']=json.loads(b)['accessToken'];target.masters();target.json('GET','/api/reportes/ventas')
        sale,_=target.sale();target.wait_effect(sale['eventoId']);report.update(candidateLoginReportSale=True,sale=sale)
        target.record('legacy_upgrade_passed',sourceDatabases=olddb,sourceVolumeHashes={v:hashlib.sha256(json.dumps(m,sort_keys=True).encode()).hexdigest() for v,m in manifests.items()},sale=sale)
        saved=backup.backup(c,DATA);report['upgradedBackup']=saved;roundtrip=target.snapshot(integration=True)
        restored_name=tag+'-restore'
        restored=backup.restore(c,DATA,saved['archive'],restored_name)
        restored_lab=Lab(restored_name);restored_lab.c=__import__('parte3.config',fromlist=['load']).load(DATA,restored_name);restored_lab.root=instance_dir(DATA,restored_name);restored_lab.refresh()
        try:
            assert roundtrip==restored_lab.snapshot(integration=True),'upgraded backup restore changed database data'
            s,b,_=http(restored_lab.c['api_port'],'POST','/api/auth/login',{'userNameOrEmail':'admin','password':ae['UserSeed__DefaultPassword']});assert s==200
            restored_lab.tokens['admin']=json.loads(b)['accessToken'];restored_lab.masters();restored_lab.json('GET','/api/reportes/ventas')
            after_restore_sale,_=restored_lab.sale();restored_lab.wait_effect(after_restore_sale['eventoId']);report['restore']=restored;report['restoredSale']=after_restore_sale
        finally:restored_lab.close()
        report['legacyPasswordPreserved']=True
        for volume in volumes:assert volume_manifest(volume)==manifests[volume]
        no_writers();report.update(sourceUnchanged=True,coldArchive=str(encrypted),coldArchiveSha256=hashlib.sha256(encrypted.read_bytes()).hexdigest(),physicalCopyVerified=True,scope='real axion-parte2 cold copy, current upgrade and upgraded backup restore to NEW target; originals unchanged')
        private_write(out/'receipt.json',json.dumps(report,indent=2));print(json.dumps({'receipt':str(out/'receipt.json'),'sourceUnchanged':True}))
    finally:
        if (instance_dir(DATA,tag+'-restore')/'instance.json').exists():
            restored_config=__import__('parte3.config',fromlist=['load']).load(DATA,tag+'-restore');runtime.stop(restored_config,DATA)
        if target:target.close()
        for cid in (legacy_api,pgid):
            if cid:
                x=json.loads(runtime.docker(['inspect',cid]).stdout)[0];assert x['Config']['Labels']['axion.parte3.owner']==tag
                p=runtime.docker(['logs',cid],check=False);(out/(cid[:12]+'.log')).write_bytes(p.stdout+p.stderr);runtime.docker(['stop',cid],check=False)
        no_writers()

if __name__=='__main__':run()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
