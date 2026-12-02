"""Source contracts audited against the C2 Core callers (not a CLR load trace)."""
import json
import re
from hashlib import sha256


from .cliente_regression_evidence import require

CORE = 'src/OpenSource1.Core/'
TEST = 'tests/OpenSource1.SmokeTests/Core/'
PAIR_PIN = '0817a8dbde76414d5efaba4a52f1c4dfd7b0f924ece6685768a05280e532b4f8'
FORMAT = 'Common/FormatoNumeroSerie.cs'
CALC = 'Common/CalculoNumeroSerie.cs'
RESULT = 'Common/Result.cs'
ERROR = 'Common/Error.cs'
DOMAIN = 'Common/ErroresDeDominioException.cs'
VALUE = 'Abstractions/ValueObject.cs'

# For facts the body supplies literal arguments (bound by the full source digest).
# For theories, inline values below are read from the exact C2 declaration.
FACTS = {
    'ValueObjectTests': {
        'TiposDistintos_ConMismoComponente_NoSonIguales': 'different-runtime-types|ValueObject.Equals:GetType (no equality enumeration)',
        'MismoTipo_ConMismoComponente_SonIguales': 'same-type-and-component|ValueObject.Equals|Codigo.GetEqualityComponents:iterator|Enumerable.SequenceEqual',
        'OperadorIgualdad_FuncionaConNulos': 'null-null and nonnull-null|ValueObject.operator ==|ValueObject.Equals:null guard',
        'OperadorDesigualdad_FuncionaCorrectamente': 'type, component and null comparisons|ValueObject.operator !=|ValueObject.operator ==|ValueObject.Equals|Codigo.GetEqualityComponents:iterator|Enumerable.SequenceEqual',
        'IgualesValoresGeneranMismoHashCode': 'same components same hash|ValueObject.GetHashCode|Codigo.GetEqualityComponents:iterator|Enumerable.Aggregate:HashCode.Combine',
        'ValueObjectFuncionaComoClaveEnDictionary': 'dictionary add, contains and indexer with equivalent keys|Dictionary<Codigo,string>:default comparer callbacks|ValueObject.GetHashCode|Codigo.GetEqualityComponents:iterator|Enumerable.Aggregate:HashCode.Combine|ValueObject.Equals|Enumerable.SequenceEqual',
    },
    'ErroresDeDominioExceptionTests': {
        'ConstructorConError_ExponeUnSoloError': 'single delegates to list constructor, record equality|ErroresDeDominioException.ctor(Error)|Error.Equals',
        'ConstructorConLista_ConservaTodosLosErrores': 'ordered list retained, record equality|ErroresDeDominioException.Errores|Error.Equals',
        'Message_UneLosMensajesDeTodosLosErrores': 'joined message|Exception.Message',
        'ConstructorConListaVacia_Lanza': 'empty list throws after base message construction|Assert.Throws:callback|ArgumentException.ctor',
    },
    'PageRequestTests': {
        'Normalizar_CorrigePaginaMenorQueUno': 'page 0 and -5 clamp to 1|PageRequest.Normalizar',
        'Normalizar_LimitaElTamanoMaximo': '5000 clamps to 200|PageRequest.Normalizar',
        'Normalizar_CorrigeTamanoMenorQueUno': 'zero size defaults to 50|PageRequest.Normalizar',
        'Offset_SeCalculaDesdeLaPaginaNormalizada': 'normalized page 1 and 3 at size 20|PageRequest.Normalizar|PageRequest.Offset:Math.Clamp(Int64)',
        'Offset_PaginaEnorme_SeAcotaAIntMaxValueSinDesbordar': 'wide multiply saturates; exact Int32.MaxValue also returned|PageRequest.Normalizar|PageRequest.Offset:Math.Clamp(Int64)',
        'Offset_SinNormalizar_NuncaEsNegativo': 'zero page or negative size; no normalization|PageRequest.Offset:Math.Clamp(Int64)',
        'TotalPaginas_RedondeaHaciaArriba': '41/20 rounds up to 3|PagedResult<int>.TotalPaginas:Math.Ceiling',
        'TotalPaginas_ConCeroElementos_EsCero': '0/20 rounds to 0|PagedResult<int>.TotalPaginas:Math.Ceiling',
        'Vacio_CreaResultadoVacioConservandoPaginacion': 'empty result with requested 3/25|PagedResult<string>.Vacio:reads page and size, no normalization',
    },
    'ResultTests': {
        'Exito_NoTieneErrores': 'success and empty errors|Result.Exito',
        'Fallo_ConservaLosErrores': 'failure retains error code and field|Result.Fallo(params Error[])|Error.ctor',
        'ResultGenerico_ExitoExponeElValor': 'success returns 42|Result<int>.Exito|Result<int>.Valor:success',
        'ResultGenerico_FalloAlLeerValor_Lanza': 'failed read throws with code|Result<int>.Fallo(params Error[])|Error.ctor|Assert.Throws:callback|Result<int>.Valor:failure|Enumerable.Select:Error.Codigo|string.Join|InvalidOperationException.ctor',
        'ResultGenerico_DistingueExitoConCeroDeFallo': 'true with zero vs false with default|Result<int>.Exito|Result<int>.Fallo(params Error[])|Error.ctor|Result<int>.TryObtenerValor',
        'ResultGenerico_PropagaErroresDeOtroResultado': 'propagates original error list|Result.Fallo(params Error[])|Error.ctor|Result<decimal>.Fallo(Result)|ArgumentNullException.ThrowIfNull',
        'ResultGenerico_PropagarDesdeExito_Lanza': 'rejects successful origin|Assert.Throws:callback|Result.Exito|Result<int>.Fallo(Result)|ArgumentNullException.ThrowIfNull|ArgumentException.ctor',
        'Fallo_SinErrores_Lanza': 'empty params rejected|Assert.Throws:callback|Result.Fallo(params Error[])|ArgumentException.ctor',
        'ResultGenerico_FalloSinErrores_Lanza': 'empty generic params rejected|Assert.Throws:callback|Result<int>.Fallo(params Error[])|ArgumentException.ctor',
    },
    'DireccionFiscalTests': {
        'Constructor_ConLinea1Valida_NormalizaLineas': 'trim two nonblank lines|DireccionFiscal.ctor|DireccionFiscal.Linea1/Linea2|string.Trim',
        'Constructor_ConLinea1Vacia_LanzaErroresDeDominioConCampoLinea1': 'blank line1; default linea1 field',
        'Constructor_ConNombreCampoExplicito_UsaEseNombreEnLugarDelParametro': 'blank line1; explicit DireccionLinea1 field',
    },
    'PaisTests': {
        'Of_ConCodigoValido_DevuelvePaisNormalizado': 'trim/invariant uppercase; DO hit|string.Trim|string.ToUpperInvariant|Dictionary.TryGetValue|Pais.ctor|Pais.Codigo/Nombre',
        'Of_ConCodigoVacio_LanzaErroresDeDominioConCampoCodigo': 'blank; default codigo field (no lookup)',
        'Of_ConCodigoNoReconocido_LanzaErroresDeDominioConCampoCodigo': 'XX miss; default codigo field|string.Trim|string.ToUpperInvariant|Dictionary.TryGetValue',
        'Of_ConNombreCampoExplicito_UsaEseNombreEnLugarDelParametro': 'empty; explicit PaisCodigo field (no lookup)',
        'Of_ConCodigoInvalidoYNombreCampoExplicito_UsaEseNombreEnLugarDelParametro': 'XX miss; explicit PaisCodigo field|string.Trim|string.ToUpperInvariant|Dictionary.TryGetValue',
    },
    'SectorTests': {
        'Constructor_ConNombreValido_NormalizaNombre': 'trim Zona Norte|string.Trim|Sector.ctor|Sector.Nombre',
        'Constructor_ConNombreVacio_LanzaErroresDeDominioConCampoNombre': 'blank; default nombre field',
        'Constructor_ConNombreCampoExplicito_UsaEseNombreEnLugarDelParametro': 'blank; explicit Sector field',
    },
    'UsuarioValidationTests': {
        'Constructor_ConUserNameVacio_LanzaErroresDeDominioConCampoUserName': 'blank userName, first guard; default userName',
        'Constructor_ConEmailVacio_LanzaErroresDeDominioConCampoEmail': 'valid userName, blank email; default email',
        'Constructor_ConFullNameVacio_LanzaErroresDeDominioConCampoFullName': 'valid userName/email, blank fullName; default fullName',
        'Constructor_ConNombresDeCampoExplicitos_UsanEsosNombresEnLugarDeLosParametros': 'three callbacks hit first, second, third guard separately; explicit UserName, Email, FullName (never normalize)',
    },
    'CalculoNumeroSerieTests': {
        'EsTextoAviso_ReconoceElAvisoGenerado_YRechazaTextoLibre': 'notice-shape: generated digits and prefixed; null/empty/free text/invalid code or notice/extra suffix|notice-match',
        'EsTextoAviso_CasosLimite': 'notice-shape: dotted code/prefix accepted; reject spaces, parentheses, controls, trailing LF, non-ASCII letters and Arabic-Indic digits|notice-match|string.Replace(Ordinal)',
        'SoloDigitos_ComportamientoIdenticoAlAnterior': 'zero seed, increment padded, increment legacy width|emit',
        'ConPrefijo_IncrementaLaParteNumericaYConservaPrefijoYAncho': 'prefixed padded increment|emit',
        'LineaNoUsada_EmpiezaEnElNumeroInicial_AunqueElIncrementoSeaMayorQueUno': 'empty starts at initial; used adds five|emit',
        'Agotada_CuandoElSiguienteSuperaElFinal': 'single-value range exhausted|exhausted',
        'NumeroDeAviso_AvisaAlAlcanzarlo_YNoAntes': 'before threshold and exact threshold with nine remaining|notice',
        'SiguienteIgualAlFinal_SeEmite': 'inclusive end|emit',
        'FinalDeOchoNueves_SeAgota_SinEmitirUnNumeroMasAncho': 'exhausted before formatting ninth digit|exhausted',
        'IncrementoMayorQueUnoQueSaltaElFinal_SeAgota': 'increment jumps past end|exhausted',
        'RangoInvertido_LineaInvalida': 'inverted range before last-used parse|invalid',
        'UltimoUsadoHeredadoSinRelleno_MismoPrefijoYAnchoMenor_SeAcepta': 'legacy narrower increment then pad|emit',
        'Nombres_CubrenLosOchoTipos': 'eight named enum values; reject zero|TipoDocumentoSerieNombres.Todos:Enum.GetValues|Assert.All:callback|Enum.ToString|TipoDocumentoSerieNombres.Nombre|TipoDocumentoSerieNombres.EsValido:Enum.IsDefined',
    },
    'FormatoNumeroSerieTests': {
        'Formatear_RellenaConCerosHastaElAncho': 'zero-pad with and without prefix|format',
        'MismoFormato_ExigeMismoPrefijoYMismoAncho': 'equal format, width mismatch, ordinal case mismatch|parse|NumeroSerie.MismoFormato',
    },
}

PARSE = ['FormatoNumeroSerie.TryParse', 'string.Trim/Ordinal', 'char.IsAsciiDigit',
         'FormatoNumeroSerie.PrefijoValido:char.IsControl/U+2028/U+2029', 'Int64.Parse(InvariantCulture)', 'NumeroSerie.ctor']
FORMAT_EDGES = ['FormatoNumeroSerie.Formatear', 'Int64.ToString(InvariantCulture)', 'string.PadLeft']
DOMAIN_EDGES = ['Error.ctor', 'ErroresDeDominioException.ctor(IReadOnlyList<Error>)',
                'Enumerable.Select:Error.Mensaje', 'string.Join', 'Exception.ctor']

SHARED_GAPS = {
    'CORE_VSTEST_TESTHOST_ADAPTER_BINDING': 'Effective launcher/host/adapter file identity, copy/load selection and case-dispatch configuration (including Theory binding).',
    'CORE_XUNIT_ASSERT_EXECUTION_BINDING': 'Selected xunit.assert, xunit.core/execution and abstractions copies for assertions, callbacks and discovery/execution.',
    'CORE_CLR_FRAMEWORK_BINDING': 'Resolved hostfxr, CoreCLR and Microsoft.NETCore.App/System.Private.CoreLib/System.Linq assets and behavior-relevant runtime switches (including globalization where reached).',
    'CORE_MANAGED_COPY_LINEAGE': 'C2-selected OpenSource1.Core.dll copy/load lineage in the Smoke host, not the same-named DLL in another project.',
}


NOTICE_CASES = {
    'EsTextoAviso_ReconoceElAvisoGenerado_YRechazaTextoLibre': ('ceab56bd-657d-23aa-7c94-97d77e4dfcb2', False),
    'EsTextoAviso_CasosLimite': ('ddcf3594-7b84-9475-7274-a510b93547df', False),
    'NumeroDeAviso_AvisaAlAlcanzarlo_YNoAntes': ('3a6543d9-8ff5-8595-9cb0-0c7cec0769a0', True),
}
NOTICE_INPUTS = {
    TEST+'Common/CalculoNumeroSerieTests.cs': '3d2b66e684875a0f7933af495cf718fc41fc76c18d69fe1fd06be84f55a10f19',
    CORE+CALC: '4bc6918ce168cd6ffb49a0438a5a09087f8cc9428d24cd0af2f0a17a7d8c49d1',
    CORE+FORMAT: '9d3844262bcc0a062a6c71750d160da1cfacf6a148c5cd4c756c85fbb4c70af6',
}
NOTICE_FORMAT_AUTHORITY = {
    'tag': 'dotnet/runtime v10.0.0',
    'DefaultInterpolatedStringHandler.cs': '83cbc9668340cfcab9d17225ada38fa3579cd4fa511a48dac6f047dc9b72eedd',
    'Int64.cs': 'b9ad0967b527a6deee20b35429cf8fc2df1f5c134f0122d3f63aeb870e650586',
    'Number.Formatting.cs': '9abe57939b6f91ea75bc56c40a40e2319600b2fae51a454dc86e9029117f7f89',
}


def notice_culture(row, member, inputs):
    case, linguistic = NOTICE_CASES[member]
    expected = 'OpenSource1.SmokeTests.Core.Common.CalculoNumeroSerieTests.'+member
    require((row['id'], row['name']) == (case, expected), 'Wrong Core notice native pair')
    # These bytes fix all literal calls, interpolation and parsing. 89+1
    # is below the threshold; producing calls use (100-91)/1 as Int64.
    if not all(inputs.get(path) == pin for path,pin in NOTICE_INPUTS.items()):
        return {'disposition':'UNBOUND_NOTICE_SOURCE'}, True
    proof = {'formatAuthority': NOTICE_FORMAT_AUTHORITY, 'remainingInt64':[9],
             'numeric':'default positive Int64 decimal: ASCII, no culture-dependent sign/provider lookup',
             'disposition':'COMPARISON_PREMISE_RETAINED' if linguistic else 'NO_SEPARATE_CURRENT_CULTURE_PREMISE',
             'comparison':'Assert.Contains:CurrentCulture' if linguistic else 'CultureInvariant regex; ordinal/invariant parsing and substitutions'}
    if linguistic:
        proof['comparisonAuthority'] = {'tag':'xunit/assert.xunit v2-2.9.3',
            'StringAsserts.cs':'74a328368fe41d2091c5466d997e8a9748b142c81d46acca85d62465cdb0c145'}
    return proof, linguistic


def validate_core_pairs(rows):
    pairs = sorted((r['id'], r['name']) for r in rows)
    require(len(pairs) == len(set(pairs)) == 107 and
            sha256(json.dumps(pairs, separators=(',', ':')).encode()).hexdigest() == PAIR_PIN,
            'Wrong Core exact native ID/name selection')


def shared_prerequisites(rows, groups):
    # compose has already reconciled each C2 group with the authenticated TRX.
    pairs = {(r['id'], r['name']) for r in rows}
    refs = []
    for group in groups:
        hits = sorted(pairs & {(r['id'], r['name']) for r in group['cases']})
        if hits:
            refs.append({'trx': group['trx'], 'mainAssembly': group['dll'], 'pairs': hits})
    require(len(refs)==10 and sum(len(r['pairs']) for r in refs)==len(pairs),
            'Wrong Core authenticated partition coverage')
    return {'basis':'C2_NATIVE_PARTITIONS_NOT_MODULE_LOAD_OBSERVATION',
            'scope':'the exact Core pairs in the ten C2 partitions below', 'partitions':refs,
            'pendingAttributes':dict(SHARED_GAPS)}


def inline_arguments(text, method, display, line):
    """Match the native display to the actual InlineData, including xUnit's NUL display."""
    lines = text.split('\n')
    decl = re.fullmatch(r'\s*public void '+re.escape(method)+r'\(([^)]*)\)\s*', lines[line-1])
    require(decl is not None, 'Wrong Core Theory declaration')
    names = [p.split()[-1] for p in decl[1].split(',') if p.strip()]
    if not names:
        require(not display and lines[line-2].strip() == '[Fact]', 'Wrong Core Theory/Fact dispatch')
        return None
    for attr in reversed(lines[:line-1]):
        pattern = re.fullmatch(r'\s*\[InlineData\((.*)\)\]\s*', attr)
        if pattern is None:
            break
        args = json.loads('['+re.sub(r'(?<=\d)L(?=,|$)', '', pattern[1])+']')
        values = [json.dumps(v, ensure_ascii=False).replace(r'\u0000', r'\0') if isinstance(v, str)
                  else str(v) if v is not None else 'null' for v in args]
        if display == ', '.join(f'{k}: {v}' for k, v in zip(names, values))+')' and len(args) == len(names):
            return dict(zip(names, args))
    require(False, 'Wrong Core Theory native argument display')


def parse_branch(text):
    if text is None:
        return 'null', PARSE[:1]
    if not text:
        return 'empty', PARSE[:1]
    if len(text) > 20:
        return 'over-20-characters', PARSE[:1]
    if text.strip() != text:
        return ('leading' if text.lstrip() != text else 'trailing')+'-whitespace', PARSE[:2]
    suffix = re.search(r'[0-9]*$', text)[0]
    if not suffix:
        return 'no-trailing-ASCII-digits', PARSE[:3]
    if len(suffix) > 18:
        return 'over-18-digits', PARSE[:3]
    for char in text[:-len(suffix)]:
        if ord(char) < 32 or 127 <= ord(char) <= 159 or char in '\u2028\u2029':
            return f'prefix-rejected-U+{ord(char):04X}', PARSE[:4]
    return 'parsed', PARSE


def series_theory(method, a):
    if method.startswith('EstaUsada_'):
        v = a['ultimo']
        if v is None or v == '':
            return ('null' if v is None else 'empty')+'-unused', ['CalculoNumeroSerie.EstaUsada:string.IsNullOrEmpty']
        branch, edges = parse_branch(v)
        if branch != 'parsed':
            branch += '-fail-closed-used'
        else:
            prefix, digits = re.fullmatch(r'(.*?)([0-9]+)', v).groups()
            pre, ini = re.fullmatch(r'(.*?)([0-9]+)', a['inicial']).groups()
            branch = ('prefix-mismatch-used' if prefix != pre else 'width-too-large-used' if len(digits)>len(ini)
                      else ('narrower-' if len(digits)<len(ini) else 'same-width-') +
                      ('below-unused' if int(digits)<int(ini) else 'equal-used' if int(digits)==int(ini) else 'above-used'))
        return branch, ['CalculoNumeroSerie.EstaUsada']+PARSE+(['string.Equals(Ordinal)'] if edges == PARSE else [])
    if method.startswith('LineaConFormato'):
        first, edges = parse_branch(a['inicial'])
        if first != 'parsed':
            return 'invalid-initial:'+first, ['invalid', *edges, 'final-parse-short-circuited']
        diff = 'prefix-mismatch' if a['final'][:3] != a['inicial'][:3] else 'width-mismatch'
        return 'invalid-final:'+diff, ['invalid', *PARSE, 'NumeroSerie.MismoFormato']
    if method.startswith('IncrementoCero'):
        return ('zero' if a['incremento']==0 else 'negative')+'-increment', ['invalid', *PARSE, 'NumeroSerie.MismoFormato']
    if method.startswith('UltimoUsadoNoInterpretable'):
        branch, _ = parse_branch(a['ultimo'])
        edges = ['invalid', *PARSE, 'NumeroSerie.MismoFormato', 'test:string.StartsWith(Ordinal)']
        if branch == 'parsed':
            start, last = (re.fullmatch(r'(.*?)([0-9]+)', a[k]).groups() for k in ('inicial','ultimo'))
            branch = 'ordinal-prefix-mismatch' if start[0]!=last[0] else 'last-width-too-large'
            edges += ['string.Equals(Ordinal)']
        return 'invalid-last:'+branch, edges
    require(method.startswith('NumeroDeAvisoVacio'), 'Missing Core series dispatch')
    return 'notice-ignored:'+parse_branch(a['aviso'])[0], ['emit']


def contract(root, row, binding, observed):
    from .cliente_regression_applicability import safe_digest, safe_file

    source = binding['source']
    full, sep, display = row['name'].partition('(')
    cls, method = full.rsplit('.', 2)[-2:]
    require(full.rsplit('.', 1)[0] == binding['class'], 'Wrong Core class binding')
    text = safe_file(root, source).read_text(encoding='utf-8-sig')
    arguments = inline_arguments(text, method, display, binding['methodLine'])
    fact = FACTS[cls].get(method)
    require((arguments is None) == (fact is not None), 'Missing Core method dispatch: '+method)
    if fact:
        branch, *edges = fact.split('|')
    elif cls == 'FormatoNumeroSerieTests':
        branch, edges = parse_branch(arguments['texto'])
        if branch == 'parsed':
            require(method.startswith('TryParse_Separa'), 'Wrong Core Theory parse branch')
            edges = [*edges, 'NumeroSerie.Equals', 'NumeroSerie.Texto', *FORMAT_EDGES]
            branch = 'round-trip'
    else:
        require(cls == 'CalculoNumeroSerieTests', 'Missing Core Theory dispatch')
        branch, edges = series_theory(method, arguments)
    inputs = {source}
    if cls == 'ValueObjectTests':
        inputs.add(CORE+VALUE)
        edges = ['new nested Codigo and/or Nombre:ValueObject.ctor' if 'null-null' not in branch else 'new nested Codigo:ValueObject.ctor',*edges]
    elif cls == 'ErroresDeDominioExceptionTests':
        inputs.update(CORE+p for p in (DOMAIN,ERROR))
        edges += DOMAIN_EDGES[0 if not branch.startswith('empty') else 1:]
    elif cls == 'PageRequestTests':
        if not method.startswith('TotalPaginas'):
            inputs.add(CORE+'Common/PageRequest.cs')
            edges = ['PageRequest.ctor', *edges]
        if method.startswith(('TotalPaginas','Vacio')):
            inputs.add(CORE+'Common/PagedResult.cs')
            edges += ['PagedResult<T>.ctor']
    elif cls == 'ResultTests':
        inputs.update(CORE+p for p in (RESULT,ERROR))
        if not method.endswith(('SinErrores_Lanza','PropagarDesdeExito_Lanza')) or method.startswith('ResultGenerico_Propagar'):
            edges += ['Result.ctor']
    elif cls in ('DireccionFiscalTests','PaisTests','SectorTests','UsuarioValidationTests'):
        obj = cls.removesuffix('Tests').removesuffix('Validation')
        inputs.update(CORE+p for p in ('ValueObjects/'+obj+'.cs',VALUE))
        edges = [obj+'.Of','string.IsNullOrWhiteSpace',*edges]
        if obj == 'Pais':
            edges += ['Pais static initialization:dictionary and LINQ Catalogo (beforefieldinit timing not observed)']
        if not any(x == obj+'.ctor' for x in edges):
            inputs.update(CORE+p for p in (DOMAIN,ERROR))
            edges += ['Assert.Throws:callback','ErroresDeDominioException.ctor(Error)',*DOMAIN_EDGES]
        else:
            edges += ['ValueObject.ctor (no equality dispatch)']
    elif cls == 'FormatoNumeroSerieTests':
        inputs.add(CORE+FORMAT)
        edges = [x for edge in edges for x in (FORMAT_EDGES if edge == 'format' else PARSE if edge == 'parse' else [edge])]
    elif method == 'Nombres_CubrenLosOchoTipos':
        inputs.add(CORE+'Enums/TipoDocumentoSerie.cs')
    else:
        inputs.add(CORE+CALC)
        if branch not in ('empty-unused','null-unused'):
            inputs.add(CORE+FORMAT)
        modes = {'invalid','exhausted','emit','notice','notice-match'} & set(edges)
        if modes:
            inputs.add(CORE+RESULT)
            edges = ['CalculoNumeroSerie.Siguiente', *[x for x in edges if x not in modes]]
            if not any(x in edges for x in PARSE):
                edges += [*PARSE,'NumeroSerie.MismoFormato']
            if branch == 'invalid-final:width-mismatch':
                edges += ['NumeroSerie.MismoFormato:equal-prefix-unequal-width']
            if (modes & {'exhausted','notice','notice-match'} or branch.startswith(('invalid-last:', 'zero seed', 'prefixed', 'empty starts', 'inclusive', 'legacy', 'notice-ignored:'))):
                edges += ['last-used check:string.Equals(Ordinal)'] if not branch.startswith('invalid-last:') else []
            if modes & {'invalid','exhausted'}:
                inputs.add(CORE+ERROR)
                edges += ['CalculoNumeroSerie.'+('LineaInvalida' if 'invalid' in modes else 'Agotada'),
                          'Error.ctor','Result<NumeroGenerado>.Fallo:Result.ctor','Result.Errores']
            else:
                inputs.add(CORE+'Common/NumeroGenerado.cs')
                edges += ['Ok:Result.EsExito/EsFallo/Valor','NumeroSerie.Texto',*FORMAT_EDGES,
                          'NumeroGenerado.ctor','Result<NumeroGenerado>.Exito:Result.ctor']
            if modes & {'notice','notice-match'}:
                edges += ['CalculoNumeroSerie.TextoAviso:interpolated Int64 (current culture)']
            if 'notice-match' in modes:
                edges += ['CalculoNumeroSerie.EsTextoAviso','GeneratedRegex(CultureInvariant).Match','Regex.Groups[aviso]','FormatoNumeroSerie.TryParse(capture)']
    for path in sorted(inputs):
        require(observed.get(path) and safe_digest(root,path)==observed[path], 'Unbound Core consumed source: '+path)
    gaps = list(SHARED_GAPS)
    audit = None
    if any('current culture' in edge for edge in edges):
        audit, culture_pending = notice_culture(row, method, {p:observed[p] for p in inputs})
        if culture_pending:
            gaps.append('CORE_NOTICE_CURRENT_CULTURE')
    return {'mode':'core-direct','basis':'C2_SOURCE_CONTRACT_NOT_NEW_EXECUTION','branch':branch,
            'arguments':arguments,'nativeArgumentDisplay':('('+display if sep else None),
            'setup':'implicit test ctor; no user fixture/base/collection; Fact or InlineData dispatch',
            'edges':edges,'inputs':{p:observed[p] for p in sorted(inputs)}, 'historicalGaps':gaps,
            **({'cultureAudit':audit} if audit else {})}
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
#
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
