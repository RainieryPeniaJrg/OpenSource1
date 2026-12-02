"""Admit coordinator native evidence without starting the runner or a fixture."""
import json
import re
from pathlib import Path

INIT='OpenSource1.Parte3Tests.Bootstrap.BootstrapInitTests.InitPostgres_Repetido_ConservaAmbasBasesYDatos'
FIXED='9de7d8dc3bdd93cafc678867892655af6639adb2eba5e8e17a16b3aae49f3f5c'
COMMON=set('after.json before.json discovery.json discovery.log lifecycle.json native-exit.json native-start.json native.log native.trx proof.json protected-after.json protected-before.json'.split())
RUNS={
    'AmpliacionCurrent':('Ampliacion','r1-ampliacion-native-', 'R1-Ampliacion-mechanical-proof-v2-', COMMON|set('host-trace.log modules.json resource-1.json resource-2.json resource-3.json selection.json'.split())),
    'Parte3Init':('Parte3','r1-init-native-', 'R1-Parte3-init-mechanical-proof-', COMMON|{'events.jsonl','docker-events.stderr.log'}),
}


MECHANICAL_EPOCH='1cfdb041b5595770a13caef0a972fc2d75f3738f20fdb3305808f3dc3444ff50'
MECHANICAL_SEALS={
    'AmpliacionCurrent':'2e586f42f2f830409c3b3420be7169bcfc91417581a170938f864a548ceeaeb3',
    'Parte3Init':'548dff2cba13e2f668cdae7fabc68795d356ff8161f95608dfaa645035aecec3',
}
# Only for the sealed executions: the Ampliacion fixtures call Docker
# directly and host managed entry points; Init sends its script to bash in
# PostgreSQL. Neither starts the deployment CLI or regression composer.
MECHANICAL_NON_CONSUMERS=frozenset({
    'scripts/axion.py','scripts/parte3/backup.py','scripts/parte3/config_v2.py',
    'scripts/parte3/runtime_v2.py','scripts/parte3/tailnet.py',
    'scripts/parte3/cliente_regression_applicability.py','scripts/parte3/cliente_regression_evidence.py',
    'scripts/parte3/cliente_regression_resolution.py',
})


def mechanical_projection(run, files, current, execution_inputs, observed, runner_delta):
    """Comparison and positive observation are separate; custody is neither."""
    from .cliente_regression_evidence import require
    require(run in RUNS and observed <= execution_inputs <= files.keys(),
            'Missing mechanical effective edge or wrong run')
    drift={p for p,v in files.items() if current.get(p)!=v}
    non_use=(drift & MECHANICAL_NON_CONSUMERS)-execution_inputs
    if runner_delta or drift-non_use:
        non_use=set()
    return {'covers':observed-drift if not runner_delta else set(),
            'applicability':{'run':run,'changed':sorted(drift),'sourceProvenNonUse':sorted(non_use),
                             'pending':sorted((drift-non_use)|runner_delta),
                             'sharedObserved':sorted(observed),
                             'basis':'RETAINED_MECHANICAL_RUN_NOT_NEW_EXECUTION'}}


def mechanical_focals(root,e,bundle,clr,components):
    from .cliente_regression_evidence import require,digest,identities,native_trx,require_selection
    from .cliente_regression_applicability import EXCLUDED,safe_file
    require(set(bundle)=={'epoch','runs'} and set(bundle['runs'])==set(RUNS),'Incomplete mechanical proof bundle')
    epoch=Path(bundle['epoch']['path']); require(epoch.name=='FINAL.json' and epoch.parent.name=='fix-round-2-resolution'
            and bundle['epoch']['sha256']==MECHANICAL_EPOCH,'Wrong mechanical source epoch')
    frozen=e.json(bundle['epoch'],True)
    require(set(frozen['exclusions'])==EXCLUDED,'Wrong mechanical privacy boundary')
    selected={n for n,v in frozen['selected'].items() if 'sha256' in v}
    fresh={}
    for key,(role,prefix,control,kinds) in RUNS.items():
        refs=bundle['runs'][key]; require(set(refs)=={'proof','seal'},'Wrong mechanical reference schema')
        proof=Path(refs['proof']['path']); folder=proof.parent; rel=folder.relative_to(e.base); parts=rel.parts
        seal=Path(refs['seal']['path'])
        require(len(parts)==4 and parts[:2]==('T5','t6-journey-r1') and re.fullmatch(r'\d{8}_\d{6}_[a-f0-9]{6}',parts[2])
                and epoch.parent.parent==e.base/'T6'/parts[2] and re.fullmatch(prefix+r'\d+',parts[3])
                and proof.name=='proof.json' and seal.parent.parent==e.base and re.fullmatch(control+r'\d{8}',seal.parent.name)
                and seal.name=='seals.json' and refs['seal']['sha256']==MECHANICAL_SEALS[key],
                'Wrong role, root or epoch for mechanical proof')
        doc=json.loads(e.checked(seal,refs['seal']).read_text()); rows=doc['outputs']
        require(len(rows)==len(kinds) and {Path(r['path']) for r in rows}=={folder/n for n in kinds},'Incomplete mechanical seal membership')
        for row in rows:
            p=Path(row['path']);e.checked(p,row)
            require(e.sealed.setdefault(str(p),row['sha256'])==row['sha256'],'Conflicting mechanical seal')
        report=json.loads(e.checked(proof,refs['proof']).read_text()); require(e.sealed[str(proof)]==refs['proof']['sha256'],'Unsealed mechanical proof')
        def load(name):
            require(name in kinds,'Unadmitted mechanical artifact')
            path=folder/name
            return json.loads(e.checked(path,{'sha256':e.sealed[str(path)]}).read_text())
        before,after=load('before.json'),load('after.json'); now=load('native-start.json'); ended=load('native-exit.json'); disc=load('discovery.json')
        field='inputs' if role=='Parte3' else 'sourceAndOutput'; files=before[field]
        source,out,projects=clr[role]; project=f'OpenSource1.{role}Tests'; asm=root/'tests'/project/'bin/Debug/net10.0'/(project+'.dll')
        native={str(p.relative_to(root)) for p in (asm.parent/'runtimes').rglob('*') if p.is_file() and p.suffix in {'.dll','.so'}}
        effective=source|out|native|{str(Path(n).parent/'obj/project.assets.json') for n in projects}
        if role=='Parte3':effective.add('init-postgres.sh')
        required=selected|effective
        require(selected <= files.keys() and not (set(files)|required)&EXCLUDED and before['root']==str(root)
                and {k:v for k,v in before.items() if k!='epochNs'}=={k:v for k,v in after.items() if k!='epochNs'}
                and set(before['noReadExclusions'])==EXCLUDED,'Incomplete mechanical input closure')
        for name,record in files.items():
            if name in selected:require(record==frozen['selected'][name],'Wrong frozen source identity')
        dot=Path('/home/ray/.dotnet'); runner={dot/'dotnet',*(dot/'sdk/10.0.401'/n for n in ('vstest.console.dll','vstest.console.deps.json','vstest.console.runtimeconfig.json'))}
        require(set(before['runner'])=={str(p) for p in runner},'Missing historical mechanical runner edge')
        runner_delta={str(p) for p in runner if not p.is_file() or before['runner'][str(p)]!=
                      ({'sha256':digest(p),'bytes':p.stat().st_size} if role=='Ampliacion' else digest(p))}
        argv=[str(dot/'dotnet'),'vstest',str(asm)]+(['/TestCaseFilter:FullyQualifiedName='+INIT] if role=='Parte3' else [])
        require(disc['argv']==argv+['/ListTests'] and now['argv']==ended['argv']==argv+['/Logger:trx;LogFileName=native.trx','/ResultsDirectory:'+str(folder)]
                and 0<now['pid']==ended['pid'] and ended['exit']==disc['exit']==report['exit']==0
                and disc['endNs']<=now['startNs']<ended['endNs'],'Wrong mechanical execution or selector')
        expected=components['Parte3' if role=='Parte3' else 'AmpliacionCurrent']['cases']; expected=[x for x in expected if role!='Parte3' or x['name']==INIT]
        actual=native_trx(e.sibling(folder,'native.trx'))
        require(len(expected)==len(actual)==report['nativePassed']==(1 if role=='Parte3' else 241)
                and identities(actual)==identities(expected)==identities(report['cases']) and all(r['outcome']=='Passed' for r in report['cases']),'Wrong mechanical case fidelity')
        lines=e.sibling(folder,'discovery.log').read_text().split('The following Tests are available:',1)[1].splitlines()
        require_selection([s.strip() for s in lines if s.startswith('    ')],[x['name'] for x in expected])
        protected=load('protected-before.json'); life=load('lifecycle.json'); run=parts[3].removeprefix(prefix)
        require(protected==load('protected-after.json') and protected['id']==FIXED and not life['errors'],'Protected fixture or observer drift')
        if role=='Ampliacion':
            mapped=load('modules.json')['observedPublicMappedModules']; labels={'axion.ampliacion.owner':'t_9dc00486','axion.ampliacion.run':run}
            require(not ended['observerErrors'] and life['run']==run and len(mapped)>0,'Missing mechanical module observer')
            for target in (asm,asm.parent/'OpenSource1.Cliente.dll'):
                m=mapped[str(target)]; require({k:m[k] for k in ('sha256','bytes')}==files[str(target.relative_to(root))]
                         and m['observedPid']>0 and now['startNs']<=m['observedNs']<=ended['endNs'],'Missing effective CLR module mapping')
            birth=life['birthAndStateSnapshots'][0]; proof_id=birth['id']
            require(set(life['final'])=={proof_id} and FIXED in life['preexistingIdsExcluded'] and proof_id not in life['preexistingIdsExcluded'],'Expected one new stopped native fixture')
            stopped=life['final'][proof_id]
            require(stopped['id']==proof_id and stopped['state']=='exited' and stopped['pid']==0 and birth['labels']==stopped['labels']==labels
                    and birth['state']=='running' and birth['cpu']==10**9,'Wrong Ampliacion native lifecycle')
            component=key
            observed={str(target.relative_to(root)) for target in (asm,asm.parent/'OpenSource1.Cliente.dll')}
        else:
            require(len(life['containers'])==1 and life['volumesCreatedByThisCase']=={},'Unexpected native Init fixture set')
            proof_id,birth=next(iter(life['containers'].items())); expected_script={'path':str(root/'init-postgres.sh'),'sha256':files['init-postgres.sh']['sha256']}
            require(before['boundScript']==report['boundScript']==expected_script and set(life['started'])==set(life['destroyContainerNs'])==set(life['finalAbsence'])=={proof_id}
                    and life['finalAbsence'][proof_id] is None and now['startNs']<=birth['createdNs']<=life['destroyContainerNs'][proof_id]<=ended['endNs']
                    and birth['labels']=={'axion-parte3':'true','axion-parte3.run':run,'axion-parte3.scope':'postgres-tests'}
                    and birth['nanoCpus']==10**9 and life['grantSha256']==now['nativeGrantSha256'],'Wrong Init script or native lifecycle')
            component='Parte3'
            observed={'init-postgres.sh'}
        require(re.fullmatch('[a-f0-9]{64}',proof_id) and proof_id!=FIXED and birth['mounts']==[] and birth['pids']==128
                and birth['memory']==536870912 and birth['swap']==805306368 and birth['tmpfs']=={'/var/lib/postgresql/data':'rw,size=384m'}
                and len(birth['ports']['5432/tcp'])==1 and birth['ports']['5432/tcp'][0]['HostIp']=='127.0.0.1','Wrong mechanical fixture boundaries')
        current={}
        for name in required|files.keys():
            if (root/name).is_file():
                path=safe_file(root,name)
                current[name]={'sha256':digest(path),'bytes':path.stat().st_size}
        projection=mechanical_projection(key,files,current,effective&files.keys(),observed,
                                         runner_delta|(effective-files.keys()))
        for row in actual:
            fresh[(component,row['id'],row['name'])]={'producer':refs['proof'],'comparison':{
                name:files[name]['sha256'] for name in effective&files.keys()},**projection}
    return fresh


# Reviewed historical/current byte pairs, scoped to the one sealed local
# journey. The callable routes and branch comparisons are in its handoff.
N1_LOCAL_DELTAS={
    'scripts/axion.py':('a2008722212bcb60efcc67441d8d5c1e074761a9bc32388b9dc768ae1661da34','5160a31db8874c07d83f63da32957e40d925f662b3d03c296ca3ca1abb1903ce','NOT_INVOKED'),
    'scripts/parte3/backup.py':('6dfed5766b69d8fe85cd5a2e8cbe67a42db25ee67013af5264129e7519464a6d','bde35d5b5c73f5673004a7c184283f506ede8e6c6245643442cb15877263954a','NOT_INVOKED'),
    'scripts/parte3/config_v2.py':('56fb3ac97559c31b5a0d77b261e7f05c28f0c5d5efd80b5912f888569fbd3040','e4a67e4400dd395f2987f8975e2d2fa0ead5ea862cb050e5d38e5a524300d65c','LOCAL_BRANCH_EQUIVALENT'),
    'scripts/parte3/runtime_v2.py':('39489beb0dd26905557f52edb8f6e57a89fd36b97ab7076843314f138929ca06','8efb946a7fdda21a86e4c8b5f89b732f1dac7c7f72268d909a9a5819e845eac1','LOCAL_BRANCH_EQUIVALENT'),
    'scripts/parte3/tailnet.py':('22b2966fe35d64cee31f28334b7a455e2b8b968d96fb4f07e33559d412859980','4cacfded3d566c9d092474cbe7b921c1af5b89c99b4407faff213a5258915cfb','TAILNET_ATTESTATION_NOT_INVOKED'),
}
N1_LOCAL_JOURNEY='028473e64d3fa65006eae0485811e27e76fcc7dcc85bfa42f260f3e23ad6340c'


def n1_local_equivalence(pin,driver_equal,source,current,paths):
    if pin!=N1_LOCAL_JOURNEY or not driver_equal:
        return {}
    drift={p for p in paths if not source.get(p) or source[p]!=current.get(p)}
    if any(p not in N1_LOCAL_DELTAS or (source.get(p),current.get(p))!=N1_LOCAL_DELTAS[p][:2] for p in drift):
        return {}
    return {p:N1_LOCAL_DELTAS[p][2] for p in sorted(drift)}


BOOTSTRAP_ADDITION='tests/bootstrap/test_cliente_regression_blazor_value_r2.py'
BOOTSTRAP_HELPER='scripts/parte3/cliente_regression_blazor_value.py'


def bootstrap_runner():
    import sys
    import unittest
    from .cliente_regression_evidence import digest
    paths={Path(sys.executable).resolve(),*(Path(m.__file__).resolve() for m in
           (unittest,unittest.case,unittest.loader,unittest.result,unittest.runner,unittest.suite))}
    return {str(p):digest(p) for p in sorted(paths)}


def current_bootstrap(root,e,ref,n1):
    import ast
    from collections import Counter
    from .cliente_regression_applicability import boot_report,safe_file
    from .cliente_regression_evidence import require,require_selection,digest
    folder=e.artifact(ref,sealed=True).parent
    require(folder==e.base/'T6/20261130_171933_c34ef0/fix-round-2-blazor-value-contracts/bootstrap-final',
            'Wrong current Bootstrap epoch')
    prior=folder.parents[1]/'fix-round-2-application-contracts/bootstrap-final'
    def frozen(name,pin):
        return json.loads(e.artifact({'path':str(prior/name),'sha256':pin},sealed=True).read_text())
    previous=frozen('native-unittest.json','705779da27e52d4d55943c4f3d0982c0be50b217d051289920d9fae89afa78c0')
    old_source=frozen('source.json','d78ef0acd2abfbf73f2609a47d9c10e7d21fc6bb8d0a27ba6a12a1e34af6f171')
    source=json.loads(e.sibling(folder,'source.json').read_text())
    require(set(source['files'])==old_source['files'].keys()|{BOOTSTRAP_ADDITION,BOOTSTRAP_HELPER}
            and source['runner']==bootstrap_runner(),'Missing Bootstrap source or runner binding')
    for path,record in source['files'].items():
        require(record['sha256']==digest(safe_file(root,path)),'Stale current Bootstrap source: '+path)
        if path.startswith('tests/bootstrap/') and path!=BOOTSTRAP_ADDITION:
            require(record==old_source['files'][path],'Frozen Bootstrap test changed: '+path)
    tree=ast.parse(safe_file(root,BOOTSTRAP_ADDITION).read_text())
    additions={f'{Path(BOOTSTRAP_ADDITION).stem}.{c.name}.{m.name}' for c in tree.body if isinstance(c,ast.ClassDef)
               for m in c.body if isinstance(m,ast.FunctionDef) and m.name.startswith('test_')}
    prior_ids={m['id'] for m in previous['methods']}; expected=prior_ids|additions
    require(n1 < prior_ids and additions and not additions&prior_ids,'Wrong Bootstrap selection lineage')
    report,roster=boot_report(e,folder,len(expected),len(previous['subtestEvents']))
    require(roster==expected and report['sourceEpoch']==source['epoch'],'Wrong current Bootstrap identities or epoch')
    events=report['subtestEvents']
    def signature(rows):return Counter((x['parentId'],x['outcome']) for x in rows)
    require(signature(events)==signature(previous['subtestEvents']) and
            [x['eventIndex'] for x in events]==list(range(len(events))),'Wrong Bootstrap subevent selection')
    log=e.sibling(folder,'native-unittest.log').read_text()
    require_selection(re.findall(r'^\S+ \(([^()]+)\) \.\.\. (?:\{[^\n]*\}\n)?ok$',log,re.M),roster)
    return report,roster,source


RECAPTURE = 'r1-api-recapture-1796176888811864866'
RECAPTURE_SEAL = '11e35b47ae9b87dd8e805066f72c4141a987374e84eeeac1e2db7179123779e1'
RECAPTURE_IDS = {
    '31baf0ea-fd99-96a0-ad7f-0cf71992a8f3': 'CincoRutasLiterales_ConservanCatalogoYMaestro_ExigenJwt',
    'bac84b59-c46d-d9d0-91bf-e6bbe6151082': 'OpenApi_PublicaCincoRutasConBearerSchemaRequestResponseYEstados_EnProduccionPrivada',
    '4471c506-0c7b-2435-8c9b-5cd0f4a8a12d': 'ProduccionGenerica_NoPublicaDocsSinOptInExplicito',
}


def api_applicability(captured,current,edges,observed,runner_delta):
    from .cliente_regression_evidence import require
    from .cliente_regression_callers import FACTORY,API,PG,DB
    prefix='tests/OpenSource1.Parte3Tests/bin/Debug/net10.0/'
    required={FACTORY,API,PG,DB,prefix+'MvcTestingAppManifest.json',prefix+'OpenSource1.Parte3Tests.dll',
              prefix+'Microsoft.AspNetCore.Mvc.Testing.dll',prefix+'OpenSource1.Api.dll'}
    require(required <= edges <= captured.keys() and observed <= edges,'Omitted API capture edge')
    changed={p for p,v in captured.items() if current.get(p)!=v}
    # Sealed cases use the direct Docker fixture, managed BootstrapRunner and
    # WebApplicationFactory<Program>. This is not a rule for other MVC runs.
    non_use=(changed & (MECHANICAL_NON_CONSUMERS|{'scripts/parte3/cliente_regression_callers.py'}))-edges
    if runner_delta or changed-non_use:
        non_use=set()
    return {'changed':sorted(changed),'sourceProvenNonUse':sorted(non_use),
            'pending':sorted((changed-non_use)|runner_delta),'sharedObserved':sorted(observed),
            'basis':'RETAINED_API_CAPTURE_NOT_NEW_EXECUTION'}


def api_recapture(root,e,refs,cases,c5_observed):
    from .cliente_regression_evidence import require,digest,native_trx,require_selection
    from .cliente_regression_applicability import safe_file,EXCLUDED
    from .cliente_regression_callers import caller_contract,FACTORY,API

    control=e.base/'R1-api-observer-recapture-1796176233601434051'
    folder=e.base/'T5/t6-journey-r1/20261130_171933_c34ef0'/RECAPTURE
    require(set(refs)=={'seal','proof'} and Path(refs['seal']['path'])==control/'final-seals.json'
            and refs['seal']['sha256']==RECAPTURE_SEAL and Path(refs['proof']['path'])==folder/'proof.json',
            'Wrong API recapture authority or epoch')
    seal=json.loads(e.checked(control/'final-seals.json',refs['seal']).read_text())
    runtime={Path(x['path']).name:x for x in seal['runtime']}
    kinds=set('after.json before.json discovery-start.json discovery.json discovery.log discovery-modules.json docker-events.stderr.log events.jsonl host-source.json lifecycle.json manifest-events.json native-start.json native.json native.log native-modules.json native.trx proof.json protected-after.json protected-before.json readiness.json root-resolution.json'.split())
    require(set(runtime)==kinds and len(seal['runtime'])==len(kinds),'Incomplete API runtime membership')
    for kind,record in runtime.items():
        require(Path(record['path'])==folder/kind,'Foreign API runtime artifact')
        e.checked(folder/kind,record)
    require(refs['proof']==runtime['proof.json'],'Wrong API proof seal')
    def load(name):
        require(name in kinds,'Unadmitted API artifact')
        return json.loads((folder/name).read_text())
    proof=load('proof.json'); before=load('before.json'); files=before['inputs']; rr=load('root-resolution.json'); host=load('host-source.json')
    require(before==load('after.json') and proof['publicSourceAfter']==runtime['after.json'] and proof['rootResolution']==runtime['root-resolution.json']
            and proof['lifecycle']==runtime['lifecycle.json'] and rr['chain']==runtime['host-source.json']
            and rr['manifestEvents']==runtime['manifest-events.json'],'Broken API snapshot or proof chain')
    current={}
    require(not files.keys()&EXCLUDED,'Non-admitted API captured input')
    for name,rec in files.items():
        p=root/name
        require(rec['path']==str(p) and p.is_relative_to(root) and '..' not in p.parts,'Wrong API captured path')
        if p.is_file():
            p=safe_file(root,name)
            current[name]={'path':str(p),'bytes':p.stat().st_size,'sha256':digest(p)}
    dot=Path('/home/ray/.dotnet'); sdk=dot/'sdk/10.0.401'
    runners=(dot/'dotnet',*(sdk/n for n in ('vstest.console.dll','vstest.console.deps.json','vstest.console.runtimeconfig.json')))
    require([x['path'] for x in before['runner']]==list(map(str,runners)),'Wrong historical API runner')
    runner_delta={str(p) for p,x in zip(runners,before['runner']) if not p.is_file() or
                  x!={'path':str(p),'bytes':p.stat().st_size,'sha256':digest(p)}}
    prefix='tests/OpenSource1.Parte3Tests/bin/Debug/net10.0/'
    asm=prefix+'OpenSource1.Parte3Tests.dll'; manifest=prefix+'MvcTestingAppManifest.json'
    targets={asm,prefix+'Microsoft.AspNetCore.Mvc.Testing.dll',prefix+'OpenSource1.Api.dll'}
    require(all(c5_observed.get(n)==files[n]['sha256'] for n in targets|{FACTORY,API}), 'API retained factory/assembly differs')
    require(host['manifest']==files[manifest] and host['factory']==files[FACTORY] and host['application']==files[API]
            and host['api']==files[prefix+'OpenSource1.Api.dll'] and not host['environment']['present'],'Wrong API host source')
    require(host['entry']=='OpenSource1.Api, Version=1.0.0.0, Culture=neutral, PublicKeyToken=null'
            and host['derivedRoot']==rr['derivedRoot']==str(root/'src/OpenSource1.Api'), 'Wrong derived API root')
    if current.get(manifest)==files[manifest]:
        require(json.loads(safe_file(root,manifest).read_text())[host['entry']]==host['derivedRoot'],'Wrong API manifest root')
    loader=control/'WebApplicationFactory.cs'
    require(host['loaderSource'] in seal['support'] and Path(host['loaderSource']['path'])==loader,'Unsealed API loader source')
    loader=e.checked(loader,host['loaderSource']).read_text()
    require(all(s in loader for s in ('SetContentRootFromSetting(builder)','GetContentRootFromFile("MvcTestingAppManifest.json")','builder.UseContentRoot(contentRoot)','typeof(TEntryPoint).Assembly.GetName().FullName'))
            and host['packageDll']['sha256']==files[prefix+'Microsoft.AspNetCore.Mvc.Testing.dll']['sha256'],'Wrong API loader identity or precedence')
    expected={c['id']:c for c in cases if c['id'] in RECAPTURE_IDS}
    require(set(expected)==set(RECAPTURE_IDS) and all(c['name'].endswith('.'+RECAPTURE_IDS[i]) for i,c in expected.items()),'Wrong API focal identities')
    actual=native_trx(folder/'native.trx')
    require_selection([(x['id'],x['name'],x['outcome']) for x in actual],[(x['id'],x['name'],'Passed') for x in expected.values()])
    caller_rows={c['id']:c for c in host['callers']}
    require(len(host['callers'])==len(caller_rows)==3 and set(caller_rows)==set(expected),'Missing API caller')
    edges=targets|{manifest}
    for i,c in caller_rows.items():
        contract=caller_contract(expected[i]['name']); record=c['source']; name=str(Path(record['path']).relative_to(root))
        require(contract is not None and contract.mode=='api-docs-'+c['mode'] and name in contract.sources
                and record==files[name] and c5_observed.get(name)==record['sha256'],'API caller/mode/source mismatch')
        edges.update(contract.sources)
        if current.get(name)==record:
            lines=safe_file(root,name).read_text().splitlines()
            require(RECAPTURE_IDS[i]+'(' in lines[c['methodLine']-1] and
                    ('new Parte3ApiFactory(lab, docs: true)' if c['mode']=='on' else 'new Parte3ApiFactory(lab)') in lines[c['factoryLine']-1],'Wrong API call site')
    disc,run,start=load('discovery.json'),load('native.json'),load('native-start.json')
    argv=[str(dot/'dotnet'),'vstest',str(root/asm),'/TestCaseFilter:'+'|'.join('FullyQualifiedName='+expected[i]['name'] for i in sorted(expected))]
    require(disc['argv']==argv+['/ListTests'] and run['argv']==start['argv']==argv+['/Logger:trx;LogFileName=native.trx','/ResultsDirectory:'+str(folder)]
            and run==proof['native'] and proof['cases']==actual and proof['native_invocations_started']==1 and disc['exit']==run['exit']==0
            and disc['monitorError'] is None and run['monitorError'] is None and start['pid']==run['pid'] and start['startNs']==run['startNs']
            and disc['startNs']<disc['endNs']<=run['startNs']<run['endNs'],'Wrong API execution identity')
    log=(folder/'discovery.log').read_text().split('The following Tests are available:',1)[1]
    require_selection([s.strip() for s in log.splitlines() if s.startswith('    ')],[x['name'] for x in expected.values()])
    mapped=load('native-modules.json'); co=rr['coResidentMappings']; process={(x['pid'],x['birth']):x for x in mapped['processes']}
    births={(x['pid'],x['birth']) for x in co}; require(len(births)==1 and len(co)==3,'Missing co-resident API modules')
    observed=set()
    for m in co:
        path=str(Path(m['resolved']).relative_to(root)); observed.add(path)
        require(path in targets and m in mapped['modules'] and m['path']==m['resolved'] and m['stat'][2]==files[path]['bytes']
                and m['sha256']==files[path]['sha256'] and run['startNs']<=m['observedNs']<=run['endNs'],'Wrong API managed mapping')
    node=next(iter(births)); require(observed==targets and mapped['root']['pid']==run['pid'] and node[0]!=run['pid'],'Wrong API mapping root')
    seen=set()
    while node[0]!=run['pid']:
        require(node not in seen,'API process ancestry cycle'); seen.add(node)
        p=process[node]; parent=(p['parent'],p['parentBirth'])
        require([node[0],node[1],p['spawningTid']] in process[parent]['edges'],'Unbound API process ancestry');node=parent
    require(node[1]==mapped['root']['birth'],'Wrong API root birth')
    events=load('manifest-events.json')['rows']; require(events and all(not x['mask']&~0x21 and run['startNs']<=x['readNs']<=run['endNs'] for x in events)
            and any(x['mask']&1 for x in events) and any(x['mask']&0x20 for x in events),'Missing API manifest access')
    fixed=load('protected-before.json'); life=load('lifecycle.json'); require(fixed==load('protected-after.json') and fixed['id']==FIXED
            and not life['errors'] and not life['volumeEvents'] and life['volumesUnchanged'],'Wrong API lifecycle')
    (pg,birth),=life['containers'].items(); require(re.fullmatch('[a-f0-9]{64}',pg) and pg!=FIXED and proof['newPgIdsAbsent']==[pg]
            and set(life['started'])==set(life['births'])==set(life['destroyContainerNs'])==set(life['finalAbsence'])=={pg}
            and life['finalAbsence'][pg] is None and birth['image']==load('readiness.json')['image']
            and run['startNs']<=birth['createdNs']<=life['births'][pg]<life['destroyContainerNs'][pg]<=run['endNs']
            and birth['labels']=={'axion-parte3':'true','axion-parte3.run':proof['run'],'axion-parte3.scope':'postgres-tests'}
            and birth['tmpfs']=={'/var/lib/postgresql/data':'rw,size=384m'} and birth['mounts']==[],'Wrong API postgrant fixture')
    applicability=api_applicability(files,current,edges,observed|{manifest},runner_delta)
    return {'producer':refs['proof'],'manifest':manifest,'modes':{'api-docs-'+c['mode'] for c in caller_rows.values()},
            'cases':actual,'applicability':applicability,'captures':files,'rootResolution':runtime['root-resolution.json'],
            'caseModes':{i:'api-docs-'+c['mode'] for i,c in caller_rows.items()}}
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
#
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
