import unittest
from hashlib import sha256
from pathlib import Path

from parte3.cliente_regression_callers import smoke_source_bindings
from parte3.config import ConfigError

ROOT = Path(__file__).resolve().parents[2]
BASE = 'tests/OpenSource1.SmokeTests/Blazor/'
COMP = 'src/OpenSource1.Blazor/Components/'


def project(cls, member, native_id, display, consumers, mutate=None):
    path = BASE + cls + '.cs'
    hashes = {p: sha256((ROOT / p).read_bytes()).hexdigest() for p in (path, *consumers)}
    if mutate:
        mutate(hashes)
    row = {'id': native_id, 'name': 'OpenSource1.SmokeTests.Blazor.' + cls + '.' + member + display}
    return next(iter(smoke_source_bindings(ROOT, [row], {path}, hashes, set()).values())).get('semanticContract', {})


class BlazorValueContractsTests(unittest.TestCase):
    def test_space_group_decimal_keeps_thin_space_and_invariant_parse(self):
        case = ('EntradaDecimalTests', 'TryParse_AceptaPuntoOComaDecimal', '16b3ec8a-f75d-67e2-bc91-8125df8a7cd8',
                '(entrada: "1\u2009500,5", esperado: "1500.5")', [COMP + 'EntradaDecimal.cs'])
        contract = project(*case)
        self.assertEqual(contract.get('normalizado'), '1500.5')
        self.assertEqual(contract['arguments']['entrada'], '1\u2009500,5')
        self.assertIn('generated-regex', contract['edges'])
        self.assertNotIn('testserver', contract['edges'])
        with self.assertRaises(ConfigError):
            project(*case, mutate=lambda h: h.pop(COMP + 'EntradaDecimal.cs'))
        with self.assertRaises(ConfigError):
            project(*case[:3], case[3].replace('\u2009', ' '), case[4])

    def test_truncated_master_error_binds_full_literal_and_selected_editor(self):
        from parte3.cliente_regression_callers import smoke_source_bindings as bind
        test = BASE + 'ConversionMaestrosTests.cs'
        row = {'id': '990329bd-d2a7-7dbb-68e9-583b182f0bc9', 'name': 'OpenSource1.SmokeTests.Blazor.ConversionMaestrosTests.Editar_CargaFallida_SoloAvisaDelFallo_SinNoEncontrado(ruta: "/unidades-medida/{0}/editar", mensaje: "No fue posible cargar la unidad de medida a modifi"···)'}
        # The input supplies only the test, not the consumed editor or factory.
        with self.assertRaises(ConfigError):
            bind(ROOT, [row], {test}, {test: sha256((ROOT / test).read_bytes()).hexdigest()}, set())
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
#
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
