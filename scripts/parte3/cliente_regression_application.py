"""Exact C2 Application selection; source dispatch, not observed module loads."""
import json
import re
from hashlib import sha256

from .cliente_regression_evidence import require

TEST = 'tests/OpenSource1.SmokeTests/Application/'
APP = 'src/OpenSource1.Application/'
CORE = 'src/OpenSource1.Core/Common/'
IDENT = 'src/OpenSource1.Infrastructure/Identity/'
CTRL = 'src/OpenSource1.Api/Controllers/FacturasVentaController.cs'
SSR = 'src/OpenSource1.Blazor/Security/PoliticasBlazor.cs'
SOURCES = frozenset(TEST+p+'.cs' for p in (
    'Behaviors/TransactionBehaviorTests','Behaviors/ValidationBehaviorTests','Data/NumeracionBorradorTests',
    'Security/PermisosTests','Security/ProductionHttpSecurityTests','Security/VendedorAuthorizationTests','Storage/RutaImagenTests'))
SHARED = {'APP_SMOKE_XUNIT_DISPATCH': 'C2 native TRX binds selection and outcomes, not effective VSTest/testhost/adapter and xUnit assertion/dispatch copies.'}
MATERIAL = {
    'APP_BEHAVIOR_MEDIATR_COPY':'MediatR generic IRequest/IPipelineBehavior and next delegate, not mediator registration or dispatch via Send.',
    'APP_MOQ_PROXY_COPY':'Moq setups/verification and Castle interface proxies actually used, not real repositories or transactions.',
    'APP_FLUENTVALIDATION_COPY':'ValidationContext, ValidationResult, ValidationFailure and IValidator proxy, not production validators.',
    'APP_AUTHORIZATION_DI_FRAMEWORK':'Authorization DI/options/provider/handlers and claims; no HTTP, JWT validation or EF session.',
    'APP_ASPNET_PROXY_OPTIONS_FRAMEWORK':'In-memory configuration keys and forwarded-header option collections plus IPAddress parsing; no forwarded request or middleware invocation.',
    'APP_CONTROLLER_ATTRIBUTE_METADATA_COPY':'Exact controller action and MVC AuthorizeAttribute metadata; method body is never called.',
    'APP_PATH_BCL':'Ordinal string, slicing and ASCII checks on selected branch; no filesystem resolution or read.',
    'APP_RESULT_RUNTIME_COPY':'Core Result/Error and generated record value/accessor behavior where reached; Smoke main DLL does not attest their load.',
    'APP_RUNTIME_SOURCE_COPY':'Exact managed product assemblies implementing the listed runtime methods, not every project reference.',
    'APP_PERMISSION_REFLECTION_RUNTIME':'BCL GetNestedTypes/GetFields/GetRawConstantValue and ordinal LINQ/hash filters where reached.',
    'APP_RESULT_REFLECTION_RUNTIME':'BCL GetMethod/Invoke for Result<string>.Fallo(Error[]) plus failure accessor callback.',
}


def validate_pairs(rows):
    pairs = sorted((r['id'],r['name']) for r in rows)
    require(len(pairs)==len(set(pairs))==101 and sha256(json.dumps(pairs,separators=(',',':')).encode()).hexdigest()==
            '9e7eeddf003b130bb4d63b473a9e3604f4d204e63a87c41b5851fab1b97267c9', 'Wrong Application exact native pairs')


def arguments(text, line, member, display):
    lines=text.splitlines(); match=re.fullmatch(r'\s*public (?:async Task|void) '+re.escape(member)+r'\(([^)]*)\)',lines[line-1])
    require(match is not None,'Wrong Application declaration')
    names=[s.split()[-1] for s in match[1].split(',') if s.strip()]
    if not names:
        require(not display and lines[line-2].strip()=='[Fact]','Wrong Application fact dispatch')
        return None
    matches=[]
    for line in reversed(lines[:line-1]):
        line=line.strip()
        if line.startswith('//'):
            continue
        literal=re.fullmatch(r'\[InlineData\((.*)\)\]',line)
        if not literal:
            break
        data=re.sub(r'nameof\(FacturasVentaController\.(\w+)\)',r'"\1"',literal[1]).replace(r'\0',r'\u0000')
        vals=json.loads('['+data+']')
        def render(v):
            if isinstance(v,str):
                return json.dumps(v[:50],ensure_ascii=False).replace(r'\u0000',r'\0')+('···' if len(v)>50 else '')
            return 'null' if v is None else str(v)
        if len(vals)==len(names) and display==', '.join(k+': '+render(v) for k,v in zip(names,vals))+')':
            matches.append(dict(zip(names,vals)))
    require(len(matches)==1,'Wrong Application Theory arguments')
    return matches[0]


TX = {
    'Handle_ConICommand_PeroYaHayTransaccionActiva_NoAbreOtra':('active-command','HayTransaccionActiva:true','next:Result.Exito'),
    'Handle_ConICommand_YResultadoExitoso_AbreYConfirmaTransaccion':('new-command-success','HayTransaccionActiva:false','BeginTransactionAsync:fake scope','next:Result.Exito','Result.EsFallo:false','CommitAsync','FakeAmbito.DisposeAsync'),
    'Handle_ConICommand_YResultadoFallido_DeshaceLaTransaccion':('new-command-failure','HayTransaccionActiva:false','BeginTransactionAsync:fake scope','next:prebuilt Result.Fallo','Result.EsFallo:true','RollbackAsync','FakeAmbito.DisposeAsync'),
    'Handle_ConIQuery_NoAbreTransaccion':('query-short-circuit','not ICommand; no active-state lookup','next:Result.Exito'),
}
VAL = {
    'Handle_ConValidadorQueFalla_NoInvocaHandler_YDevuelveResultadoFallido':('explicit-error','ValidateAsync:mock','ConstruirRespuestaFallida','Result.Fallo:explicit error code','no next'),
    'Handle_ConValidadorQueFalla_YResponseGenerico_DevuelveResultadoDeTFallido':('generic-default-error','ValidateAsync:mock','ConstruirRespuestaFallida','GetMethod(Fallo,Error[]).Invoke','default code','Throws callback:Result<string>.Valor','no next'),
    'Handle_ConValidadoresQuePasan_InvocaHandler':('validator-pass','ValidateAsync:empty mock result','next:Result.Exito'),
    'Handle_SinValidadoresRegistrados_InvocaHandler':('empty-validator-list','Any:false','next:Result.Exito'),
}
NUM = {
    'ConSeriesElegidas_NoLeeLaConfiguracion':('explicit-credit-note-series','ValidarSerieAsync:Registro/NotaCreditoVenta','SiguienteAsync:Borrador/BorradorNotaCreditoVenta','construct SeriesBorradorNumeradas'),
    'ErrorSinCampo_SinTransaccion_PasaTalCual':('unmapped-error','ValidarSerieAsync:Registro/FacturaVenta','SiguienteAsync:Borrador/BorradorFacturaVenta','EnCampo:null unchanged'),
    'SerieBorradorInvalida_ErrorEnSerieBorradorId_YSinConfiguracion_TalCual':('two-dispatches','explicit:ValidarSerieAsync then SiguienteAsync then EnCampo:SerieBorradorId','missing registro:SerieConfiguradaAsync:FacturaVenta fails before validation; propagate TipoDocumento'),
    'SerieRegistroInvalida_ErrorEnSerieRegistroId_YNoNumera':('invalid-registration','ValidarSerieAsync:Registro/FacturaVenta','EnCampo:SerieRegistroId','no SiguienteAsync'),
    'SinConfiguracionDelTipoDeBorrador_TalCual_YNoValidaNiNumera':('missing-draft-config','SerieConfiguradaAsync:BorradorNotaCreditoVenta','Result.Fallo(origen):TipoDocumento','no validation or numbering'),
    'SinSeries_UsaLasConfiguradas_ValidaLaDeRegistro_YNumeraConLaDeBorrador':('configured-invoice-series','SerieConfiguradaAsync:BorradorFacturaVenta then FacturaVenta','ValidarSerieAsync:Registro','SiguienteAsync:Borrador','construct SeriesBorradorNumeradas and record equality'),
}
PERM = {
    'Catalogo_Contiene_Los_Permisos_Esperados_Por_Modulo':('compile-time constants','nested Permisos constants inlined; no runtime catalogue access'),
    'All_Recolecta_Exactamente_Los_26_Permisos_Del_Catalogo_Sin_Duplicados':('catalogue reflection','Permisos.All:CollectAll/CollectFromType','Distinct(OrdinalIgnoreCase)'),
    'Administrador_Tiene_Absolutamente_Todos_Los_Permisos_Del_Catalogo':('administrator','ParaRol:Permisos.All.ToArray','OrderBy(OrdinalIgnoreCase)'),
    'Supervisor_Tiene_Exactamente_Consultar_Y_La_Familia_Modificar':('supervisor','ParaRol:Filtrar consultar+modificar families','EsDeFamilia','test EsAccion callback'),
    'Ejecutor_Tiene_Exactamente_Consultar_Y_La_Familia_Agregar':('executor','ParaRol:Filtrar consultar+agregar families','EsDeFamilia','test EsAccion callback'),
    'Solo_Administrador_Tiene_Permisos_De_Eliminar':('delete only administrator','Permisos.All/EsAccion eliminar','Assert.All callback:ParaRol administrator/supervisor/executor'),
    'Rol_Desconocido_No_Recibe_Ningun_Permiso_Fino':('unknown role default','ParaRol:default empty; no Permisos.All access'),
}
ACTION = {**dict.fromkeys(('CreateBorrador','CopiarABorrador','CreateLinea'),'CanCapturarFactura'),
          **dict.fromkeys(('UpdateBorrador','UpdateLinea','LiberarBorrador','ReabrirBorrador','PostearBorrador'),'CanEmitirFactura'),
          **dict.fromkeys(('DeleteBorrador','DeleteLinea'),'CanDelete')}
ROLE = {'CanConsult':('Administrador','Supervisor','Ejecutor','Vendedor'),'CanAdd':('Administrador','Ejecutor'),
        'CanModify':('Administrador','Supervisor'),'CanDelete':('Administrador',),'CanAdministrar':('Administrador',),
        'CanCapturarFactura':('Administrador','Ejecutor'),'CanEmitirFactura':('Administrador','Supervisor')}


def path_step(ruta, carpeta):
    if ruta is None or ruta=='':return ('null' if ruta is None else 'empty', 'String.IsNullOrEmpty')
    prefix=f'/uploads/{carpeta}/'
    if not ruta.startswith(prefix):return ('prefix-mismatch', 'String.IsNullOrEmpty','StartsWith(Ordinal)')
    name=ruta[len(prefix):]; e=('String.IsNullOrEmpty','StartsWith(Ordinal)','filename slice','length check')
    if not name or len(name)>255:return ('empty-filename' if not name else 'over-255',*e)
    e+=('leading-dot check',)
    if name.startswith('.'):return ('leading-dot',*e)
    e+=('Contains(double-dot, Ordinal)',)
    if '..' in name:return ('double-dot',*e)
    e+=('Enumerable.All:EsCaracterPermitido/char.IsAsciiLetterOrDigit',)
    return ('ascii-filename' if re.fullmatch(r'[A-Za-z0-9._-]+',name) else 'invalid-character',*e)


def contract(root,row,binding,observed):
    from .cliente_regression_applicability import safe_digest,safe_file
    source=binding['source']; head,sep,display=row['name'].partition('('); cls,member=head.rsplit('.',2)[-2:]
    args=arguments(safe_file(root,source).read_text(encoding='utf-8-sig'),binding['methodLine'],member,display)
    inputs={source}; gaps=set(SHARED); mode='direct'; nonuse=[]
    def app(*paths):inputs.update(APP+p+'.cs' for p in paths)
    def core(*paths):inputs.update(CORE+p+'.cs' for p in paths)
    def used(*kinds):gaps.update(kinds)
    if cls=='TransactionBehaviorTests':
        branch,*edges=TX[member]; mode='direct-mock-uow'
        app('Common/Behaviors/TransactionBehavior','Common/Messaging/ICommand','Data/UnitOfWork/IUnitOfWork'); core('Result')
        if branch=='new-command-failure':core('Error')
        edges=['TransactionBehavior.Handle','Moq<IUnitOfWork> setup/verify',*edges]; nonuse=['No service provider or Send; directly invokes Handle and substitutes IUnitOfWork and disposable scope.']
        used('APP_BEHAVIOR_MEDIATR_COPY','APP_MOQ_PROXY_COPY','APP_RESULT_RUNTIME_COPY')
    elif cls=='ValidationBehaviorTests':
        branch,*edges=VAL[member]; mode='direct-validator-behavior'
        app('Common/Behaviors/ValidationBehavior'); core('Result'); used('APP_BEHAVIOR_MEDIATR_COPY','APP_RESULT_RUNTIME_COPY')
        if branch!='empty-validator-list':used('APP_FLUENTVALIDATION_COPY','APP_MOQ_PROXY_COPY'); edges=['ValidationContext<T>','ValidationResult.Errors',*edges]
        if 'error' in branch:core('Error')
        if branch=='generic-default-error':used('APP_RESULT_REFLECTION_RUNTIME')
        edges=['ValidationBehavior.Handle',*edges]; nonuse=['Supplied empty collection or validator proxies; no production validator registration/mediator Send.']
    elif cls=='NumeracionBorradorTests':
        branch,*edges=NUM[member]; mode='direct-mock-generator'
        app('Data/NumeracionBorrador','Data/IGeneradorNumeroDocumento'); core('Result','NumeroGenerado'); inputs.add('src/OpenSource1.Core/Enums/TipoDocumentoSerie.cs')
        if branch not in ('explicit-credit-note-series','configured-invoice-series'):core('Error')
        edges=['NumerarBorradorAsync','strict IGeneradorNumeroDocumento proxy; fixed DateOnly, synthetic Guid identities',*edges]; used('APP_RESULT_RUNTIME_COPY','APP_MOQ_PROXY_COPY'); nonuse=['All generator calls target strict Moq interface; no real DB, series locks or transactional session.']
    elif cls=='ProductionHttpSecurityTests':
        mode='direct-proxy-options'; app('Security/ProductionHttpSecurity'); used('APP_ASPNET_PROXY_OPTIONS_FRAMEWORK')
        branch='invalid IP throws' if member=='Proxy_DireccionInvalida_FallaCerrado' else 'explicit single IP added'
        require(member in ('Proxy_DireccionInvalida_FallaCerrado','Proxy_ConfiaSoloEnDireccionesExplicitasYUnSalto'),'Wrong proxy method')
        edges=['ConfigurationBuilder.AddInMemoryCollection/Build','ForwardedHeadersOptions.ctor','ConfigureProxy:clear known proxies/networks, limit 1','GetSection/GetChildren/ToArray','IPAddress.TryParse', 'Assert.Throws callback; invalid parse short-circuit' if branch.startswith('invalid') else 'IPAddress.Equals(any); KnownProxies.Add and Assert.Contains']
        nonuse=['Direct ConfigureProxy with in-memory dictionary; no Program, WebApplicationFactory, request, middleware or environment/config files.']
    elif cls=='RutaImagenTests':
        mode='lexical-path'; app('Storage/RutaImagen'); used('APP_PATH_BCL'); nonuse=['Only RutaImagen methods, string slices and predicates; neither file APIs, path normalization/decoding, network nor DB.']
        if args is None:
            if member=='NombreDe_DevuelveElFicheroDeUnaRutaValida':branch,edges='filename-slice',['RutaImagen.NombreDe:offset slice; does not call validation']
            else:
                require(member=='Validar_NombreDemasiadoLargo_SeRechaza','Wrong path fact'); branch,edges='255-inclusive and 256-rejected',['RutaImagen.EsValida/MensajeDeError',*path_step('/uploads/clientes/'+'a'*255,'clientes')[1:],'length reject before index/predicate at 256']
        else:
            branch,*steps=path_step(args['ruta'],args['carpeta']); ok=branch in ('null','empty','ascii-filename'); require(ok==member.startswith('Validar_RutasLegitimas_'),'Wrong Application Theory path outcome')
            edges=['RutaImagen.EsValida and Validar both call MensajeDeError',*steps]
            if not ok:core('Error'); used('APP_RESULT_RUNTIME_COPY'); edges+=['Validar constructs Error; code and ImagePath field']
    elif cls in ('PermisosTests','VendedorAuthorizationTests') and args is None:
        mode='direct-permission-catalogue'; app('Security/Permisos')
        if cls=='PermisosTests':branch,*edges=PERM[member]
        else:
            require(member=='Vendedor_PuedeCapturarYEmitirFactura_SinEscriturasGlobales','Wrong salesperson fact')
            branch,edges='salesperson exact entries',['ParaRol:Vendedor literal permission list','ApplicationRoles.All','ordinal EndsWith callback']
        if branch not in ('compile-time constants','catalogue reflection'):app('Security/PermisosPorRol','Security/ApplicationRoles')
        if branch not in ('compile-time constants','unknown role default','salesperson exact entries'):used('APP_PERMISSION_REFLECTION_RUNTIME'); edges+=['Permisos.All:recursive nested literal reflection']
        nonuse=['Catalogue constants/collection and role mapper only; no principal middleware, host, authentication or store.']
    else:
        require(cls=='VendedorAuthorizationTests' and args is not None,'Wrong Application semantic method')
        mode='ssr-policy-di' if member.startswith('Ssr_') else 'api-policy-di'; policy=args.get('policy'); role=args.get('role','Vendedor')
        app('Security/ApplicationPolicies','Security/Permisos'); used('APP_AUTHORIZATION_DI_FRAMEWORK')
        edges=['ServiceCollection.AddLogging; BuildServiceProvider','I​AuthorizationService.AuthorizeAsync(principal, null, policy)'.replace('\u200b','')]
        if 'action' in args:
            policy=ACTION[args['action']]; inputs.add(CTRL); used('APP_CONTROLLER_ATTRIBUTE_METADATA_COPY'); edges+=['typeof(FacturasVentaController).GetMethod('+args['action']+')','GetCustomAttributes<AuthorizeAttribute>().Single.Policy; no action invocation']
        invoice=policy in ('CanCapturarFactura','CanEmitirFactura')
        if mode=='ssr-policy-di':
            inputs.add(SSR); edges+=['PoliticasBlazor.Configurar:DefaultAuthorizationPolicyProvider','authenticated + coarse claim OR invoice claim' if invoice else 'RequireClaim(permission, '+policy+')']; success=invoice; reason='fine invoice claim after absent coarse claim' if invoice else 'missing exact coarse claim'
        else:
            app('Security/ApplicationRoles'); inputs.update(IDENT+p+'.cs' for p in ('DependencyInjection','PermissionPolicyProvider','PermissionAuthorizationHandler'))
            edges+=['AddApplicationIdentity(empty IConfiguration)','PermissionPolicyProvider:GetPolicyAsync non-fine name -> default provider','PermissionAuthorizationHandler resolved; typed requirement not present; no fine-claim handler body']
            success=role in ROLE[policy] or invoice and role=='Vendedor'; reason='role match' if role in ROLE[policy] else 'fine invoice claim' if success else 'role/claim mismatch'; edges+=['authenticated assertion: role then invoice claim' if invoice else 'RolesAuthorizationRequirement']
        require(success==args['expected'],'Wrong Application Theory policy branch')
        branch=f'{role}:{policy}:{reason}'; nonuse=['Synthetic ClaimsIdentity and DI authorization only. No host startup, StartAsync, JWT authentication, SignInManager, EF store resolution or HTTP.']
    if mode!='direct-permission-catalogue' or branch!='compile-time constants':used('APP_RUNTIME_SOURCE_COPY')
    for p in sorted(inputs):
        require(observed.get(p) and safe_digest(root,p)==observed[p],'Unbound Application consumed source: '+p)
    return {'mode':mode,'branch':branch,'edges':edges,'inputs':{p:observed[p] for p in sorted(inputs)},
            'historicalGaps':sorted(gaps),'arguments':args,'nativeArgumentDisplay':'('+display if sep else None,
            'basis':'C2_SOURCE_CONTRACT_NOT_NEW_EXECUTION','setup':'Implicit test constructor; no user placement fixture/collection/base.', 'sourceNonUse':nonuse}
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
#
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
