"""Registered T14/T15 execution; every receipt comes from actual commands/cases."""
import json,os,subprocess,sys,time,hashlib,ssl,shutil
from pathlib import Path
from parte3 import runtime
from parte3.config import load,private_write,ConfigError
from parte3.receipts import read_trx,read_unittest,write_receipt
from parte3.tailnet import discover,ResolvedHTTPS,request
ROOT=runtime.ROOT

def bounded(command,env,browser=False):
    options=['MemoryHigh=1400M','MemoryMax=2200M','CPUQuota=120%','TasksMax=256'] if browser else ['MemoryHigh=1800M','MemoryMax=2800M','CPUQuota=150%','TasksMax=512']
    return ['systemd-run','--user','--quiet','--wait','--pipe',*sum((['-p',v] for v in options),[]),'-p','WorkingDirectory='+str(ROOT),'env',*[(k+'='+v) for k,v in env.items() if k in ('PATH','DOTNET_ROOT','NUGET_PACKAGES','DOTNET_PROCESSOR_COUNT','DOTNET_GCHeapHardLimit','DOCKER_CONTEXT','DOCKER_CONFIG','AXION_BUILDER','NODE_PATH','TMPDIR','AXION_SCRATCH','DOTNET_CLI_HOME','NUGET_HTTP_CACHE_PATH','AXION_DEMO_PASSWORD_FILE')],*command]

def run(phase,env):
    out=ROOT/'.local/parte3/recovery-20261117'/(phase+'-runtime-'+str(time.time_ns()));out.mkdir(mode=0o700)
    cases=[];steps=[];sources=None
    def execute(name,command,trx=None,browser=False,parse=True):
        log=out/(name+'.log')
        with log.open('wb') as stream:p=subprocess.run(command,env=env,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
        log.chmod(0o600)
        current=read_trx(trx) if trx and trx.exists() else read_unittest(log.read_text(errors='replace')) if parse else []
        steps.append({'name':name,'command':command,'exit_code':p.returncode,'log':str(log),'sha256':hashlib.sha256(log.read_bytes()).hexdigest(),'cases':current})
        cases.extend(current)
        print(name+': exit='+str(p.returncode)+', cases='+str(len(current)),flush=True)
        if p.returncode or parse and not current:raise ConfigError(name+' failed; inspect '+str(log))
        return current
    error=None
    try:
        from parte3_verify import check_originals,source_snapshot
        frozen=check_originals()
        if frozen['differences']:raise ConfigError('Frozen inputs changed.')
        sources=source_snapshot()
        if phase=='T14':
            execute('tailnet-config',[sys.executable,'-m','unittest','discover','-s','tests/bootstrap','-p','test_tailnet_config.py','-v'])
            for name,project,selector in [('security','Parte3Tests','FullyQualifiedName~OpenSource1.Parte3Tests.Security.'),('original-security','SmokeTests','FullyQualifiedName~OpenSource1.SmokeTests.Application.Security.ProductionHttpSecurityTests.|FullyQualifiedName~OpenSource1.SmokeTests.Blazor.NavMenuTests.')]:
                trx=out/(name+'.trx')
                command=['dotnet','test',f'tests/OpenSource1.{project}/OpenSource1.{project}.csproj','--disable-build-servers','-m:1','-p:UseSharedCompilation=false','--filter',selector,'--logger','trx;LogFileName='+trx.name,'--results-directory',str(out)]
                execute(name,bounded(command,env),trx=trx)
            configpath=ROOT/'.local/parte3/instances/tailnet/instance.json'
            browserout=out/'browser'
            execute('real-https-browser',bounded(['node','tests/e2e/parte3-tailnet-security.mjs',str(configpath),str(browserout)],env,True),parse=False)
            receipt=json.loads((browserout/'receipt.json').read_text());cases.extend(receipt['cases'])
            if not receipt['cases'] or any(c['outcome']!='Passed' for c in receipt['cases']):raise ConfigError('HTTPS browser assertions failed.')
            before=discover();config=load(configpath.parent.parent,'tailnet')
            serve_before=json.loads(runtime.docker(['exec',before['container'],'tailscale','serve','status','--json']).stdout)
            runtime.docker(['restart',before['container']])
            deadline=time.monotonic()+60;after=None
            while time.monotonic()<deadline:
                try:after=discover();break
                except ConfigError:time.sleep(1)
            if after!=before:raise ConfigError('Node restart changed identity/metadata.')
            serve_after=json.loads(runtime.docker(['exec',before['container'],'tailscale','serve','status','--json']).stdout)
            if serve_after!=serve_before:raise ConfigError('Node Serve configuration was not persistent.')
            gateway=next(x['Id'] for x in runtime.container_infos('tailnet') if x['Config']['Labels']['com.docker.compose.service']=='gateway')
            runtime.docker(['restart',gateway])
            time.sleep(2)
            certificate=[]
            for port in (443,8443):
                conn=ResolvedHTTPS(before['fqdn'],port,before['tail_ip']);conn.connect();cert=conn.sock.getpeercert();conn.close()
                if ssl.cert_time_to_seconds(cert['notAfter'])<=time.time():raise ConfigError('Expired TLS certificate.')
                certificate.append({'port':port,'subjectAltName':cert.get('subjectAltName'),'issuer':cert.get('issuer'),'notAfter':cert['notAfter']})
            runtime.verify(config,configpath.parent.parent)
            host=json.loads(subprocess.check_output(['tailscale','serve','status','--json']))
            baseline=json.loads((ROOT/'.local/parte3/recovery-20261117/host-serve-before-current.json').read_text())
            if host!=baseline:raise ConfigError('Shared host Serve drifted.')
            private_write(out/'restart-tls.json',json.dumps({'before':before,'after':after,'serveUnchanged':serve_before==serve_after,'hostServeUnchanged':True,'certificate':certificate},indent=2))
            cases.append({'name':'owned_node_restart_same_identity_persistent_serve_real_validated_tls_and_login','outcome':'Passed'})
        elif phase=='T15':
            execute('python-policy',[sys.executable,'-m','unittest','discover','-s','tests/bootstrap','-p','test_*.py','-v'])
            from parte3.installation_provenance import capture_binding,verify_reuse,sha
            reuse=env.get('AXION_RUNTIME_REUSE_INSTALL_RECEIPT')
            if reuse:
                prior=json.loads(Path(reuse).read_text())
                original=verify_reuse(prior,ROOT)
                # Verify availability/identity at the daemon too, not only a JSON claim.
                runtime.locked_image_ids(json.loads((ROOT/'deploy/parte3/images.lock.json').read_text()))
                steps.append({**original,'reused_verified':str(reuse),'reused_receipt_sha256':sha(reuse)})
                cases.extend(original['cases'])
                print('fresh-warm-backup-restore: verified OWN execution epoch, immutable inputs/images and raw log (retained, not rerun)',flush=True)
            else:
                binding=capture_binding(sources,ROOT)
                data=ROOT/'.local/parte3/instances'
                configs_before=set(data.glob('*/instance.json'))
                execute('fresh-warm-backup-restore',[sys.executable,'-m','unittest','discover','-s','tests/bootstrap/install','-p','test_runtime_install.py','-v'])
                if capture_binding(sources,ROOT)!=binding:raise ConfigError('Installation input/image drift during execution.')
                configs=sorted(set(data.glob('*/instance.json'))-configs_before)
                if not configs:raise ConfigError('Actual installation created no owned config evidence.')
                binding['configurations']=[{'path':str(p),'sha256':sha(p)} for p in configs]
                steps[-1]['installationBinding']=binding
                verify_reuse({'source_manifest':sources,'steps':[steps[-1]]},ROOT)
            execute('images-canary-real-private-audit',bounded([sys.executable,'scripts/parte3_image_audit.py','--instance','tailnet','--builder',env['AXION_BUILDER']],env),parse=False)
            audit_result=json.loads((out/'images-canary-real-private-audit.log').read_text().splitlines()[-1]);audit=json.loads(Path(audit_result['receipt']).read_text())
            if audit['failures']:raise ConfigError('Image audit failed.')
            for r in audit['reports']:cases.append({'name':'actual_image_audit_'+r['kind']+'_'+r.get('service','context')+'_'+r.get('stage',''),'outcome':'Passed'})
            packet=out/'runtime-package';packet.mkdir()
            shutil.copytree(ROOT/'scripts/parte3',packet/'scripts/parte3',ignore=shutil.ignore_patterns('__pycache__'))
            for name in ('axion.py','parte3_verify.py'):shutil.copy2(ROOT/'scripts'/name,packet/'scripts'/name)
            shutil.copytree(ROOT/'deploy/parte3',packet/'deploy/parte3');shutil.copy2(ROOT/'docker-compose.parte3.yml',packet/'docker-compose.parte3.yml')
            binpath=out/'portable-bin';binpath.mkdir();(binpath/'docker').symlink_to(shutil.which('docker'))
            portable={**env,'PATH':str(binpath)}
            log=out/'portable-runtime.log'
            with log.open('wb') as stream:
                p=subprocess.run([sys.executable,str(packet/'scripts/parte3_verify.py'),'--installation','--instance','tailnet','--data-dir',str(ROOT/'.local/parte3/instances')],env=portable,stdout=stream,stderr=subprocess.STDOUT)
            if p.returncode:raise ConfigError('Portable runtime verify failed; inspect '+str(log))
            cases.append({'name':'runtime_package_verify_without_sdk_node_git_or_campaign','outcome':'Passed'})
            clean_target='registry-'+format(time.time_ns(),'x')
            p=subprocess.run([sys.executable,str(packet/'scripts/axion.py'),'up','--instance',clean_target,'--source','registry','--profile','demo'],env=portable,capture_output=True)
            private_write(out/'registry-pending.log',(p.stdout+p.stderr).decode())
            if p.returncode==0 or (packet/'.local/parte3/instances'/clean_target).exists():raise ConfigError('Registry pending must fail before instance creation.')
            cases.append({'name':'unpublished_registry_refused_without_sdk_build_fallback_or_instance_creation','outcome':'Passed'})
        else:raise ConfigError('Unknown runtime phase.')
    except Exception as exception:
        error=str(exception) if isinstance(exception,ConfigError) else type(exception).__name__
        print('FAILED: '+error,flush=True)
    payload={'phase':phase,'source_manifest':sources,'steps':steps,'cases':cases,'errors':[error] if error else [],'exit_code':1 if error else 0,'output':str(out)}
    private_write(out/'receipt.json',json.dumps(payload,indent=2)+'\n')
    write_receipt(ROOT/'.local/parte3/recovery-20261117/receipts',phase+'-runtime',payload)
    print('runtime receipt: '+str(out/'receipt.json'),flush=True)
    return 1 if error else 0
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
