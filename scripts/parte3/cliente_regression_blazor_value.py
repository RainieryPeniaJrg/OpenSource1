"""Finite C2 source contracts, not evidence of historical assembly loads."""
from decimal import Decimal
from hashlib import sha256
import json
import re

from .cliente_regression_evidence import require

TEST = 'tests/OpenSource1.SmokeTests/'
WEB = 'src/OpenSource1.Blazor/'
COMP = WEB + 'Components/'
DEC = COMP + 'EntradaDecimal.cs'
INFRA = TEST + 'TestInfrastructure/'
FACTORY = INFRA + 'BlazorSsrFactory.cs'
FORM = INFRA + 'FormulariosSsr.cs'
HTML = INFRA + 'HtmlSsr.cs'
SOURCES = {TEST+'Blazor/'+name+'Tests.cs': name for name in (
    'EntradaDecimal', 'ConversionClientesProductos', 'ConversionContabilidad',
    'ConversionDocumentosUsuarios', 'ConversionMaestros')}
PAIR_PIN = '7d7843820bb69b564a11b2a9e8650a346ba98b3abc48adaba50860c7a43311ab'
SCOPE = 'EFFECTIVE_BLAZOR_VALUE_SOURCE_CONTRACT'
MATERIAL = {
    'BV_TESTHOST_ASSERT': 'Historical Smoke adapter/testhost, xUnit discovery/conversion and assertion dispatch; TRX does not attest loaded copies.',
    'BV_BLAZOR_COPY': 'Effective BlazorApp reference copy executing the selected helper or generated Razor/page assembly.',
    'BV_SSR_HOST': 'Testing host runtime framework, effective TestServer factory/content-root and SSR/navigation behavior, not a production deploy.',
    'BV_MOQ_PROXY': 'Moq/Castle proxy and expression setup; material even for early redirects because Configurar registers doubles before the request.',
    'BV_FORM_BINDER': 'Named form handler selection, antiforgery and ASP.NET form binding/DataAnnotations for posted fields.',
    'BV_VALUE_BCL': 'Effective framework parsing, string/HTML/URI behavior, or decimal conversion/formatting at selected call sites.',
    'BV_GENERATED_REGEX': 'Generated whitespace grouping regex and framework whitespace/digit categories.',
    'BV_ASSERT_COMPARISON': 'xUnit 2.9.3 string substring/prefix overload uses CurrentCulture. Effective comparison inputs were not captured.',
    'BV_RENDER_FORMAT_PROVIDER': 'Actual rendered cells reach a provider-less date/number format or local timezone conversion; not a claim the oracle compares that cell.',
}


def validate_pairs(rows):
    pairs = sorted((r['id'], r['name']) for r in rows)
    raw = json.dumps(pairs, ensure_ascii=False, separators=(',', ':')).encode()
    require(len(pairs)==len(set(pairs))==163 and sha256(raw).hexdigest()==PAIR_PIN,
            'Wrong Blazor value exact native pairs')


def dispatch(lines, line, member, display):
    sig = re.fullmatch(r'\s*public (?:async Task|void) '+re.escape(member)+r'\(([^)]*)\)', lines[line-1])
    require(sig is not None, 'Wrong Blazor value declaration')
    params = [x.split() for x in sig[1].split(',') if x.strip()]
    if not params:
        require(not display and lines[line-2].strip()=='[Fact]', 'Wrong Blazor value Fact')
        return {}, None
    hits = []
    for i in range(line-2,-1,-1):
        text = lines[i].strip()
        if text.startswith('//'):
            continue
        found = re.fullmatch(r'\[InlineData\((.*)\)\]', text)
        if not found:
            require(text=='[Theory]', 'Unexpected Blazor value data declaration')
            break
        vals = json.loads('['+found[1]+']')
        def render(v):
            if isinstance(v,str):
                return json.dumps(v[:50],ensure_ascii=False)+('···' if len(v)>50 else '')
            # xUnit's emitted binary64 display for this source literal (not a replacement argument).
            return '1500.5074999999999' if v==1500.5075 else str(v)
        if len(vals)==len(params) and display==', '.join(k+': '+render(v) for (_,k),v in zip(params,vals))+')':
            hits.append((dict(zip((p[1] for p in params), vals)), i+1))
    require(len(hits)==1, 'Wrong or ambiguous Blazor value Theory arguments')
    return hits[0]


def decimal_steps(line, args):
    if line==88:
        return {'branch':'double-to-decimal-format','steps':['(decimal)valor from double parameter', 'decimal.ToString("0.00##", InvariantCulture)', 'Assert.Equal string (default case-sensitive ordinal)'], 'expected':args['esperado']}, {'decimal-format'}, {'BV_VALUE_BCL'}
    t = args.get('entrada', '-5,25' if line==77 else 'abc')
    steps = ['IsNullOrWhiteSpace']
    edges = set()
    def finish(branch, norma=None, expected=None):
        if line==96:
            steps.extend(['Replace default label with El precio de venta, Ordinal', 'StartsWith and DoesNotContain use CurrentCulture (accented literals)'])
        elif line in (43,104):
            steps.append('Assert.Equal compiled error constant (ordinal string)')
        elif line==70:
            steps.append('Assert.NotNull(error), not a comparison of its text')
        if line==32:
            steps.append('Assert.Equal decimal numeric value from decimal.Parse(esperado, InvariantCulture), not decimal scale')
        return {'branch':branch,'entrada':t,'steps':steps,'normalizado':norma,'expected':expected}, edges, {'BV_VALUE_BCL'} | ({'BV_GENERATED_REGEX'} if 'generated-regex' in edges else set())
    if not t.strip():
        return finish('empty-or-whitespace-zero', '0', '0')
    v=t.strip(); steps.append('Trim')
    invalid='MensajeInvalido'
    if any(c.isspace() for c in v):
        edges.add('generated-regex'); steps.append('EspaciosComoMiles GeneratedRegex before removing whitespace')
        if not re.fullmatch(r'-?[0-9]{1,3}([ \u00a0\u2009\u202f][0-9]{3})+([.,][0-9]+)?',v):
            return finish('invalid-space-group',expected=invalid)
        v=''.join(c for c in v if not c.isspace())
    negative=v.startswith('-')
    if negative:
        v=v[1:]; steps.append('strip leading minus before parsing magnitude')
    if not re.fullmatch(r'[0-9](?:[0-9.,]*[0-9])?',v):
        return finish('invalid-ascii-digit-or-edge',expected=invalid)
    i=max(v.rfind('.'),v.rfind(',')); frac=''
    def group(s, sep):
        return re.fullmatch(r'[0-9]{1,3}(?:'+re.escape(sep)+r'[0-9]{3})+',s)
    if i<0:
        branch,whole='integer',v
    else:
        sep=v[i]; other=',' if sep=='.' else '.'; before,after=v[:i],v[i+1:]
        if other in before:
            if sep in before or not group(before,other):
                return finish('invalid-mixed-group',expected=invalid)
            branch,whole,frac='mixed-last-decimal',before.replace(other,''),after
        elif sep in before:
            if not group(v,sep):
                return finish('invalid-repeated-group',expected=invalid)
            branch,whole='repeated-thousands',v.replace(sep,'')
        elif len(after)==3 and len(before)<=3 and before[0]!='0':
            return finish('ambiguous-single-separator',expected='MensajeAmbiguo')
        else:
            branch,whole,frac='single-decimal',before,after
    norma=whole+('.'+frac if frac else '')
    edges.add('decimal-parse'); steps.append('decimal.TryParse(normalized, AllowDecimalPoint, InvariantCulture)')
    if Decimal(norma)>Decimal('79228162514264337593543950335'):
        return finish('decimal-overflow',norma,invalid)
    if negative:
        steps.append('negate parsed decimal; no business/API validation')
    signed=('-' if negative else '')+norma
    require(line in (32,77) and signed==(args['esperado'] if line==32 else '-5.25'), 'Decimal branch differs from bound oracle')
    return finish(branch,norma,signed)


# Request site -> selected endpoint. Route templates are not followed through a redirect.
ROUTES = {
    '/clientes': ('Clientes','ClienteEditor','ClienteDetail','ClienteNew'),
    '/productos': ('Productos','ProductoEditor','ProductoDetail','ProductoNew'),
    '/cuentas-contables': ('CuentasContables','CuentaContableEditor'),
    '/grupos-contables': ('GruposContables','GrupoContableEditor'),
    '/grupos-cliente-contable': ('GruposClienteContable','GrupoClienteContableEditor'),
    '/setups-contables': ('SetupsContables','SetupsContables'),
    '/admin/users': ('UserManagement','UsuarioNuevo','UserProfile'),
    '/diarios-inventario': ('DiariosInventario','LoteDiarioEditor'),
    '/facturas-venta': ('FacturasVentaBorradores','FacturaVentaNueva','FacturaVentaBorrador'),
    '/notas-credito-venta': ('NotasCreditoVentaBorradores',),
    '/unidades-medida': ('UnidadesMedida','UnidadMedidaEditor'),
    '/terminos-pago': ('TerminosPago','TerminoPagoEditor'),
    '/categorias-producto': ('CategoriasProducto','CategoriaProductoEditor'),
    '/almacenes': ('Almacenes','AlmacenEditor'),
}
CLIENT = 'ConversionClientesProductos'
ACCT = 'ConversionContabilidad'
DOC = 'ConversionDocumentosUsuarios'
MASTER = 'ConversionMaestros'
# Entry line keys are bound to the immutable C2 source. Group only shared request logic;
# the exact InlineData route/query and oracle select the endpoint and subtype at runtime.
SSR = {
 CLIENT: {
 25: ('redirect', 'Preserve raw Query on /new alias; target is not fetched.'),
 36: ('redirect', 'edit=true on both details navigates before permissions/entity reads; return to same detail.'),
 50: ('render', 'GetByIdAsync mock; client nullable image/term/credit fields or product stock/options; build edit link, no legacy form.'),
 64: ('redirect', 'Parse legacy editId, normalize return list and drop legacy control; no list load.'),
 79: ('render', 'New-form defaults/options; multipart markup only, no upload/submit.'),
 92: ('render', 'Admin maps client response into edit model; Ejecutor remains without modify action; form handler remains.'),
 106: ('render', 'Product response copies category/unit fields and formats prices invariantly; local cancel goes to detail.'),
 118: ('post', 'Ejecutor render hides action; delivered named edit form still maps fields on no-load branch; mock UpdateAsync returns simulated 403 message, not API authorization.'),
 136: ('post', 'Client edit binds name/email, trims mapped fields, defaults absent optional values, updates mock and replaces previous ok query.'),
 152: ('render', 'Both paged singleton DTOs drive list/grid branches; valid selection links, card actions, no legacy href.'),
 176: ('render', 'Well-formed GUID absent from current singleton page; disabling and no detail/link, not a lookup of missing ID.'),
 189: ('render', 'Client grid with card menu; ordinal IndexOf/LastIndexOf delimit the inspected DOM substring; no client script executed.'),
 208: ('redirect', 'Legacy focusId -> sel, distinguishing entity and preservation of product ok/client view.'),
 222: ('render', 'Bind selection, discard presentation-only showFilters/report, preserve sel in encoded editor/new URLs.'),
 235: ('render', 'Client new vs edit markup; edit readback plus invariant credit formatting, generated-code hint only on new.'),
 247: ('post', 'Bind and trim name/email; mock CreateAsync predicate checks NombreComercial; follow returned list via explicit second GET to check created banner.'),
 270: ('render', 'Delayed tasks: new client waits for payment terms, edit client/product await the selected entity; new product does not invoke either delayed detail callback. SSR reaches final editor markup.'),
 },
 ACCT: {
 26: ('render', 'Admin selects typed editor, named handler and typed/local cancel; no submit or inline toolbar.'),
 45: ('redirect', 'Legacy editId selects editor; preserve group Producto/setup Iva query and drop editId from decoded return URL.'),
 65: ('render', 'List uses selected client/list overload and toolbar; group Producto/setup Iva route propagates type; no inline write form.'),
 80: ('render', 'Loaded account page: selected ID present vs absent drives toolbar/link and aria-current.'),
 94: ('render', 'Map account Numero/Nombre/etc and Xmin 41 into update controls; no POST.'),
 107: ('render', 'Unmatched account lookup returns null; not-found text and no save.'),
 123: ('render', 'Selected GetById mock throws; groups use enum, setup defaults to General generic response; show load failure not null-result message.'),
 141: ('post', 'Bind UpdateInput (including Xmin=41), trim Numero/Nombre into CuentaContableInput; mock Verify checks name and Xmin.'),
 160: ('post', 'Supervisor CanAdd false affects controls, but posted form reaches mock CreateAsync returning explicit denial; HTML response, not real API.'),
 180: ('post', 'Resolve Producto enum and trim code/description; CreateAsync mock, redirect keeps tipo=producto.'),
 194: ('render', 'Inventory setup loads its descriptor/options; reject non-local cancel return, retain tipo=inventario.'),
 206: ('render', 'xyz fails descriptor selection; invalid type warning instead of implicit default branch.'),
 217: ('render', 'Supervisor new General setup lacks CanAdd; group and account option fetches explicitly verified Never.'),
 232: ('render', 'Group client GetById mock unconfigured/null; exit before account options (Verify Never).'),
 244: ('post', 'IVA descriptor reads GetByIdAsync<SetupIvaResponse>, maps paired IVA groups and account/percentage/Xmin; invariant formatted 18, parse submitted 16.00 and enum 1, then reflection predicate checks payload Xmin and identifier.'),
 },
 DOC: {
 33: ('render', 'New route uses page-specific named form: journal options, invoice header or user form; no submission.'),
 49: ('redirect', 'Legacy query maps journal to /editar but invoice/note directly to draft detail; return list omits editId.'),
 65: ('render', 'User list legacy new=true returns redirect; second request aliases profile edit and renders lookup result; third new-editor GET shows email field.'),
 79: ('render', 'ListUsers mock singleton; exact string selection u-1 vs absent u-9 controls edit; no delete.'),
 97: ('post', 'Bind and validate named user input; pass email/name/test password to a mocked CreateAsync and escape success query; no Identity store.'),
 112: ('post', 'Journal create binds Guid and code/name/default blocked; trim strings into LoteDiarioInput; mock predicate checks template and code.'),
 128: ('post', 'Map saved journal code and Xmin, then bind new template/code and Xmin=7; UpdateLoteAsync selects route id and local filtered return.'),
 150: ('post', 'Supervisor lacks CanAdd so no save button; forced form still creates via mock which returns failure text.'),
 170: ('render', 'ListLotes paged result: compare selected GUID against page and generate/disable edit/delete affordances.'),
 185: ('render', 'Facturas ListBorradores returns Abierta/Liberada; selected open can edit/delete, released retains view without those actions.'),
 202: ('post', 'Load society and draft options; bind nullable/default dates and selected society Guid into header payload; CreateBorradorAsync mock supplies ID used in redirect.'),
 220: ('render', 'Shared header in create vs editable open draft; nullable/default vs required date fields, fixed DateOnly response formatted for edit, missing selected society appended from saved row, distinct series names/options.'),
 258: ('render', 'List mock returns string id with space/slash; URI-escape segment before composing link; no edit request.'),
 276: ('render', 'List route renders toolbar instead of inline forms; note list may return default/unconfigured mock result; no draft update.'),
 },
 MASTER: {
 28: ('render', 'Admin renders entity-specific named form and save/cancel; category loads parent options; no submit.'),
 45: ('redirect', 'Legacy editId before list load; link preserves unidad codigo=K only for that case.'),
 62: ('render', 'Select typed ListAsync and toolbar; unit singleton vs other empty/default mock lists, no inline create.'),
 79: ('render', 'Parse sel=abc as no GUID, no propagation to links; assert regex-absence and disabled edit.'),
 92: ('render', 'Unit singleton; compare GUID membership, distinguish absent selection from row aria-current.'),
 108: ('render', 'List plus DeleteId lookup opens confirmation form; cancel URL keeps codigo and selected GUID; no delete call.'),
 119: ('post', 'Bind DeleteInput.Id in list form, mock DeleteAsync succeeds; redirect keeps codigo and adds deleted.'),
 133: ('post', 'Bind Decimales=2 and trim padded KG/name into UnidadMedidaInput; mock predicate and filtered local redirect.'),
 150: ('post', 'Decode supplied return URL, reject protocol-relative or absolute branch; render local cancel and redirect to local list on mock create.'),
 169: ('post', 'Map stored unit to edit input (UND); bind posted values (UNI, 0), trim text and call mock UpdateAsync with route id.'),
 186: ('render', 'Different GUID yields null from mock; not-found distinct from exception/no save.'),
 197: ('post', 'Supervisor hides save; submitted form invokes mock CreateAsync which returns denial as HTML.'),
 221: ('render', 'Selected editor GetByIdAsync throws; show entity-specific complete error, not null/not-found; no save.'),
 238: ('render', 'Parent ListAllAsync throws; new category allowed without nullable parent, show warning and keep form.'),
 251: ('render', 'Parent options and category GetByIdAsync both throw; two messages and edit cannot proceed.'),
 266: ('render', 'Select default vs non-default almacén from two-item page; default disallows delete but edit remains enabled.'),
 },
}


def endpoint(url):
    path=url.split('?',1)[0]
    base=next((k for k in ROUTES if path==k or path.startswith(k+'/')),'')
    require(bool(base),'Unsupported Blazor value endpoint: '+path)
    tail=path[len(base):].split('/')[1:]
    pages=ROUTES[base]
    if not tail or tail==['borradores']: return pages[0]
    if tail==['new']: return pages[3]
    if tail in (['nuevo'],['nueva']) or (tail[-1]=='editar' and base!='/admin/users'): return pages[1]
    return pages[2]


def ssr_contract(family,line,args,body):
    mode,branch=SSR[family][line]
    # Only request literals, plus the argument which actually supplies the requested URL.
    urls=list(dict.fromkeys(re.findall(r'(?:"|\$")(/[^"\n]+)', body)))
    urls=[url for url in urls if not url.startswith('//') and any(url==k or url.startswith((k+'/',k+'?')) for k in ROUTES)]
    override=args.get('origen') or args.get('ruta') or args.get('lista')
    if family==CLIENT and line==50:
        override='/'+args['ruta']+'/'+args['id']
    if override:
        urls=[override]
    # Facts with multiple requests: bind concrete routed components, not URLs appearing only in assertions.
    special = {
        (CLIENT,36): ['/clientes/{IdCliente}?edit=true','/productos/{IdProducto}?edit=true'],
        (CLIENT,247): ['/clientes/nuevo','/clientes?view=list'],
        (DOC,65): ['/admin/users?new=true','/admin/users/u-1/editar','/admin/users/nuevo'],
        (DOC,202): ['/facturas-venta/nueva'],
        (DOC,220): ['/facturas-venta/nueva','/facturas-venta/borradores/{borradorOtro}'],
    }
    urls=special.get((family,line),urls)
    # Other facts' expected redirect locations are not another GET. Keep their first
    # route unless the test actually has independently routed requests.
    if not override and (family,line) not in special and (family,line) not in ((CLIENT,152),(CLIENT,235)):
        urls=urls[:1]
    require(urls,'No scoped SSR request')
    pages={endpoint(url) for url in urls}
    extras=set()
    def add(*names): extras.update(COMP+n for n in names)
    app='src/OpenSource1.Application/'
    if pages & {'GruposContables','GrupoContableEditor'}:
        extras.add(app+'Features/GruposContables/TiposGrupoContable.cs')
    if 'SetupsContables' in pages:
        extras.add(app+'Features/SetupsContables/TiposSetupContable.cs')
    if mode!='redirect':
        if any(p.endswith('Editor') or p in ('FacturaVentaNueva','FacturaVentaBorrador','SetupsContables','UsuarioNuevo') for p in pages):
            if not ('SetupsContables' in pages and line==65): add('EntityFormPage.razor')
        if any(p in {'Clientes','Productos','ClienteDetail','ProductoDetail','CuentasContables','GruposContables','GruposClienteContable','DiariosInventario','FacturasVentaBorradores','NotasCreditoVentaBorradores','UserManagement','UnidadesMedida','TerminosPago','CategoriasProducto','Almacenes'} for p in pages) or (family==ACCT and line==65):
            add('PageToolbar.razor')
        if (family,line) in {(CLIENT,152),(CLIENT,189),(DOC,258)} or (family==CLIENT and line==222):
            add('TarjetaAcciones.razor')
        if 'ClienteEditor' in pages:
            add('ClienteEditorForm.cs','EntradaDecimal.cs')
            if line!=118: add('TerminoPagoOpciones.cs','GruposContablesOpciones.cs')
        if 'ProductoEditor' in pages:
            add('ProductoEditorForm.cs','ProductoOpciones.cs','GruposContablesOpciones.cs','EntradaDecimal.cs')
        if (family,line)==(ACCT,244): add('EntradaDecimal.cs')
        if family==CLIENT and line in (136,247): extras.add(WEB+'Services/LocalFileStorageService.cs')
        if 'SetupsContables' in pages and line not in (206,217): add('SetupContableFormulario.cs','GruposContablesOpciones.cs')
        if pages & {'FacturaVentaNueva','FacturaVentaBorrador'}: add('CabeceraFacturaFields.razor','VentasOpciones.cs','SeriesOpciones.cs','EntradaFecha.cs')
        if 'FacturaVentaBorrador' in pages: add('Documento/DocumentoCabeceraEditable.razor')
        if family==DOC and line==185: add('EntradaFecha.cs')
        if pages!={'UsuarioNuevo'}:
            add('PermisosPagina.cs')
            extras.add(app+'Security/ApplicationPolicies.cs')
    if pages not in ({'ClienteNew'},{'ProductoNew'},{'UsuarioNuevo'}) or mode=='post': add('RetornoLocal.cs')
    paths={FACTORY,INFRA+'PermisosTestAuthHandler.cs',WEB+'Program.cs',COMP+'Routes.razor','test.slnx'} | extras
    paths.update(COMP+'Pages/'+p+'.razor' for p in pages)
    if 'HtmlAsync(' in body or 'Decodificar(' in body: paths.add(HTML)
    if 'FormulariosSsr.' in body: paths.add(FORM)
    edges={'testserver','ssr','di-test-auth','moq-api-client','uri-query'}
    gaps={'BV_SSR_HOST','BV_MOQ_PROXY','BV_VALUE_BCL'}
    if mode=='post':
        edges.add('named-form-post'); gaps.add('BV_FORM_BINDER')
    subtype=''
    if (family,line)==(MASTER,150):
        subtype='protocol-relative' if args['returnUrlHostil'].startswith('%2F%2F') else 'absolute'
    elif (family,line)==(CLIENT,270):
        subtype=('edit-detail-await' if '/editar' in urls[0] else
                 'new-terms-await' if args['entidad']=='cliente' else 'new-no-delayed-detail')
    if (family,line) in {(CLIENT,152),(CLIENT,176),(CLIENT,189),(CLIENT,222),(CLIENT,247),(ACCT,80),(MASTER,92),(MASTER,108)}:
        gaps.add('BV_RENDER_FORMAT_PROVIDER')
    return {'branch':branch,'subtype':subtype or None,'requests':urls,'endpointComponents':sorted(pages),
            'mode':'ssr-'+mode,'fixtureBoundary':'WebApplicationFactory<BlazorApp.Program>, Testing, explicit content root, HTTPS TestServer and no auto-redirect. Configurar swaps typed clients in DI before request; unresolved typed clients have the fixture discard address, not a deployed API. No PG fixture or browser.'}, paths,edges,gaps


def contract(root,row,binding,observed):
    from .cliente_regression_applicability import safe_digest,safe_file
    src=binding['source']; family=SOURCES[src]; line=binding['methodLine']
    name,_,display=row['name'].partition('(')
    lines=safe_file(root,src).read_text(encoding='utf-8-sig').splitlines()
    args,inline=dispatch(lines,line,name.rsplit('.',1)[-1],display)
    body='\n'.join(lines[line:next((i for i in range(line,len(lines)) if lines[i]=='    }'),len(lines))])
    if src.endswith('/EntradaDecimalTests.cs'):
        result,edges,gaps=decimal_steps(line,args)
        result.update(mode='direct-static-decimal', fixtureBoundary='Static class call; no component instantiation, form binding, DI, HTTP or database. Negative input does not call API.')
        paths={DEC}
    else:
        result,paths,edges,gaps=ssr_contract(family,line,args,body)
    if re.search(r'Assert\.(Contains|DoesNotContain|StartsWith)\(',body): gaps.add('BV_ASSERT_COMPARISON')
    paths.add(src)
    inputs={}
    for p in sorted(paths):
        require(p in observed and observed[p]==safe_digest(root,p),'Unbound Blazor value consumed source: '+p)
        inputs[p]=observed[p]
    return {**result,'arguments':args,'inlineDataLine':inline,'inputs':inputs,'edges':sorted(edges),
            'historicalGaps':sorted(gaps|{'BV_TESTHOST_ASSERT','BV_BLAZOR_COPY'})}
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
#
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
