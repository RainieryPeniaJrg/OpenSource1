"""Serial, local UI campaign. Builds and proves the current dirty candidate.
No commit/publication/Tailscale operations. Keeps private logs, lab data and failures.
Run under the agreed resource limits with scoped Docker/.NET environment.
"""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'.local/parte3/recovery-20261117'

def main():
    os.umask(0o077)
    out=BASE/('ui-final-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S'))
    out.mkdir(parents=True,mode=0o700)
    env=dict(os.environ,DOTNET_PROCESSOR_COUNT='2',DOTNET_GCHeapHardLimit='0x20000000',NUGET_PACKAGES=str(Path(os.environ['AXION_SCRATCH'])/'packages'))
    results=[]
    def run(name,command,environment=None):
        start=time.monotonic()
        with (out/(name+'.log')).open('x') as log:
            p=subprocess.run(command,cwd=ROOT,env=environment or env,stdout=log,stderr=subprocess.STDOUT)
        item={'name':name,'command':command,'exit_code':p.returncode,'seconds':time.monotonic()-start,'log':str(out/(name+'.log'))}
        results.append(item)
        (out/'progress.json').write_text(json.dumps(results,indent=2))
        print(name,'exit=',p.returncode,flush=True)
        return p.returncode
    manifests=[]
    for i in range(2):
        if run('assets-repro-'+str(i),['npm','--prefix','src/OpenSource1.Blazor','run','build']):return 1
        manifests.append({str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'src/OpenSource1.Blazor/wwwroot').rglob('*') if p.is_file()})
    (out/'asset-repro.json').write_text(json.dumps({'identical':manifests[0]==manifests[1],'outputs':manifests},indent=2))
    if manifests[0]!=manifests[1]:raise RuntimeError('assets not reproducible')
    if run('web-build',['dotnet','build','src/OpenSource1.Blazor/OpenSource1.Blazor.csproj','--disable-build-servers','-m:1','-p:UseSharedCompilation=false']):return 1
    run('new-frontend-dotnet',['dotnet','test','tests/OpenSource1.Parte3Tests/OpenSource1.Parte3Tests.csproj','--disable-build-servers','-m:1','-p:UseSharedCompilation=false','--filter','FullyQualifiedName~Frontend','--logger','trx;LogFileName=frontend.trx','--results-directory',str(out/'frontend')])
    run('original-ui-dotnet',['python3','scripts/parte3_original_ui.py'])
    lablog=(out/'lab-controller.log').open('x')
    controller=subprocess.Popen(['python3','scripts/parte3_web_lab.py','--evidence',str(out),'--lifetime','7200'],cwd=ROOT,env=env,stdout=lablog,stderr=subprocess.STDOUT)
    try:
        deadline=time.monotonic()+120
        statefiles=[]
        while time.monotonic()<deadline:
            statefiles=list(out.glob('ui-lab-*/state.json'))
            if statefiles:break
            if controller.poll() is not None:raise RuntimeError('lab exited; inspect controller log')
            time.sleep(.2)
        if len(statefiles)!=1:raise RuntimeError('owned lab did not reach readiness')
        private=statefiles[0].parent
        (BASE/'final-ui-lab-pointer.json').write_text(json.dumps({'private':str(private),'campaign':str(out),'controller_pid':controller.pid},indent=2))
        ui_env=dict(env,AXION_UI_LAB=str(private))
        for task in ['T10','T11','T12','T13']:
            run(task,['python3','scripts/parte3_verify.py','--task',task],ui_env)
        run('original-browser-main',['python3','scripts/parte3_original_browser.py','--state',str(private),'--phase','main'],ui_env)
        (private/'api-down.request').write_text('controlled own API outage requested by UI campaign\n')
        deadline=time.monotonic()+30
        while not (private/'api-down.json').exists():
            if time.monotonic()>deadline:raise RuntimeError('no real outage attestation')
            time.sleep(.2)
        run('original-browser-api-down',['python3','scripts/parte3_original_browser.py','--state',str(private),'--phase','api-down'],ui_env)
        import parte3_verify as proof
        integrity=proof.check_originals()
        result={'scope':'UI local only, not complete Parte3/T14-T18','results':results,'original_integrity':integrity,
                'private_lab':str(private),'asset_reproducible':manifests[0]==manifests[1],'source_manifest':proof.source_snapshot(),
                'failures':[r['name'] for r in results if r['exit_code']]}
        (out/'receipt.json').write_text(json.dumps(result,indent=2))
        # Preserve exact executed helpers/config and current runtime identities privately.
        sources={}
        for p in [ROOT/'scripts/parte3_ui_campaign.py',ROOT/'scripts/parte3_ui_verify.py',ROOT/'scripts/parte3_web_lab.py',ROOT/'scripts/parte3_original_ui.py',ROOT/'scripts/parte3_original_browser.py',*list((ROOT/'tests/e2e').glob('parte3*'))]:
            if p.is_file():
                target=out/'executed-harness'/p.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(p.read_bytes());sources[str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
        (out/'executed-harness-sha256.json').write_text(json.dumps(sources,indent=2))
        print(json.dumps({'receipt':str(out/'receipt.json'),'failures':result['failures'],'integrity_differences':integrity['differences'],'private':str(private)}),flush=True)
        return int(bool(result['failures'] or integrity['differences']))
    finally:
        for state in out.glob('ui-lab-*/state.json'):(state.parent/'close.request').write_text('campaign ended, data and evidence retained\n')
        try:controller.wait(timeout=30)
        except subprocess.TimeoutExpired:print('Supervisor still closing; do not claim shutdown',flush=True)
        lablog.close()

if __name__=='__main__':
    raise SystemExit(main())
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
