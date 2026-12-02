from pathlib import Path
import unittest
from parte3 import cliente_regression_applicability as app
from parte3.config import ConfigError

ROOT=Path(__file__).resolve().parents[2]

class CallerClosureTests(unittest.TestCase):
    def graph(self, name):
        build=getattr(app,'caller_contract',None)
        self.assertIsNotNone(build,'per-caller contract is not implemented')
        return build(name)

    def test_direct_handler_does_not_use_api_factory(self):
        r=self.graph('OpenSource1.Parte3Tests.Integral.ApiErrorBoundaryTests.NewFinancialOperations_NeverExposeExceptionDetail_EvenLocalDevelopment(path: "/api/ventas")')
        self.assertEqual(r.mode,'direct-handler')
        self.assertNotIn('mvc',r.edges)

    def test_factory_retains_collection_and_docs_mode(self):
        r=self.graph('OpenSource1.Parte3Tests.Api.Parte3OpenApiTests.OpenApi_PublicaCincoRutasConBearerSchemaRequestResponseYEstados_EnProduccionPrivada')
        self.assertEqual(r.mode,'api-docs-on')
        self.assertTrue({'mvc','pg'} <= r.edges)
        self.assertEqual(self.graph('OpenSource1.Parte3Tests.Api.Parte3OpenApiTests.ProduccionGenerica_NoPublicaDocsSinOptInExplicito').mode,'api-docs-off')

    def test_unknown_case_does_not_inherit_mode_by_prefix(self):
        self.assertIsNone(self.graph('OpenSource1.Parte3Tests.Api.Parte3OpenApiTests.Unknown'))

    def test_css_and_pdf_do_not_share_dependencies(self):
        css=self.graph('OpenSource1.SmokeTests.Blazor.ComponentesPaginaTests.AppCss_ContieneLaReglaDeFilaSeleccionable')
        pdf=self.graph('OpenSource1.SmokeTests.Blazor.ReportesEmpresarialesExportTests.Pdf_Vacio_EsDocumentoValido')
        self.assertEqual(css.edges,{'css'})
        self.assertEqual(pdf.edges,{'pdf'})

    def test_direct_store_retains_pg_but_not_mvc(self):
        r=self.graph('OpenSource1.Parte3Tests.Integration.OutboxStoreTests.VentaOutbox_ExigeTransaccion_YRollbackNoDejaEvento')
        self.assertIsNotNone(r)
        self.assertIn('pg',r.edges)
        self.assertNotIn('mvc',r.edges)

    def test_registration_does_not_assert_broker_contact(self):
        r=self.graph('OpenSource1.Parte3Tests.Messaging.RabbitMqPublisherTests.PublisherRegistrado_SinConfiguracionNoConectaNiConfirma')
        self.assertIsNotNone(r)
        self.assertIn('pg',r.edges)
        self.assertNotIn('rabbit',r.edges)
        self.assertIn('amqp-client',r.edges)

    def test_audited_fixture_source_drift_rejects(self):
        r=self.graph('OpenSource1.Parte3Tests.Api.Parte3OpenApiTests.ProduccionGenerica_NoPublicaDocsSinOptInExplicito')
        epoch={p:app.safe_digest(ROOT,p) for p in r.sources}
        r.verify(ROOT,epoch)
        epoch['tests/OpenSource1.Parte3Tests/TestInfrastructure/Parte3Fixture.cs']='0'*64
        with self.assertRaises(ConfigError):r.verify(ROOT,epoch)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
