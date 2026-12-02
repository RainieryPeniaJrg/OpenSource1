"""Current-candidate global gate. Serial execution; external approval is never inferred.

Run only via parte3_verify.py --suite all. No publishing, baseline reconstruction,
all/T16 recursion or inherited serial.lock. Raw evidence remains private/durable.
"""
from collections import Counter
import fcntl,hashlib,json,os,re,subprocess,sys,time
from pathlib import Path
from parte3.receipts import read_trx,read_unittest,validate_execution,reconcile_discovery,sha256,verify_baseline
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'.local/parte3/recovery-20261117'
WORK=ROOT/'.superpowers/sdd/2026-11-12-parte3-implementacion-integral'
EXTERNAL=[{'id':x,'status':'PENDING'} for x in ('independent-T18-review','legal-MediatR13-RPL1.5-distribution','GHCR-write-packages','new-publication-digests-visibility','anonymous-pull-clean-registry-install','Ray-device-acceptance')]

def ref(path):return {'path':str(Path(path).resolve()),'sha256':sha256(Path(path))}
def load(path):return json.loads(Path(path).read_text())
def checked(reference):
    path=Path(reference['path']);path=path if path.is_absolute() else ROOT/path
    if sha256(path)!=reference['sha256']:raise RuntimeError('Evidence hash mismatch: '+str(path))
    return path

def references(value):
    """Read exact native referenced bytes, not only a green summary/count."""
    found=[]
    def walk(v):
        if isinstance(v,list):
            for x in v:walk(x)
        elif isinstance(v,dict):
            if isinstance(v.get('path'),str) and re.fullmatch('[a-f0-9]{64}',str(v.get('sha256',''))):found.append(ref(checked(v)))
            for name,key in [('log','log_sha256'),('log','sha256')]:
                if isinstance(v.get(name),str) and re.fullmatch('[a-f0-9]{64}',str(v.get(key,''))):found.append(ref(checked({'path':v[name],'sha256':v[key]})))
            for x in v.values():walk(x)
    walk(value);return list({x['path']:x for x in found}.values())

def source_component(source,current,prefixes):
    old=load(checked(source))['files'];now=load(checked(current))['files']
    selected=lambda files:{k:v['sha256'] for k,v in files.items() if k.startswith(prefixes)}
    a,b=selected(old),selected(now)
    if not a or a!=b:raise RuntimeError('Retained executed .NET source/component set differs from current candidate.')
    return {'source':source,'current':current,'unchangedFiles':len(a),'prefixes':prefixes}

def retained_dotnet(current,out):
    """Compose only unchanged .NET source and actual currently built assembly IDs.
    Python/CLI installation is NOT covered by these old TRX; it executes below.
    """
    receipts=[];identities=[];bindings=[]
    original=BASE/'receipts/20261118T014910914188Z-candidate-original-summary.json';r=load(original)
    receipts.append(ref(original));receipts.extend(references(r))
    bindings.append(source_component(r['source_manifest'],current,('src/','tests/OpenSource1.SmokeTests/')))
    assembly=ROOT/'tests/OpenSource1.SmokeTests/bin/Debug/net10.0/OpenSource1.SmokeTests.dll'
    if sha256(assembly)!=r['assembly_sha256']:raise RuntimeError('Current original assembly differs from executed assembly; rerun --suite candidate required.')
    owners=r['classes'];actual=[];parts={}
    for p in sorted((BASE/'receipts').glob('*-candidate-original-*.json')):
        if p.name>=original.name or not re.search(r'-candidate-original-\d+\.json$',p.name):continue
        part=load(p)
        if part.get('source_manifest')!=r['source_manifest'] or not part.get('cases'):continue
        owner=part['cases'][0]['name'].split('(',1)[0].rsplit('.',1)[0]
        if owner in owners:parts[owner]=(p,part)
    if set(parts)!=set(owners) or len(parts)!=184:raise RuntimeError('Original partitions missing/extra.')
    for owner,(p,part) in sorted(parts.items()):
        receipts.append(ref(p));receipts.extend(references(part))
        trxs=[checked(a) for a in part['artifacts'] if a['path'].endswith('.trx')]
        if len(trxs)!=1:raise RuntimeError('Original raw TRX absent/ambiguous.')
        rows=read_trx(trxs[0]);required=[x for x in r['cases'] if x['name'].startswith(owner+'.')]
        if rows!=part['cases'] or validate_execution(part['exit_code'],rows,required) or part['errors']:raise RuntimeError('Original raw identity/outcome mismatch.')
        actual+=rows
    required=load(WORK/'original-cases.json')
    if validate_execution(0,actual,required) or len(actual)!=2093:raise RuntimeError('Original 2093 exact (id,name) reconciliation failed.')
    identities.append({'id':'original-dotnet','classes':184,'cases':actual,'assembly':ref(assembly),'mode':'retained-execution-revalidated-not-rerun'})
    p=BASE/'new-dotnet-partitions-1794963516699765218/receipt.json';n=load(p);receipts.append(ref(p));receipts.extend(references(n))
    bindings.append(source_component(n['before'],current,('src/','tests/OpenSource1.Parte3Tests/')))
    assembly=ROOT/'tests/OpenSource1.Parte3Tests/bin/Debug/net10.0/OpenSource1.Parte3Tests.dll'
    if n['errors'] or sha256(assembly)!=n['assembly_sha256']:raise RuntimeError('New .NET proof/binary differs; rerun parte3_new_dotnet.py required.')
    groups=load(p.parent/'discovered.json');rows=[]
    for i,(owner,names) in enumerate(sorted(groups.items()),1):
        trx=p.parent/f'class-{i}/new.trx';currentrows=read_trx(trx);receipts.append(ref(trx))
        if validate_execution(0,currentrows) or reconcile_discovery(names,currentrows):raise RuntimeError('New .NET discovery/TRX reconciliation failed.')
        rows+=currentrows
    if validate_execution(0,rows,n['cases']):raise RuntimeError('New .NET exact identity mismatch.')
    identities.append({'id':'new-dotnet','classes':len(groups),'cases':rows,'assembly':ref(assembly),'mode':'retained-execution-revalidated-not-rerun'})
    result={'schemaVersion':1,'scope':'Unchanged .NET executed sources + current build assemblies + every raw TRX/log checked; NOT fresh tests','bindings':bindings,'identities':identities,'receipts':receipts}
    target=out/'retained-dotnet.json';target.write_text(json.dumps(result,indent=2)+'\n');return target

def status_for(gates,external,source_unchanged,original_integrity):
    if not gates or any(g['status']!='PASSED' or g['exitCode']!=0 for g in gates) or not source_unchanged or original_integrity['differences']:return 'LOCAL_FAILED',1
    if external:return 'LOCAL_PASSED_EXTERNAL_PENDING',3
    return 'PASSED',0

def verify_ui(records):
    """Exact browser discovery/run identities plus 87 route x viewport x theme."""
    from parte3_original_browser import parse
    originals=[];routes=[];proofs=[]
    for p in records:
        value=load(p)
        if 'expected_count' in value and 'binary_identity' in value:
            expected=parse(load(p.parent/'discovery.json'));actual=parse(load(p.parent/'execution.json'))
            key=lambda rows:Counter((x['id'],x['name']) for x in rows)
            if key(expected)!=key(actual) or any(x['outcome']!='passed' or x['expected']!='passed' for x in actual):raise RuntimeError('Original browser identity loss/skip/failure.')
            for rel,h in value['files'].items():checked({'path':str(p.parent/rel),'sha256':h})
            outage='controlled_outage' in value
            if len(actual)!=(1 if outage else 16):raise RuntimeError('Original browser scope differs from 16+1.')
            if outage and not value['controlled_outage']:raise RuntimeError('Owned outage attestation absent.')
            originals.append({'scope':'api-outage-own-lab' if outage else 'main','cases':actual});proofs.append(ref(p))
        if value.get('records') and value.get('expected')==348:
            rows=[json.loads(line) for line in Path(value['records']).read_text().splitlines()];matrix=load(ROOT/'docs/entregable-parte-3/matriz-ui.json')
            if len(matrix['routes'])!=87 or len(matrix['auxiliary_pages'])!=1:raise RuntimeError('UI matrix not 87+1aux.')
            expected=Counter((r['route'],w,t) for r in matrix['routes'] for w in (375,1440) for t in ('light','dark'))
            observed=Counter((r['route'],r['width'],r['theme']) for r in rows)
            if observed!=expected or any(r['status']!='passed' for r in rows):raise RuntimeError('UI348 identities missing/extra/duplicated/failed.')
            routes=rows;proofs.extend([ref(p),ref(Path(value['records']))])
    if len(originals)!=2 or not routes:raise RuntimeError('Full original16 + separate outage1 + UI348 receipts required.')
    return {'originalBrowser':originals,'routeIdentities':[{k:r[k] for k in ('route','width','theme','status')} for r in routes],'receipts':proofs}

def retained_local_gate(prior_reference,current,name,command):
    """Compose this OWN frozen execution only; affected gates always rerun.

    No search for a current snapshot. The exact prior receipt and before/after
    manifests are hash-checked. Only this wave's unrelated verifier changes may
    differ; runtime, config, binary source and every executed scenario stay fixed.
    """
    if name in ('current-build','exact-original-and-all-new-dotnet','installation-audit-portability','install-test_demo_password_install.py','integral-upgrade_copy','T17-documents-audit'):
        raise RuntimeError('Affected gate requires actual current execution.')
    prior=load(checked(prior_reference))
    if not prior['scope'].startswith('Current candidate LOCAL execution') or not prior['sourceUnchanged'] or prior['sourceBefore']!=prior['sourceAfter'] or prior['originalIntegrity']['differences']:
        raise RuntimeError('Retained gate has no single intact executed source epoch.')
    old=load(checked(prior['sourceBefore']));now=load(checked(current))
    verifier_changes={'scripts/parte3_global.py','scripts/parte3_runtime_campaign.py','scripts/parte3_image_audit.py','tests/integral/test_upgrade_copy.py'}
    def relevant(files):return {p:v for p,v in files.items() if p not in verifier_changes and not p.startswith('tests/bootstrap/test_t18_')}
    if old.get('missing') or now.get('missing') or relevant(old['files'])!=relevant(now['files']):
        raise RuntimeError('Relevant executed source/input set differs; rerun required.')
    matches=[g for g in prior['gates'] if g['id']==name]
    if len(matches)!=1:raise RuntimeError('Retained gate absent/ambiguous.')
    gate=matches[0]
    if gate['command']!=command or gate['status']!='PASSED' or gate['exitCode'] or gate.get('validationExitCode',0) or gate.get('errors') or not gate['receipts']:
        raise RuntimeError('Retained command/outcome/receipts invalid.')
    receipts=[ref(checked(r)) for r in gate['receipts']]
    return {**gate,'operation':'retained actual execution revalidated, NOT rerun','reusedFrom':prior_reference,'sourceBinding':{'executed':prior['sourceBefore'],'current':current,'excludedVerifierFiles':sorted(verifier_changes),'newFocusedUnitTestsExcluded':True},'receipts':[prior_reference,*receipts]}

def run(env):
    import parte3_verify as proof
    from parte3_runtime_campaign import bounded
    from parte3 import runtime
    os.umask(0o077);out=BASE/('global-all-'+str(time.time_ns()));out.mkdir(mode=0o700,parents=True)
    env=dict(env);env.pop('AXION_RUNTIME_REUSE_INSTALL_RECEIPT',None)
    reuse=None
    if env.get('AXION_GLOBAL_REUSE_RECEIPT'):
        reuse={'path':env['AXION_GLOBAL_REUSE_RECEIPT'],'sha256':env['AXION_GLOBAL_REUSE_SHA256']}
        checked(reuse)  # Explicit hash-addressed receipt, never nearest/current snapshot.
    before=proof.source_snapshot();gates=[];external=list(EXTERNAL)
    def record(final=False):
        after=proof.source_snapshot();integrity=proof.check_originals()
        original=load(WORK/'original-working-tree.json');integrity['originalCheckout']={'files':len(original),'differences':verify_baseline(Path(proof.RUN['source']),original)}
        integrity['differences']+=integrity['originalCheckout']['differences']
        status,code=status_for(gates,external,before['sha256']==after['sha256'],integrity)
        a=load(checked(before))['files'];b=load(checked(after))['files'];delta=[p for p in sorted(set(a)|set(b)) if a.get(p)!=b.get(p)]
        value={'schemaVersion':1,'scope':'Current candidate LOCAL execution + explicitly bound retained .NET; independent approval/publication/device excluded','status':status if final else 'RUNNING','globalPassed':status=='PASSED' and final,'sourceBefore':before,'sourceAfter':after,'sourceDifference':delta,'sourceUnchanged':before['sha256']==after['sha256'],'originalIntegrity':integrity,'gates':gates,'externalPending':external,'historicalUnavailable':[{'id':'pristine-184-TRX','status':'UNAVAILABLE','reason':'Historical scratch lost; not a prerequisite or reconstructed proof.'},{'id':'pristine-52-PNG','status':'UNAVAILABLE','reason':'Historical images lost; no fabricated regeneration.'}]}
        (out/('receipt.json' if final else 'progress.json')).write_text(json.dumps(value,indent=2)+'\n');return code
    def execute(name,command,kind='unittest'):
        if reuse and name not in ('current-build','installation-audit-portability','install-test_demo_password_install.py','integral-upgrade_copy','T17-documents-audit'):
            try:
                retained=retained_local_gate(reuse,before,name,command)
                # Release identities are read from the daemon, not merely JSON.
                runtime.locked_image_ids(load(ROOT/'deploy/parte3/images.lock.json'))
                gates.append(retained);record();print(name+' retained actual execution revalidated (NOT rerun)',flush=True);return
            except (RuntimeError,OSError,KeyError) as error:
                print(name+' retained evidence rejected; executing current command: '+str(error),flush=True)
        existing=set(BASE.rglob('receipt.json'))|set(proof.EVIDENCE.glob('*.json'));log=out/(name+'.log');start=time.monotonic()
        print(name+' starting',flush=True)
        # Child entrypoints own their own serial lock; direct commands own it here.
        with (Path(env['TMPDIR'])/'serial.lock').open('a') as serial:
            if kind not in ('runtime','ui','docs'):fcntl.flock(serial,fcntl.LOCK_EX|fcntl.LOCK_NB)
            with log.open('x') as stream:p=subprocess.run(bounded(command,env,browser=kind=='ui'),cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT)
        native=sorted((set(BASE.rglob('receipt.json'))|set(proof.EVIDENCE.glob('*.json')))-existing)
        refs=[ref(log)];cases=read_unittest(log.read_text(errors='replace'));errors=[];ids={}
        try:
            if p.returncode:raise RuntimeError('Command exit '+str(p.returncode))
            for path in native:
                value=load(path);refs.append(ref(path));refs.extend(references(value))
            if kind=='unittest' and validate_execution(0,cases):raise RuntimeError('Nonpassing/empty actual unittest result.')
            if kind=='ui':ids=verify_ui(native)
            if kind=='runtime':
                main=[load(p) for p in native if load(p).get('phase')==command[-1]]
                if not main or any(v['errors'] or not v['cases'] or any(c['outcome']!='Passed' for c in v['cases']) for v in main):raise RuntimeError('Runtime native gate evidence missing/failed.')
                ids={'cases':main[-1]['cases']}
            if kind=='upgrade':
                upgrades=[load(p) for p in native if p.parent.name.endswith('-cold-upgrade')]
                if not upgrades or not all(v.get('sourceUnchanged') and v.get('physicalCopyVerified') and v.get('legacyPasswordPreserved') and v.get('restore',{}).get('restoreTested') for v in upgrades):raise RuntimeError('Real cold upgrade/restore native proof missing.')
            if kind=='docs' and not native:raise RuntimeError('T17 native receipts absent.')
        except Exception as e:errors.append(str(e))
        gates.append({'id':name,'status':'FAILED' if errors else 'PASSED','command':command,'executedCommand':bounded(command,env,browser=kind=='ui'),'exitCode':p.returncode,'validationExitCode':int(bool(errors)),'receipts':list({r['path']:r for r in refs}.values()),'identities':ids or cases,'errors':errors,'seconds':time.monotonic()-start})
        record();print(name+' '+gates[-1]['status']+' exit='+str(gates[-1]['exitCode']),flush=True)
    with (BASE/'integral-campaign.lock').open('a') as ownership:
        fcntl.flock(ownership,fcntl.LOCK_EX|fcntl.LOCK_NB)
        record()  # Persist initial controls even if a later command fails.
        if proof.check_originals()['differences'] or verify_baseline(Path(proof.RUN['source']),load(WORK/'original-working-tree.json')):raise RuntimeError('Frozen/original integrity failure before global execution.')
        execute('current-build',['dotnet','build','test.slnx','--disable-build-servers','-m:1','-p:UseSharedCompilation=false'],'build')
        try:
            p=retained_dotnet(before,out);r=load(p)
            gates.append({'id':'exact-original-and-all-new-dotnet','status':'PASSED','command':[sys.executable,'scripts/parte3_verify.py','--suite','all'],'operation':'parte3_global.retained_dotnet (in-process validation, not test rerun)','validator':ref(Path(__file__)),'exitCode':0,'receipts':[ref(p),*r['receipts']],'identities':r['identities'],'binding':r['bindings']})
        except Exception as e:gates.append({'id':'exact-original-and-all-new-dotnet','status':'FAILED','command':['retained-dotnet-validation'],'exitCode':1,'receipts':[],'errors':[str(e)]})
        record()
        execute('original-python',['python3','-m','unittest','discover','-s','tests/e2e/scripts','-p','test_esquema_a_mermaid.py','-v'])
        execute('live-owned-image-identity',['python3','tests/integral/test_image_identity_fixture.py'])
        # T15 executes ALL root Python tests, seven REAL install cases, final image
        # audits and portable installed-runtime checks. Old unbound installs cannot be reused.
        execute('installation-audit-portability',['python3','scripts/parte3_verify.py','--task','T15'],'runtime')
        for filename in ('test_runtime_collisions.py','test_seed_install.py','test_demo_password_install.py'):
            execute('install-'+filename,['python3','-m','unittest','discover','-s','tests/bootstrap/install','-p',filename,'-v'])
        for name in ('composed_bootstrap','process_boundaries','transport_composition','transport_recovery','sale_boundaries','replay_leases','upgrade_copy','journey','runtime_provenance'):
            execute('integral-'+name,['python3','tests/integral/test_'+name+'.py'],'upgrade' if name=='upgrade_copy' else 'unittest')
        execute('full-ui-original-browser',['python3','scripts/parte3_ui_campaign.py'],'ui')
        execute('current-tailnet-security',['python3','scripts/parte3_verify.py','--task','T14'],'runtime')
        execute('T17-documents-audit',['python3','scripts/parte3_verify.py','--task','T17'],'docs')
        code=record(True)
    print(json.dumps({'receipt':str(out/'receipt.json'),'status':load(out/'receipt.json')['status'],'exitCode':code,'globalPassed':False}),flush=True)
    return code
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
