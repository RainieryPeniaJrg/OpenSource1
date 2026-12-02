"""Bounded source contracts, not a general C# call graph or an IL load trace.

Unreviewed methods have no contract. A theory row uses its exact sealed native
pair; only its method lookup strips the display arguments.
"""
from dataclasses import dataclass
from pathlib import Path
from .config import ConfigError

P3='tests/OpenSource1.Parte3Tests/'
SM='tests/OpenSource1.SmokeTests/'
FACTORY=P3+'TestInfrastructure/Parte3ApiFactory.cs'
PG=P3+'TestInfrastructure/Parte3Fixture.cs'
DB=P3+'TestInfrastructure/Parte3Database.cs'
API='src/OpenSource1.Api/Program.cs'

@dataclass(frozen=True)
class Caller:
    mode: str
    sources: frozenset
    edges: frozenset

    def verify(self,root,observed):
        from .cliente_regression_applicability import safe_digest
        for path in sorted(self.sources):
            if observed.get(path)!=safe_digest(root,path):
                raise ConfigError('Unbound caller source: '+path)

CONTRACTS={}

def register(prefix,path,methods,mode,edges=(),extra=()):
    for method in methods.split():
        name='OpenSource1.'+prefix+'.'+Path(path).stem+'.'+method
        if name in CONTRACTS:
            raise ValueError('duplicate caller contract')
        CONTRACTS[name]=Caller(mode,frozenset((path,*extra)),frozenset(edges))


def host(ns,file,methods,mode='api-docs-off',rabbit=False):
    register('Parte3Tests.'+ns,P3+file,methods,mode,('mvc','pg',*(['rabbit'] if rabbit else [])),
             (FACTORY,PG,DB,API,*([P3+'TestInfrastructure/RabbitLab.cs'] if rabbit else [])))

host('Api','Api/Parte3OpenApiTests.cs','OpenApi_PublicaCincoRutasConBearerSchemaRequestResponseYEstados_EnProduccionPrivada','api-docs-on')
host('Api','Api/Parte3OpenApiTests.cs','ProduccionGenerica_NoPublicaDocsSinOptInExplicito')
host('Api','Api/Parte3RoutesTests.cs','CincoRutasLiterales_ConservanCatalogoYMaestro_ExigenJwt Venta_RespetaMatrizDeRoles_SinConcederCanModifyGlobal')
host('Api','Api/VentaApiTests.cs','CantidadInvalidaOStockInsuficiente_400SinLibrosNiNumeroConsumido ClaveAusenteOInvalida_400SinBorradorParcial RespuestaPerdidaTrasCommit_ReintentaMismoStatusCuerpoYLocationSinOtraVenta VentaCompleta_201LocationPrecioServidor_YReplayExacto')
host('Api','Api/VentaConcurrencyTests.cs','MismaClaveConcurrente_UnaVentaYUnEvento_YActorDistintoNoRecibeReplayAjeno UltimoStockDosClavesConcurrentes_SoloUnaVenta_YRollbackDelSegundoBorrador')
host('Operations','Api/IntegracionAuthorizationTests.cs','Consulta_FiltrosPaginacionYEstadoReal_NoExponePayloadNiErrorCrudo Consulta_RespetaRoles_SinAmpliarPermisosGlobales Replay_SoloAdminConfirmado_MismoEventId_AuditoriaYLibrosInmutables')
host('Operations','Api/IntegrationConsumerStateTests.cs','ErrorRealDelConsumidor_EstadoRetryVisible_SinRepetirVenta',rabbit=True)
host('Messaging','Messaging/OutboxRelayTests.cs','ConfirmSinMarcarPublicado_LeaseExpiraYRepublicaMismoEventoSinOtraVenta VentaConBrokerCaido_PermaneceConfirmada_YOutboxSeEntregaAlRecuperar',rabbit=True)
register('Parte3Tests.Integral',P3+'Integral/ApiErrorBoundaryTests.cs','HttpRequestRejected_PreservesClientStatusWithoutRawDetail NewFinancialOperations_NeverExposeExceptionDetail_EvenLocalDevelopment','direct-handler')
register('Parte3Tests.Frontend',P3+'Blazor/BusinessViewsTests.cs','Cabecera_PreservaVenderAFacturarADistintosYEscapaTexto Error_OfreceRecuperacionEnEspanolSinConsejosDeModoDevelopment Totales_CeroEsImporteRealNoEstadoVacio','html-renderer')
register('Parte3Tests.Frontend',P3+'Blazor/SkipLinkCompatibilityTests.cs','DocumentoActual_IgnoraSeleccionIlegible_ConservaFiltrosSeleccionValidaYRetornoSeguro','html-renderer')
register('Parte3Tests.Frontend',P3+'Blazor/UiContractsTests.cs','CabecerasDeTabla_DeclaranScopeColEnTodasLasFamilias Paginas_ConservanStaticSsrSinDirectivasInteractivas','source-razor',('razor',))
register('Parte3Tests.Frontend',P3+'Blazor/UiContractsTests.cs','Matriz_ContieneCadaRutaOriginalYNuevaSinDuplicadosNiFamiliasVacias Matriz_NoOmiteRutasConBomUtf8EnPaginasAuxiliares','source-matrix',('ui-reads',))
register('Parte3Tests.Frontend',P3+'Blazor/LocalAssetsTests.cs','DependenciasExactas_YDockerReconstruyeSinNodeModulesDelHost EstilosYFuentes_ConservanInterAzulYEstadosOscuros Html_SinCdnNiFuentesExternas_AssetsLocalesConFingerprint','source-assets',('ui-reads',))
register('Parte3Tests.Bootstrap',P3+'Bootstrap/BootstrapInitTests.cs','InitPostgres_Repetido_ConservaAmbasBasesYDatos','script-pg',('pg','init'),(PG,))
register('Parte3Tests.Consumption',P3+'Messaging/ConsumerTransportTests.cs','BrokerReal_DuplicadosYReinicio_ConfirmaInboxYEfectoAntesDeAck DlqSinDestino_NoAckOriginal_YRecuperacionNoPierdeMensaje ErrorTransitorio_TresRetryDiferidosRealesYLuegoDlq_SinBucleInmediato MalformedYVersionDesconocida_DlqReal_SinInboxNiEfecto','direct-consumer',('pg','rabbit'),(PG,DB,P3+'TestInfrastructure/RabbitLab.cs'))
register('SmokeTests.Blazor',SM+'Blazor/ComponentesPaginaTests.cs','AppCss_ContieneLaReglaDeFilaSeleccionable','source-css',('css',),(SM+'TestInfrastructure/BlazorSsrFactory.cs',))
register('SmokeTests.Blazor',SM+'Blazor/InicioYGruposTests.cs','HomeRazor_SinHeroNiClasesDeAnimacion','source-home',('home',),(SM+'TestInfrastructure/BlazorSsrFactory.cs',))
register('SmokeTests.Blazor',SM+'Blazor/InicioYGruposTests.cs','Inicio_SinHeroNiAnimaciones_ConKpisYTarjetasDeGrupo','blazor-testserver',('blazor',),(SM+'TestInfrastructure/BlazorSsrFactory.cs',))
register('SmokeTests.Blazor',SM+'Blazor/ReportesEmpresarialesExportTests.cs','Pdf_Vacio_EsDocumentoValido','direct-pdf',('pdf',))
register('SmokeTests.Core.Abstractions',SM+'Core/Abstractions/ValueObjectTests.cs','OperadorDesigualdad_FuncionaCorrectamente','core-operator',('core',))
register('SmokeTests.Api',SM+'Api/AlmacenesApiTests.cs','Create_NormalizaElCodigoAMayusculas','api-fixed-pg',('mvc','pg'))


# Explicit method contracts; class fixture initialization applies even to
# invalid-input and no-connection branches.
def direct(ns,path,methods,mode,*edges):
    extra = ((PG,) if 'pg' in edges else ()) + ((DB,) if 'database' in edges else ())
    if 'rabbit' in edges: extra += (P3+'TestInfrastructure/RabbitLab.cs',)
    register('Parte3Tests.'+ns,P3+path,methods,mode,edges,extra)

direct('Bootstrap','Bootstrap/BootstrapReadinessTests.cs','Readiness_ExigeSeedVerificado_YLaConsultaNoModificaElJournal','bootstrap-readiness','pg','bootstrap','ef','identity')
direct('Bootstrap','Bootstrap/BootstrapRunnerTests.cs','MigrarDosVeces_AplicaHistorialYJournalSinBorrarDatos SegundaBaseFalla_InformeParcialReanudable Verificar_NoCreaBasesNiAnunciaListoSinSeed','bootstrap-runner','pg','bootstrap','ef')
direct('Bootstrap','Bootstrap/BootstrapTests.cs','ModeloPendiente_NuncaBorraBaseAunqueLaOpcionHeredadaSeaTrue ModeloPendiente_NuncaBorraBasePorDefecto PasswordIncorrecta_ConservaDatosYNoSugiereBorradoPorDefecto','migration-direct','pg','ef')
direct('Bootstrap','Bootstrap/DatabaseProvisionerTests.cs','BootstrapConcurrente_SerializaMigraciones Bootstrap_NoAceptaServidorTemporalNiBaseFaltante Cancelacion_NoSeConvierteEnReadinessExitosa ColdStart_CreaAmbasBasesYRepeticionConservaCentinela ServidorTcpTardio_NoAnunciaReadinessAntesDeAutenticar_YSeRecupera SocketEnListaDeHosts_NoSeAceptaAunquePrimerHostSeaTcpValido SocketUnix_NoSeAceptaComoServidorTcpDefinitivo','database-provisioner','pg')
direct('Seeding','Bootstrap/SeedFailureTests.cs','FalloAsignarRol_NoAnunciaListo_NiConfirmaCambiosPendientesAlCrearOtroUsuario FalloCrearRol_NoCreaUsuarios_NiOcultaLaCausaDeIdentity','seed-failure','pg','bootstrap','ef','identity')
direct('Seeding','Bootstrap/SeedTests.cs','ConfiguracionPrivadaInvalida_NoModificaCatalogoNiUsuarios FalloTrasCommitDeDiario_ReconciliaSinNuevaEntrada FechaCambioDeMes_AseguraSerieDemoVigenteSinReescribirDocumento SeedBase_RolesYAdministrador_SinCrearDemo_YReparaCatalogoAusente SeedConcurrente_ReconciliaSinNuevaEntrada SeedDosVeces_NoDuplicaStockSeriesNiUsuarios_YConservaEdicionesYPasswordExistente VerificarDemo_SinDemoFallaYSinMutar','seed-direct','pg','bootstrap','ef','identity')
direct('Consumption','Messaging/LabRetentionTests.cs','DisposeLab_EliminaSoloSusDosBases_ConservaOtroLab','database-lifetime','pg','database','ef','dapper')
direct('Consumption','Messaging/RetryPolicyTests.cs','ColaNoCorrespondeAlIntento_Rechazado ContadorFueraDeRango_Rechazado HistoriaSinExpiracion_Rechazada PrimeraEntregaSinCabeceras_EsIntentoCero Rabbit4_HistoriaDelUltimoSalto_NoRequiereMuertesDePublicacionesAnteriores','retry-in-memory','amqp-client','infra')
direct('Consumption','Messaging/VentaConsumerTests.cs','DuplicadoConcurrente_UnaInboxUnaNotificacion_ConDatosCongelados FalloAntesCommit_RollbackInboxYEfecto_YRedeliveryCompleta VersionNoSoportada_NoEscribeInboxNiNotificacion','processor-direct','pg','database','ef','dapper')
direct('Integration','Integration/IntegrationSchemaTests.cs','MigracionAditiva_CreaTablasSinFkALibros_YRepetirConservaDatos','schema-direct','pg','database','ef','dapper')
direct('Integration','Integration/OutboxStoreTests.cs','ClaimsConcurrentes_LeaseExpiradoRecuperaMismoEventId_YDueñoAnteriorNoPuedeConfirmar Reprogramar_RespetaFechaYErrorClasificado_SinPerderPayloadNiAceptarDueñoAjeno UnicidadVentaTipoVersion_RechazaOtroEventIdSinDuplicarVenta VentaOutbox_ExigeTransaccion_YRollbackNoDejaEvento','outbox-store','pg','database','ef','dapper')
direct('Integration','Integration/VentaIdempotencyStoreTests.cs','DosReservasConcurrentes_SegundaLeeRespuestaConfirmada_SinDuplicarFila MismaClave_ReplayExacto_OtroHashConflicto_OtroActorAislado Reserva_ExigeTransaccion_YRollbackLiberaClave','idempotency-store','pg','database','ef','dapper')
direct('Integration','Integration/VentaIdempotencyStoreTests.cs','HashNormalizado_IgnoraOrdenDePropiedadesYEscalaDecimal_PeroConservaOrdenDeLineas','idempotency-hash','pg','infra')
direct('Messaging','Messaging/RabbitMqPublisherTests.cs','BrokerPausado_TimeoutAcotadoYCancelacionDelCaller_NoConfirman BrokerReal_MensajePersistenteConEventId_SobreviveReinicioYPrimeraConexionFallida MandatorySinBinding_YNackPorColaLlena_NuncaConfirman','publisher-transport','pg','rabbit','database','ef','dapper','amqp-client')
direct('Messaging','Messaging/RabbitMqPublisherTests.cs','PublisherRegistrado_SinConfiguracionNoConectaNiConfirma','publisher-disabled','pg','amqp-client','infra')
direct('Messaging','Messaging/TopologyTests.cs','TopologiaReal_ColasQuorumDurablesYRetryAtLeastOnce_DeclaracionRepetidaSegura','topology-transport','pg','rabbit','amqp-client')
direct('Operations','Api/IntegrationQueryTests.cs','ConsultaBaseVacia_DevuelvePaginaVacia_SinEscribir','query-direct','pg','database','ef','dapper')
direct('Security','Security/RuntimeIngressTests.cs','ExactHostOriginPeer_AcceptsOnlyContract ExactHostOriginPeer_RejectsForeign','ingress-middleware','application')
direct('Security','Security/TailnetProxyTests.cs','ExplicitProxyRestoresOnlyOneHop NoConfiguredProxy_DisablesForwardingRatherThanTrustEveryone NonProxyCannotSpoofHttps StrictKnownProxySet_OnlyExplicitPeer','proxy-middleware','application')
direct('Ventas','Ventas/PosteoOutboxTests.cs','FacturarADistinto_EventoDistingueClientes_YCxCPerteneceAlDestinatario FalloAlInsertarOutbox_DeshaceFacturaStockCxCAsientoYNumero Nucleo_ExigeTransaccion_YNoConfirmaLaTransaccionDelLlamador PosteoUi_ConfirmaFacturaYUnOutboxEnMismoCommit RollbackVenta_NoPublicaEvento TotalCero_ConservaReglaAnteriorYEmiteVentaCompleta','posting-direct','pg','database','ef','dapper','application','mediator')


def caller_contract(name):
    return CONTRACTS.get(name.partition('(')[0])


def smoke_source_bindings(root, cases, paths, observed, exclusions):
    """Bind exact roster rows to declarations, without inferring non-use from silence."""
    import re
    from collections import defaultdict
    from .cliente_regression_applicability import safe_digest, safe_file
    from .cliente_regression_evidence import require

    prefix='tests/OpenSource1.SmokeTests/'
    selected=defaultdict(list)
    texts={}
    for n in sorted(set(paths)|set(exclusions)):
        if n.startswith(prefix) and n.endswith('.cs'):
            if n in exclusions:
                selected[Path(n).stem].append(n)
                continue
            require(observed.get(n)==safe_digest(root,n),'Unbound Smoke declaration source: '+n)
            text=texts[n]=safe_file(root,n).read_text(encoding='utf-8-sig')
            for cls in set(re.findall(r'\bclass\s+(\w+)',text)):
                selected[cls].append(n)
    roster=defaultdict(list)
    for row in cases:
        method=row['name'].partition('(')[0]
        cls, member=method.rsplit('.',1)
        roster[cls].append((row,member))
    bindings={}
    # Positive references only: even a real reference may be conditional.
    edges={
        'api-host':r'\bWebApplicationFactory\s*<',
        'blazor-host':r'\bBlazorSsrFactory\b',
        'html-renderer':r'\b(?:HtmlRenderer|HtmlSsr|RenderizadorComponentes)\b',
        'pg-provider':r'\b(?:NpgsqlConnection\s*\(|UseNpgsql\s*\()',
        'disk':r'\b(?:File|Directory)\s*\.\s*(?:Read\w+|Open\w*|Enumerate\w+|GetFiles)\s*\(',
        'pdf':r'(?:\.Pdf\s*\(|\bGeneratePdf\s*\()',
        'spreadsheet':r'(?:\.Excel\s*\(|\bXLWorkbook\b)',
        'collection':r'\[Collection\s*\(',
        'class-fixture':r'\bIClassFixture\s*<',
        'fixed-fixture-reference':r'\bPostgresTestFixture\b',
    }
    member_start=re.compile(r'(?m)^[ \t]*(?:public|internal|private|protected)\s+(?:(?:static|async|sealed|override|virtual|new|readonly)\s+)*(?:[\w<>,.?\[\]]+\s+)?(?P<name>\w+)\s*\(')
    def anchors(text,offset):
        return {k:sorted({offset+text.count('\n',0,m.start()) for m in re.finditer(p,text)}) for k,p in edges.items() if re.search(p,text)}
    for cls,rows in sorted(roster.items()):
        short=cls.rsplit('.',1)[-1]
        names=[n for n in selected[short] if n in exclusions or
               all(re.search(r'\b'+re.escape(member)+r'\s*\(',texts[n]) for _,member in rows)]
        require(len(names)==1,'Ambiguous Smoke declaration file: '+cls)
        name=names[0]
        if name in exclusions:
            data={m:{'class':cls,'source':name,'scope':'NATIVE_METADATA_ONLY','pending':['PRIVATE_CALLER_AND_FIXTURE_LINKAGE']} for _,m in rows}
        else:
            text=texts[name]
            require(re.search(r'\bclass\s+'+re.escape(short)+r'\b',text),'Wrong Smoke declaration class: '+cls)
            methods=list(member_start.finditer(text)); data={}
            setup=anchors(text[:methods[0].start()],1)
            for i, match in enumerate(methods):
                if match['name']==short:
                    end=methods[i+1].start() if i+1<len(methods) else len(text)
                    for k,lines in anchors(text[match.start():end],1+text.count('\n',0,match.start())).items():setup[k]=sorted(set(setup.get(k,[])+lines))
            for _,m in rows:
                if m in data:continue
                indices=[i for i,x in enumerate(methods) if x['name']==m]
                require(len(indices)==1,'Ambiguous Smoke method declaration: '+cls+'.'+m)
                i=indices[0]; a=methods[i].start(); z=methods[i+1].start() if i+1<len(methods) else len(text)
                line=1+text.count('\n',0,a)
                data[m]={'class':cls,'source':name,'sha256':observed[name],'scope':'DECLARATION_AND_POSITIVE_SOURCE_REFERENCES',
                         'methodLine':line,'setupReferences':setup,'methodReferences':anchors(text[a:z],line),
                         'pending':['EFFECTIVE_TRANSITIVE_CLOSURE_NOT_PROVEN']}
        for row,member in rows:
            key=(row['id'],row['name']);require(key not in bindings,'Duplicate Smoke native pair')
            bindings[key]=data[member]
    return bindings
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
