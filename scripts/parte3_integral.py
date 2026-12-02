"""T16 serial campaign. Real executions and retained failed runs, never a receipt-only PASS."""
import fcntl,hashlib,json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'.local/parte3/recovery-20261117'

def main():
    os.umask(0o077);out=BASE/('integral-campaign-'+str(time.time_ns()));out.mkdir(mode=0o700,parents=True)
    env=dict(os.environ,DOTNET_ROOT='/home/ray/.dotnet',DOTNET_PROCESSOR_COUNT='2',DOTNET_GCHeapHardLimit='0x20000000',MSBUILDDISABLENODEREUSE='1')
    env['PATH']=env['DOTNET_ROOT']+'/bin:'+env['DOTNET_ROOT']+':'+env['PATH']
    env.setdefault('AXION_SCRATCH','/home/ray/.hermes/cache/scratch/axion-parte3-recovery-20261117');env['NUGET_PACKAGES']=env['AXION_SCRATCH']+'/packages'
    env['TMPDIR']=env['AXION_SCRATCH']
    env['DOTNET_CLI_HOME']=env['AXION_SCRATCH']+'/dotnet-home'
    env['NUGET_HTTP_CACHE_PATH']=env['AXION_SCRATCH']+'/nuget-http'
    import parte3_verify as proof
    before=proof.source_snapshot();steps=[]
    def record():
        (out/'progress.json').write_text(json.dumps({'scope':'T16 execution in progress, not approval','before':before,'steps':steps},indent=2))
    # Child runners own serial.lock for each batch. Separate campaign ownership
    # prevents recursive lock deadlock and disallows two concurrent T16 owners.
    with (BASE/'integral-campaign.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        commands=[
          ('full-solution-build',['dotnet','build','test.slnx','--disable-build-servers','-m:1','-p:UseSharedCompilation=false']),
          ('bootstrap-unit',['python3','-m','unittest','discover','-s','tests/bootstrap','-p','test_*.py','-v']),
          ('original-python-tools',['python3','-m','unittest','discover','-s','tests/e2e/scripts','-p','test_esquema_a_mermaid.py','-v']),
          ('new-dotnet-all',['python3','scripts/parte3_new_dotnet.py']),
          ('original-candidate-2093',['python3','scripts/parte3_verify.py','--suite','candidate']),
          ('installation-real',['python3','-m','unittest','discover','-s','tests/bootstrap/install','-p','test_*.py','-v']),
        ]
        for name in ['composed_bootstrap','process_boundaries','transport_composition','transport_recovery','sale_boundaries','replay_leases','upgrade_copy','journey','runtime_provenance']:
            commands.append((name,['python3','tests/integral/test_'+name+'.py']))
        commands.extend([
          ('full-ui-original-browser',['python3','scripts/parte3_ui_campaign.py']),
          ('current-tailnet-up',['python3','scripts/axion.py','up','--instance','tailnet','--profile','demo','--source','build','--tailnet','--builder',env.get('AXION_BUILDER','axion-parte3-owned-build-20261117')]),
          ('current-tailnet-security',['python3','scripts/parte3_verify.py','--task','T14']),
          ('current-tailnet-distribution',['python3','scripts/parte3_verify.py','--task','T15']),
        ])
        for name,command in commands:
            start=time.monotonic();log=out/(name+'.log');print(name+' starting',flush=True)
            with log.open('x') as stream:p=subprocess.run(command,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT)
            steps.append({'name':name,'command':command,'exit_code':p.returncode,'seconds':time.monotonic()-start,'log':str(log),'sha256':hashlib.sha256(log.read_bytes()).hexdigest()});record();print(name+' exit='+str(p.returncode),flush=True)
        after=proof.source_snapshot();integrity=proof.check_originals();failures=[x['name'] for x in steps if x['exit_code']]
        result={'scope':'author T16 execution, independent review/global publication/device acceptance excluded','steps':steps,'failures':failures,'before':before,'after':after,'sourceUnchanged':before['sha256']==after['sha256'],'original_integrity':integrity,'status':'failed' if failures or integrity['differences'] or before['sha256']!=after['sha256'] else 'execution-passed-needs-matrix-audit'}
        (out/'receipt.json').write_text(json.dumps(result,indent=2));print(json.dumps({'receipt':str(out/'receipt.json'),'failures':failures,'sourceUnchanged':result['sourceUnchanged']}),flush=True)
        return int(bool(failures or integrity['differences'] or not result['sourceUnchanged']))
if __name__=='__main__':raise SystemExit(main())
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
