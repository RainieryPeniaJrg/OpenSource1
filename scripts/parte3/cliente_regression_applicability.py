"""Effective-input rules for the bounded T6 regression composition.

A local build output inventory is not a loader trace. Missing historical
observations stay missing; a current snapshot cannot supply them retroactively.
"""
import ast
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from .config import ConfigError
from .cliente_regression_callers import caller_contract, smoke_source_bindings

EXCLUDED = frozenset('''src/OpenSource1.Api/.env.canary
src/OpenSource1.Api/appsettings.Development.Example.json
src/OpenSource1.Api/appsettings.Example.json
src/OpenSource1.Blazor/appsettings.Development.json
src/OpenSource1.Blazor/appsettings.json
tests/OpenSource1.SmokeTests/Api/AuthPermissionsApiTests.cs
tests/OpenSource1.SmokeTests/Api/ConfiguracionFechasRegistroApiTests.cs
tests/OpenSource1.SmokeTests/Api/ImagePathApiTests.cs
tests/OpenSource1.SmokeTests/Api/UsersApiTests.cs
tests/OpenSource1.SmokeTests/TestInfrastructure/PostgresTestFixture.cs'''.splitlines())
REGRESSION = frozenset({
    'scripts/parte3/cliente_regression_callers.py',
    'scripts/parte3/cliente_regression_core.py',
    'tests/bootstrap/test_cliente_regression_core_r2.py',
    'tests/bootstrap/test_cliente_regression_core_material_r2.py',
    'scripts/parte3/cliente_regression_application.py',
    'tests/bootstrap/test_cliente_regression_application_r2.py',
    'scripts/parte3/cliente_regression_blazor_value.py',
    'tests/bootstrap/test_cliente_regression_blazor_value_r2.py',
    'tests/bootstrap/test_cliente_regression_callers_r2.py',
    'scripts/parte3/cliente_regression_resolution.py',
    'scripts/parte3/cliente_regression_evidence.py',
    'scripts/parte3/cliente_regression_applicability.py',
    'tests/bootstrap/test_cliente_regression_applicability_r2.py',
    'tests/bootstrap/test_cliente_regression_resolution_r2.py',
})
DRIVER = 'scripts/parte3_cliente_campaign.py'
BLAZOR = 'src/OpenSource1.Blazor/'
UI_READS = {
    'Matriz_ContieneCadaRutaOriginalYNuevaSinDuplicadosNiFamiliasVacias': (
        'docs/superpowers/analysis/2026-11-12-parte3-inventario.json', 'docs/entregable-parte-3/matriz-ui.json'),
    'Matriz_NoOmiteRutasConBomUtf8EnPaginasAuxiliares': ('docs/entregable-parte-3/matriz-ui.json',),
    'Html_SinCdnNiFuentesExternas_AssetsLocalesConFingerprint': (BLAZOR+'Components/App.razor',),
    'EstilosYFuentes_ConservanInterAzulYEstadosOscuros': (BLAZOR+'wwwroot/ui.css', BLAZOR+'wwwroot/vendor/chart.umd.js',
        *(BLAZOR+f'wwwroot/vendor/fonts/inter-latin-{w}-normal.woff2' for w in (400,500,600,700,800)),
        *(BLAZOR+'wwwroot/vendor/licenses/'+n for n in ('Inter-OFL.txt','Chartjs-MIT.txt','Tailwind-MIT.txt'))),
    'DependenciasExactas_YDockerReconstruyeSinNodeModulesDelHost': (BLAZOR+'package.json',BLAZOR+'package-lock.json','Dockerfile.blazor'),
}


def compare_inputs(required, current, observed):
    result = {'changed': [], 'notObserved': [], 'equal': []}
    for path in sorted(required):
        key = ('notObserved' if not current.get(path) or not observed.get(path)
               else 'equal' if current[path] == observed[path] else 'changed')
        result[key].append(path)
    return result


def resolution_status(required, current, observed, fresh):
    checks=compare_inputs(required-fresh,current,observed)
    pending=sorted(checks['changed']+checks['notObserved'])
    return {'status':'MATERIAL_PENDING' if pending else 'CURRENT_FOCAL' if fresh else 'RETAINED_APPLICABLE',
            'pending':pending}


FOCALS={
    'smoke-ssr':('Smoke',('OpenSource1.SmokeTests.Blazor.InicioYGruposTests.Inicio_SinHeroNiAnimaciones_ConKpisYTarjetasDeGrupo',),set()),
    'parte3-docs':('Parte3',('OpenSource1.Parte3Tests.Frontend.UiContractsTests.Matriz_ContieneCadaRutaOriginalYNuevaSinDuplicadosNiFamiliasVacias',
                            'OpenSource1.Parte3Tests.Frontend.UiContractsTests.Matriz_NoOmiteRutasConBomUtf8EnPaginasAuxiliares'),
                   set().union(*(paths for method,paths in UI_READS.items() if method.startswith('Matriz_')))),
}


def candidate_resolution(root, role, candidates):
    """Resolve managed names declared for the test host's target, not sibling app processes.

    The result is a manifest-derived requirement, not a historical loader observation.
    Web assets for host factories remain separate from the managed closure.
    """
    project=f'OpenSource1.{role}Tests'; prefix=f'tests/{project}/bin/Debug/net10.0/'
    deps=prefix+project+'.deps.json'
    doc=json.loads(safe_file(root,deps).read_text()); target=doc['runtimeTarget']['name']
    if target!='.NETCoreApp,Version=v10.0':raise ConfigError('Unadmitted CLR target')
    chosen={deps,prefix+project+'.runtimeconfig.json',prefix+'xunit.runner.visualstudio.testadapter.dll'}
    providers={}
    native=set()
    for lib,assets in doc['targets'][target].items():
        for name in assets.get('runtime',{}):
            leaf=Path(name).name
            if not leaf.endswith('.dll'):continue
            if leaf in providers:raise ConfigError('Ambiguous managed resolution')
            providers[leaf]=lib; chosen.add(prefix+leaf)
        for name,props in assets.get('runtimeTargets',{}).items():
            if props['rid'] in ('linux-x64','linux'):
                native.add(prefix+name)
    active={'Api'}|({'Blazor','Cliente'} if role=='Ampliacion' else {'Blazor'} if role=='Smoke' else set())
    web={p for p in candidates if '.staticwebassets.' in p and any('/OpenSource1.'+app+'.' in p for app in active)}
    host=chosen|native|web|{prefix+'MvcTestingAppManifest.json'}
    non_use={p:'referenced application runtimeconfig is not the VSTest testhost runtimeconfig'
             for p in candidates-host if p.endswith('.runtimeconfig.json')}
    for p in candidates-host:
        if '.staticwebassets.' in p:non_use[p]='no factory for this web host in the admitted project'
    return host,{'target':target,'providers':providers,'nativeCandidates':sorted(native),'provenNonUse':non_use,
                'notClassified':sorted(candidates-host-set(non_use))}


def source_digests(records):
    return {p: row['sha256'] for p,row in records.items() if 'sha256' in row and p not in EXCLUDED}


def safe_file(root, name):
    p = root/name
    if name in EXCLUDED or p.resolve() != p or not p.is_relative_to(root) or not p.is_file():
        raise ConfigError('Missing, foreign or non-admitted effective input: '+name)
    return p


def safe_digest(root,name):
    import hashlib
    return hashlib.sha256(safe_file(root,name).read_bytes()).hexdigest()


def caller_inputs(role,name,contract,source,binaries):
    project=f'OpenSource1.{role}Tests'; prefix=f'tests/{project}/bin/Debug/net10.0/'
    common={prefix+project+s for s in ('.dll','.deps.json','.runtimeconfig.json')}
    common.update(prefix+n for n in ('xunit.runner.visualstudio.testadapter.dll','testhost.dll'))
    if not contract:return common,['UNSUPPORTED_CALLER_GRAPH']
    edges=contract.edges; needed=common|contract.sources
    method=name.partition('(')[0].rsplit('.',1)[-1]
    if 'ui-reads' in edges:needed.update(UI_READS[method]);needed.add('test.slnx')
    if 'razor' in edges:
        needed.update(n for n in source if n.startswith(BLAZOR+'Components/') and n.endswith('.razor'));needed.add('test.slnx')
    for edge,path in {'css':BLAZOR+'wwwroot/app.css','home':BLAZOR+'Components/Pages/Home.razor','init':'init-postgres.sh'}.items():
        if edge in edges:needed.update((path,'test.slnx'))
    if role=='Parte3':
        common_packages=('Microsoft.TestPlatform.CrossPlatEngine.dll','Microsoft.VisualStudio.TestPlatform.ObjectModel.dll',
                         'xunit.core.dll','xunit.execution.dotnet.dll','xunit.assert.dll','xunit.abstractions.dll')
        needed.update(prefix+n for n in common_packages)
    for edge,names in {'mvc':('MvcTestingAppManifest.json','OpenSource1.Api.dll','Microsoft.AspNetCore.Mvc.Testing.dll','Microsoft.AspNetCore.TestHost.dll','Microsoft.AspNetCore.Authentication.JwtBearer.dll'),
                       'pg':('Npgsql.dll','OpenSource1.Infrastructure.dll'), 'rabbit':('RabbitMQ.Client.dll',),
                       'amqp-client':('RabbitMQ.Client.dll',), 'application':('OpenSource1.Application.dll',),
                       'database':('OpenSource1.Bootstrap.dll','OpenSource1.Core.dll','OpenSource1.Application.dll'),
                       'bootstrap':('OpenSource1.Bootstrap.dll','OpenSource1.Core.dll','OpenSource1.Application.dll'),
                       'infra':('OpenSource1.Infrastructure.dll','OpenSource1.Application.dll'),
                       'identity':('Microsoft.AspNetCore.Identity.EntityFrameworkCore.dll',),
                       'ef':('Microsoft.EntityFrameworkCore.dll','Microsoft.EntityFrameworkCore.Abstractions.dll','Microsoft.EntityFrameworkCore.Relational.dll','Npgsql.EntityFrameworkCore.PostgreSQL.dll'),
                       'dapper':('Dapper.dll',), 'mediator':('MediatR.dll','MediatR.Contracts.dll'),
                       'core':('OpenSource1.Core.dll',), 'blazor':('OpenSource1.Blazor.dll','Microsoft.AspNetCore.TestHost.dll'),
                       'pdf':('QuestPDF.dll',), 'direct-handler':('OpenSource1.Api.dll',),
                       'html-renderer':('OpenSource1.Blazor.dll',)}.items():
        if edge in edges or edge==contract.mode:needed.update(prefix+n for n in names)
    gaps=[]
    if 'pdf' in edges:
        native={n for n in binaries if n.endswith('/libQuestPdfSkia.so')}
        if len(native)!=1:gaps.append('UNRESOLVED_PDF_NATIVE_PROVIDER')
        needed.update(native)
    if role!='Parte3' and (edges&{'mvc','pg','rabbit','blazor','pdf'} or contract.mode=='html-renderer'):
        gaps.append('UNRESOLVED_TRANSITIVE_'+contract.mode)
    return needed,gaps


def dotnet_inputs(root, role, current_sources):
    """Trace ProjectReference plus SDK default compile/Razor rules and VSTest output.

    The output set is conservative: candidate assemblies/loader manifests, not a
    claim that all assemblies were loaded or that external PostgreSQL was hashed.
    """
    project = 'OpenSource1.'+role+'Tests'
    folder = 'tests/'+project
    pending = [f'{folder}/{project}.csproj']; projects = set()
    while pending:
        name = pending.pop()
        if name in projects:
            continue
        path = safe_file(root, name); projects.add(name)
        xml = path.read_text(encoding='utf-8-sig')
        # Comments are ordinary SDK project markup; forbid DTD/entity declarations.
        if re.search(r'<!\s*(?:DOCTYPE|ENTITY)',xml,re.I):
            raise ConfigError('Unsupported project declaration')
        for node in ET.fromstring(xml).iter('ProjectReference'):
            dep = (path.parent/node.attrib['Include'].replace('\\','/')).resolve()
            if not dep.is_relative_to(root/'src') or dep.suffix != '.csproj':
                raise ConfigError('Unadmitted CLR project reference')
            pending.append(str(dep.relative_to(root)))
    sources = set(projects) | {'test.slnx'}
    for project_path in projects:
        directory = (root/project_path).parent
        for glob in ('*.cs', '*.razor', '*.cshtml'):
            for p in directory.rglob(glob):
                rel = p.relative_to(directory)
                name = str(p.relative_to(root))
                if not {'bin','obj','node_modules'} & set(rel.parts) and name not in EXCLUDED:
                    sources.add(name)
        sources.update(n for n in current_sources if n.startswith(str(directory.relative_to(root))+'/')
                       and '/wwwroot/' not in n and n.endswith(('.props','.targets','.sql')))
    binaries = {str(p.relative_to(root)) for p in (root/folder/'bin/Debug/net10.0').iterdir()
                if p.name.endswith(('.dll','.deps.json','.runtimeconfig.json','.staticwebassets.runtime.json',
                                    '.staticwebassets.endpoints.json')) or p.name=='MvcTestingAppManifest.json'}
    binaries.update(f'{folder}/bin/Debug/net10.0/{project}{suffix}' for suffix in
                    ('.dll','.deps.json','.runtimeconfig.json'))
    return sources,binaries,projects


def driver_without_regression(source):
    """Compare the whole journey/install module, eliding only the regression arm."""
    tree = ast.parse(source)
    main, = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name=='main']
    blocks = [n.body for n in main.body if isinstance(n,ast.Try)]
    matches = [(body,n) for body in blocks for n in body if isinstance(n,ast.If)
               and ast.dump(n.test)==ast.dump(ast.parse("a.phase == 'regression'",mode='eval').body)
               and not n.orelse]
    if len(matches)!=1:
        raise ConfigError('Cannot isolate regression-only driver arm')
    body,node = matches[0]; body.remove(node)
    return ast.dump(tree)


def boot_report(e, folder, expected_count, events_count):
    from .cliente_regression_evidence import require, require_selection
    report = json.loads(e.sibling(folder,'native-unittest.json').read_text())
    roster = json.loads(e.sibling(folder,'expected-native-methods.json').read_text())
    log = e.sibling(folder,'native-unittest.log').read_text()
    methods,events = report['methods'],report['subtestEvents']
    require(e.sibling(folder,'exit').read_text().strip()=='0' and len(set(roster))==len(roster)==expected_count
            and len(methods)==report['nativeTestsRun']==expected_count and len(events)==events_count
            and f'Ran {expected_count} tests' in log and log.rstrip().endswith('OK'),'Bootstrap epoch incomplete')
    require_selection([r['id'] for r in methods],roster)
    require_selection(report['expected'],roster)
    require(all(r['outcome']=='Passed' for r in methods+events) and not any(report[k] for k in
            ('failures','errors','skips','missing','duplicates')),'Nonpassing Bootstrap epoch')
    return report, set(roster)


SMOKE_READS = {BLAZOR+'wwwroot/'+n for n in ('app.css','app.search.js','app.interactions.js')}
SMOKE_READS.add(BLAZOR+'Components/Pages/Home.razor')
PARTE3_READS = set().union(*UI_READS.values(), {'init-postgres.sh'})


def effective_paths(root, baseline):
    clr = {role: dotnet_inputs(root, role, baseline) for role in ('Smoke','Parte3','Ampliacion')}
    paths = set(REGRESSION) | SMOKE_READS | PARTE3_READS
    for role,(src,bin_,_) in clr.items():
        needed,_=candidate_resolution(root,role,bin_)
        paths.update(src | needed)
    return paths,clr


def focal_evidence(root,e,refs,clr,components):
    from .cliente_regression_evidence import digest, require, native_trx, require_selection, identities
    require(set(refs)==set(FOCALS),'Wrong focal coverage')
    fresh={}
    for tag,(role,names,assets) in FOCALS.items():
        ref=refs[tag]; path=Path(ref['path']); folder=path.parent
        relative=folder.relative_to(e.base).parts
        require(len(relative)==5 and relative[:2]==('T5','t6-journey-r1') and re.fullmatch(r'\d{8}_\d{6}_[a-f0-9]{6}',relative[2])
                and re.fullmatch(r'r1-resolution-\d+',relative[3]) and relative[4]==tag
                and path.name=='execution.json','Wrong focal artifact root or role')
        execution=e.json(ref,True); before=json.loads(e.sibling(folder,'before.json').read_text()); after=json.loads(e.sibling(folder,'after.json').read_text())
        disc=json.loads(e.sibling(folder,'discovery.json').read_text())
        dot=Path('/home/ray/.dotnet'); core=dot/'sdk/10.0.401'
        runner={p for p in (dot/'dotnet',core/'vstest.console.dll',core/'vstest.console.deps.json',core/'vstest.console.runtimeconfig.json')}
        project=f'OpenSource1.{role}Tests'; asm=root/'tests'/project/'bin/Debug/net10.0'/(project+'.dll')
        src,bin_,projects=clr[role]; rest={str(Path(p).parent/'obj/project.assets.json') for p in projects}
        runtime={str(p.relative_to(root)) for p in (asm.parent/'runtimes').rglob('*') if p.name.endswith(('.dll','.so')) and p.is_file()}
        needed=src|bin_|rest|runtime|assets
        require(before==after and before['sdk']=='10.0.401' and before['root']==str(root)
                and before['contentRoot']==str(root/'src/OpenSource1.Blazor' if tag=='smoke-ssr' else root)
                and next((p for p in asm.parents if (p/'test.slnx').is_file()),None)==root
                and set(before['files'])==needed and all(digest(safe_file(root,p))==h for p,h in before['files'].items())
                and before['runner']=={str(p):digest(p) for p in runner},'Stale or incomplete focal input/runner')
        argv=[str(dot/'dotnet'),'vstest',str(asm),'/TestCaseFilter:'+'|'.join('FullyQualifiedName='+n for n in names)]
        require(execution['argv']==argv+['/Logger:trx;LogFileName=native.trx','/ResultsDirectory:'+str(folder)]
                and disc['argv']==argv+['/ListTests'] and execution['exit']==disc['exit']==0
                and 0<disc['startNs']<=disc['endNs']<=execution['startNs']<=execution['endNs']
                and execution['pid']>0 and disc['pid']>0,'Wrong focal execution/selection')
        log=e.sibling(folder,'discovery.log').read_text().split('The following Tests are available:',1)[1].splitlines()
        require_selection([x.strip() for x in log if x.startswith('    ')],names)
        actual=native_trx(e.sibling(folder,'native.trx')); expected=[x for x in components[role]['cases'] if x['name'] in names]
        require(len(expected)==len(names) and identities(actual)==identities(expected),'Wrong focal native identities')
        for r in actual:fresh[(role,r['id'],r['name'])]={'producer':ref,'covers':needed}
    return fresh


def applicability(root, e, index, baseline, components, c2, c5, plan, proof):
    from .cliente_regression_evidence import require, digest, require_selection
    from .release_v2 import context_files_v2, ROLES, ID
    refs=index['applicability']
    require(set(refs)=={'effective','c2Final','c5Before','n1Final','n1Journey','n1Boot','currentBoot','driverPreimage','focals','mechanical','apiRecapture'},
            'Wrong required applicability artifacts')
    paths,clr=effective_paths(root,baseline)
    now=e.json(refs['effective'])
    require(set(now)==paths and all(digest(safe_file(root,n))==h for n,h in now.items()),
            'Missing or stale effective dependency')
    current={**source_digests(baseline),**now}
    c2final=e.json(refs['c2Final'],True); c5before=e.json(refs['c5Before'],True)
    c2src=source_digests(c2final['files']); c5src=source_digests(c5before['files'])
    require(plan['sourceSha']==refs['c5Before']['sha256'],'Wrong C5 capture epoch')
    clr_before=e.json(proof['preBuildSource'],True)
    n1final=e.json(refs['n1Final'],True); n1src=source_digests(n1final['selected'])
    require(set(n1final['members'])==set(baseline),'Missing N1 exact V2 membership')
    matrix={}; pending=[]
    refresh=focal_evidence(root,e,refs['focals'],clr,components)
    from .cliente_regression_resolution import mechanical_focals, api_recapture
    mechanical=mechanical_focals(root,e,refs['mechanical'],clr,components)
    retained_p3={**c5src,**c5before['bins']}
    api=api_recapture(root,e,refs['apiRecapture'],components['Parte3']['cases'],retained_p3)
    api_pairs={(n['id'],n['name']) for n in api['cases']}

    def row(key, needed, observed, epoch, strength, required=True, constraints=(), **details):
        checks=compare_inputs(needed,current,observed)
        state=('PENDING' if required else 'HISTORICAL_ONLY') if checks['changed'] or checks['notObserved'] or constraints else 'APPLICABLE_AT_CAPTURED_LAYER'
        matrix[key]={'status':state,'required':required,'epoch':epoch,'observation':strength,
                     'constraints':list(constraints),**checks,**details}
        if state=='PENDING':pending.append(key)

    for role,artifact in [('Smoke','Smoke'),('Ampliacion','Ampliacion'),('Ampliacion','AmpliacionCurrent'),('Parte3','Parte3')]:
        src,bin_,projects=clr[role]
        bin_,resolver=candidate_resolution(root,role,bin_)
        asm=f'tests/OpenSource1.{role}Tests/bin/Debug/net10.0/OpenSource1.{role}Tests.dll'
        required=True; dynamic=set(); constraints=[]; subsets={}
        if artifact=='Parte3':
            observed={**c5src,**c5before['bins']}; epoch=refs['c5Before']; dynamic=PARTE3_READS
            for group in c5['groups']:
                selected={r['name'] for r in group['cases']}; direct=set(group['source'])
                require(direct and direct<=src and direct<=c5src.keys(),'Missing C5 group source dependency')
                for name in selected:
                    method=name.rsplit('.',1)[-1]; reads=set(UI_READS.get(method,()))
                    if 'UiContractsTests.' in name:
                        reads.add('test.slnx')
                        if method.startswith(('Cabeceras','Paginas')):
                            reads.update(n for n in src if n.startswith(BLAZOR+'Components/') and n.endswith('.razor'))
                    if 'LocalAssetsTests.' in name:reads.add('test.slnx')
                    if 'BootstrapInitTests.' in name:reads.update({'test.slnx','init-postgres.sh'})
                    if reads:subsets[name]=compare_inputs(direct|reads,current,observed)
        elif artifact=='AmpliacionCurrent':
            observed={**source_digests(clr_before['files']),asm:proof['dllSha256']}; epoch=index['current']['clr']

        else:
            entries=c2['nativeDotNet']['OpenSource1.'+role+'Tests']; hashes={x['dll']['sha256'] for x in entries}
            require(len(hashes)==1,'Retained CLR groups do not share binary identity')
            observed={**c2src,asm:next(iter(hashes))}; epoch=refs['c2Final']
            if role=='Smoke':dynamic=SMOKE_READS
            else:required=False
        base_needed=src|bin_
        row(artifact,base_needed|dynamic,observed,epoch,'Selected source/build output; not a runtime loader trace',required,constraints,
            projectReferences=sorted(projects),sourceCases=subsets,resolver=resolver)
        cases=[]; cohorts={}; factory=[]
        smoke=smoke_source_bindings(root,components[artifact]['cases'],src,observed,EXCLUDED) if artifact=='Smoke' else {}
        from .cliente_regression_blazor_value import SCOPE as BV_SCOPE, MATERIAL as BV_MATERIAL, validate_pairs as validate_bv
        if artifact=='Smoke':
            require(len(smoke)==2093 and len({v['class'] for v in smoke.values()})==184
                    and sum(v['scope']=='NATIVE_METADATA_ONLY' for v in smoke.values())==74,
                    'Wrong Smoke exact source roster')
            from .cliente_regression_core import validate_core_pairs, shared_prerequisites
            core = [r for r in components[artifact]['cases']
                    if smoke[r['id'],r['name']]['scope']=='EFFECTIVE_CORE_SOURCE_CONTRACT']
            validate_core_pairs(core)
            matrix[artifact]['coreSharedPrerequisites'] = shared_prerequisites(core, entries)
            from .cliente_regression_application import validate_pairs, SHARED as APP_SHARED, MATERIAL as APP_MATERIAL
            app_cases=[r for r in components[artifact]['cases']
                       if smoke[r['id'],r['name']]['scope']=='EFFECTIVE_APPLICATION_SOURCE_CONTRACT']
            validate_pairs(app_cases)
            app_pairs={(r['id'],r['name']) for r in app_cases}
            matrix[artifact]['applicationMaterialPrerequisites']={
                'basis':'C2_AUTHENTIC_TRX_NOT_HISTORICAL_MODULE_LOADS',
                'partitions':[g['trx'] for g in entries if any((r['id'],r['name']) in app_pairs for r in g['cases'])],
                'attributes':{k:{'consumer':why,'pairs':sorted(p for p in app_pairs if k in smoke[p]['pending'])}
                              for k,why in {**APP_SHARED,**APP_MATERIAL}.items()}}
            bv_cases=[r for r in components[artifact]['cases'] if smoke[r['id'],r['name']]['scope']==BV_SCOPE]
            validate_bv(bv_cases)
            bv_pairs={(r['id'],r['name']) for r in bv_cases}
            matrix[artifact]['blazorValueMaterialPrerequisites']={
                'basis':'C2_AUTHENTIC_TRX_NOT_HISTORICAL_MODULE_LOADS',
                'partitions':[g['trx'] for g in entries if any((r['id'],r['name']) in bv_pairs for r in g['cases'])],
                'attributes':{k:{'consumer':why,'pairs':sorted(p for p in bv_pairs if k in smoke[p]['pending'])}
                              for k,why in BV_MATERIAL.items()}}
        for native in components[artifact]['cases']:
            name=native['name']; focal=refresh.get((artifact,native['id'],name)); contract=caller_contract(name)
            binding=smoke.get((native['id'],name))
            semantic=binding.get('semanticContract') if binding else None
            resolved_case=semantic if binding and binding['scope'] in (
                'EFFECTIVE_CORE_SOURCE_CONTRACT','EFFECTIVE_APPLICATION_SOURCE_CONTRACT',BV_SCOPE) else None
            if resolved_case:
                # The resolved source contract supersedes the earlier coarse
                # direct-Core classification, not its historical native result.
                contract=None
            retained_api=artifact=='Parte3' and (native['id'],name) in api_pairs
            retained=mechanical.get((artifact,native['id'],name))
            if contract and not retained_api:contract.verify(root,observed)
            if artifact=='Parte3':require(contract is not None,'Missing Parte3 caller contract for '+name)
            if contract and artifact=='Parte3' and 'mvc' in contract.edges:factory.append((native['id'],name))
            needed,gaps=caller_inputs(role,name,contract,src,bin_)
            if binding and not contract:
                gaps=binding['pending']
            if semantic:
                if resolved_case:
                    needed={asm} | set(semantic['inputs'])
                else:
                    needed.update(semantic['inputs'])
            if artifact=='Parte3' and contract and contract.edges&{'pg','mvc','rabbit','infra','application','ef','bootstrap','database'}:
                # Direct SQL/AMQP and API cases use the frozen setup/production
                # sources and the C5-observed managed artifacts, not a borrowed
                # loader trace. Project/compiled source changes remain material.
                needed.update(src)
            if focal:
                needed=base_needed if artifact=='AmpliacionCurrent' else needed
                gaps=[]
            shared=(artifact=='Parte3' and not api['applicability']['pending'] and contract is not None and contract.mode in api['modes'] and 'mvc' in contract.edges
                    and all(api['captures'][p]['sha256']==observed[p] for p in contract.sources))
            comparison={**observed,api['manifest']:api['captures'][api['manifest']]['sha256']} if shared else observed
            if retained_api:
                comparison={p:api['captures'][p]['sha256'] for p in needed if p in api['captures']}
                gaps=api['applicability']['pending']
            if retained:
                if artifact=='AmpliacionCurrent':needed=base_needed
                comparison=retained['comparison']
                gaps=retained['applicability']['pending']
            state=resolution_status(needed,current,comparison,focal['covers'] if focal else set())
            status=state['status'] if required else 'HISTORICAL_ONLY'
            if required and gaps:status='MATERIAL_PENDING' if contract or semantic or retained else 'UNRESOLVED_CALLER'
            cohort=cohorts.setdefault(tuple(sorted(state['pending']+gaps)),len(cohorts))
            cases.append({'id':native['id'],'name':name,'status':status,'caller':contract.mode if contract else resolved_case['mode'] if resolved_case else None,
                          'edges':sorted(contract.edges) if contract else resolved_case['edges'] if resolved_case else [],'inputCohort':cohort,
                          **({'sourceBinding':binding} if binding else {}),
                          **({'callerSources':{p:observed[p] for p in sorted(contract.sources)}} if contract else {}),
                          **({'sharedHostPrerequisite':{'proof':api['producer'],'rootResolution':api['rootResolution'],
                              'mode':contract.mode,'input':api['manifest'],'basis':'CURRENT_DERIVED_ROOT_NOT_HISTORICAL_LOAD'}} if shared else {}),
                          **({'producer':focal['producer']} if focal else {}),
                          **({'retainedApiCapture':{'proof':api['producer'],'mode':api['caseModes'][native['id']]}} if retained_api else {})})
            if retained:
                cases[-1]['retainedMechanicalRun']=retained['applicability']['run']
                matrix[artifact].setdefault('mechanicalRunApplicability',retained['applicability'])
        matrix[artifact].update(cases=cases,unresolvedInputsByCohort=[list(k) for k in cohorts])
        if artifact=='Parte3':
            matrix[artifact]['apiCaptureApplicability']=api['applicability']
            require(len(factory)==26,'Parte3 factory caller count differs')
            matrix[artifact]['factoryPairs']=sorted(factory)
        if artifact=='AmpliacionCurrent':
            components[artifact]['mechanicalProducer']=refs['mechanical']['runs'][artifact]['proof']
            matrix[artifact]['epoch']=components[artifact]['mechanicalProducer']
        question=required and any(c['status'] in ('MATERIAL_PENDING','UNRESOLVED_CALLER') for c in cases)
        matrix[artifact]['status']='PENDING' if question else 'APPLICABLE_AT_CAPTURED_LAYER' if required else 'HISTORICAL_ONLY'
        if question and artifact not in pending:pending.append(artifact)
        if not question and artifact in pending:pending.remove(artifact)

    n1boot=Path(refs['n1Boot']['path']).parent
    require(e.artifact(refs['n1Boot'],sealed=True)==e.sibling(n1boot,'native-unittest.json'),'Wrong N1 Bootstrap artifact')
    report,roster=boot_report(e,n1boot,246,263)
    original={r['id'] for r in components['Bootstrap']['methods']}; require(original < roster,'Original Bootstrap identities missing')
    components['BootstrapN1']={'mode':'EXECUTED_SEPARATELY','methods':report['methods'],'subtests':report['subtestEvents'],
                               'originalIds':sorted(original),'additionIds':sorted(roster-original)}
    row('Bootstrap',set(),{},c2['bootstrap'][1],'Historical native methods and distinct subtest events',False,
        ['Superseded for applicability by the N1 selection plus regression-only controls'])
    scripts={n for n in n1src if n.startswith(('scripts/parte3/','tests/bootstrap/')) and n.endswith('.py')}
    row('BootstrapN1',scripts|{DRIVER},n1src,refs['n1Boot'],'N1 selected source and actual method/subtest roster',False)
    from .cliente_regression_resolution import current_bootstrap
    boot,actual,boot_source=current_bootstrap(root,e,refs['currentBoot'],roster)
    boot_inputs=set(boot_source['files'])
    current.update({n:digest(safe_file(root,n)) for n in boot_inputs})
    components['BootstrapCurrent']={'mode':'EXECUTED_SEPARATELY','methods':boot['methods'],'subtests':boot['subtestEvents'],
                                    'additionsSinceN1':sorted(actual-roster),'sourceEpoch':boot['sourceEpoch']}
    row('BootstrapCurrent',boot_inputs,source_digests(boot_source['files']),refs['currentBoot'],
        'Current selected UNIT/admission source and native roster; no live T5 install')

    journey=Path(refs['n1Journey']['path']).parent
    cmd=e.json(refs['n1Journey'],True)
    require(e.artifact(refs['n1Journey'],sealed=True)==e.sibling(journey,'public-journey.json') and cmd['exit']==0
            and '--phase' in cmd['argv'] and cmd['argv'][cmd['argv'].index('--phase')+1]=='journey','Wrong N1 public execution')
    j=journey/'journey'; receipt=json.loads(e.sibling(j,'journey-receipt.json').read_text())
    source_path=e.sibling(journey/'input','source.json'); source=source_digests(json.loads(source_path.read_text())['files'])
    require(set(source)==set(baseline) and all(n1src.get(k)==v for k,v in source.items()),'Wrong N1 source epoch')
    bindings=[json.loads(e.sibling(folder,'binding2.json').read_text()) for folder in (j,j/'expiry',j/'catalogue')]
    selection=bindings[0]['selection']; images=selection['imageIds']
    require(set(images)==set(ROLES) and all(ID.fullmatch(v) for v in images.values()),'Invalid N1 deployed role metadata')
    for binding in bindings:
        require(binding['schemaVersion']==2 and binding['inputs']==source and binding['selection']['imageIds']==images,
                'N1 binding source or role mismatch')
    require(json.loads(e.sibling(journey,'binding-reuse.json').read_text())['reuseEqual'] is True,'Missing N1 reuse artifact')
    # Only the exact preimage under the new index's BEFORE tree may be read.
    driver=Path(refs['driverPreimage']['path'])
    require(driver==Path(refs['effective']['path']).parent/'BEFORE'/DRIVER and driver.is_relative_to(e.base)
            and refs['driverPreimage']['sha256']==source[DRIVER],'Wrong deployed driver preimage')
    old=e.checked(driver,refs['driverPreimage']).read_text()
    driver_equal=driver_without_regression(old)==driver_without_regression(safe_file(root,DRIVER).read_text())
    deployed_paths=set(source)-REGRESSION-{DRIVER}
    app_paths={str(p.relative_to(root)) for p in context_files_v2(root)}
    require(app_paths<=deployed_paths,'N1 application context member missing')

    # Reparse the sealed Playwright outputs (not the producer's pass boolean).

    # The public script may also be executing as __main__; import its read-only parser.
    from parte3_cliente_campaign import native_browser_cases
    def browser(folder,name):
        raw=json.loads(e.sibling(folder,name).read_text())
        rows=native_browser_cases(raw)
        require(not raw['errors'] and rows and all(r['expectedStatus']=='passed' and
                r['nativeResults']==[{'status':'passed','retry':0}] for r in rows),'Nonpassing browser execution')
        return rows
    expected=json.loads(e.sibling(j,'browser-native-expected.json').read_text())
    raw_groups=sorted(Path(p).parent for p in e.sealed if Path(p).is_relative_to(j/'browser-cases')
                      and Path(p).name=='T2-browser-report.json')
    ordinary=[r for f in raw_groups for r in browser(f,'T2-browser-report.json')]+browser(j/'expiry','T2-browser-report.json')
    require(len(ordinary)==30 and len(expected)==31,'Incomplete N1 browser roster')
    catalogue=[]
    for stage,total in [('empty',0),('seeded',1)]:
        f=j/'catalogue'/stage; proof_cat=json.loads(e.sibling(f,'result.json').read_text())
        raw=browser(f,'native.json')
        require(len(raw)==1 and raw==proof_cat['native'] and proof_cat['command']['exit']==0
                and proof_cat['sqlTotal']==proof_cat['apiTotal']==total,'Wrong catalogue execution')
        catalogue.append(raw[0])
    require(catalogue[0]==catalogue[1],'Catalogue stage identity mismatch')
    identity=lambda r:(r['id'],r['name'],r['file'],r['line'],r['projectName'])
    require_selection([identity(r) for r in ordinary+catalogue[:1]],[identity(r) for r in expected])
    native_name='t6_integral.ClienteNotificacionesJourneyTests.test_SaleToReadAndReplayKeepsFirstRead'
    native_log=e.sibling(j,'native-unittest-private.log').read_text()
    require(receipt['browserExit']==0 and receipt['integration']=={'methods':1,'failures':0,'errors':0,'skips':0}
            and re.search(r'\('+re.escape(native_name)+r'\) \.\.\. ok$',native_log,re.M)
            and 'Ran 1 test' in native_log and native_log.rstrip().endswith('OK'),'Incomplete N1 integral execution')
    components['DeployedN1']={'mode':'RETAINED_SEPARATE_RUNTIME','browser':ordinary+catalogue[:1],
                               'catalogueExecutions':catalogue,'integral':[native_name],'imageIds':images}
    from .cliente_regression_resolution import n1_local_equivalence
    equivalence=n1_local_equivalence(refs['n1Journey']['sha256'],driver_equal and selection['enabled'],source,current,deployed_paths)
    row('DeployedN1',deployed_paths-set(equivalence),source,refs['n1Journey'],
        'Retained Binding2; exact local installer projection, not a new execution',
        constraints=[] if driver_equal else ['Journey/install driver AST differs'],applicationContext=sorted(app_paths),
        installerBranchApplicability=equivalence)
    node_exit=e.sibling(n1boot.parent,'node.exit').read_text().strip()
    node_log=e.sibling(n1boot.parent,'node.log').read_text()
    require(node_exit=='0' and all(re.search(r'^(?:#|ℹ) '+s+r'$',node_log,re.M)
                                  for s in ('pass 12','fail 0','skipped 0')),
            'Incomplete Node execution')
    node_paths={BLAZOR+'wwwroot/app.notificaciones.js','tests/e2e/ampliacion/notificaciones-state-transitions.test.mjs',
                'tests/e2e/ampliacion/notificaciones-polling.test.mjs'}
    current.update({n:digest(safe_file(root,n)) for n in node_paths})
    row('NodePolling',node_paths,n1src,refs['n1Final'],'N1 selected bytes and raw TAP counts')
    return matrix,pending
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
#
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
