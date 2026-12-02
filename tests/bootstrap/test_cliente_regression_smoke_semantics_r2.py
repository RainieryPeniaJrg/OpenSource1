from pathlib import Path
import unittest

from parte3.cliente_regression_callers import smoke_source_bindings
from parte3.cliente_regression_applicability import EXCLUDED, safe_digest
from parte3.config import ConfigError


class SmokeSemanticTests(unittest.TestCase):
    root = Path(__file__).resolve().parents[2]
    source = 'tests/OpenSource1.SmokeTests/Blazor/LineaDiarioFormularioTests.cs'
    page = 'src/OpenSource1.Blazor/Components/Pages/DiarioInventarioLote.razor'
    decimal = 'src/OpenSource1.Blazor/Components/EntradaDecimal.cs'
    date = 'src/OpenSource1.Blazor/Components/EntradaFecha.cs'
    project = 'tests/OpenSource1.SmokeTests/OpenSource1.SmokeTests.csproj'
    prefix = 'OpenSource1.SmokeTests.Blazor.LineaDiarioFormularioTests.'
    method = 'Formulario_ConCantidadInvalida_SeñalaElCampo'
    ambiguous = {'id':'100603a9-0d4b-e81b-171d-150ccb8d34b6',
                 'name':prefix+method+'(texto: "1,500")'}
    invalid = {'id':'bea98d1b-9dc0-4998-59c1-a497843b0d92',
               'name':prefix+method+'(texto: "abc")'}

    def binding(self, rows, *, remove=None, swap=None):
        paths = {self.source,self.page,self.decimal,self.date,self.project}
        observed = {p:safe_digest(self.root,p) for p in paths}
        if remove is not None:
            observed.pop(remove)
        if swap is not None:
            observed[swap] = observed[self.source]
        return smoke_source_bindings(self.root, rows, paths, observed, EXCLUDED)

    def test_native_theory_rows_take_distinct_decimal_branches(self):
        result = self.binding([self.ambiguous,self.invalid])
        contracts = [result[r['id'],r['name']].get('semanticContract',{}) for r in (self.ambiguous,self.invalid)]
        self.assertEqual([c.get('branch') for c in contracts], ['cantidad-ambigua','cantidad-no-numerica'])
        self.assertTrue(all(c['mode']=='direct-data-annotations' and 'LineaForm.Validate' in c['edges'] for c in contracts))

    def test_argument_or_id_cannot_borrow_contract(self):
        row = dict(self.ambiguous, name=self.invalid['name'])
        with self.assertRaisesRegex(ConfigError, 'exact native pair'):
            self.binding([row])

    def test_omitted_parser_edge_and_wrong_factory_bytes_reject(self):
        for kwargs in ({'remove':self.decimal},{'swap':self.page}):
            with self.subTest(kwargs=kwargs), self.assertRaisesRegex(ConfigError, 'Unbound Smoke semantic input'):
                self.binding([self.ambiguous], **kwargs)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
#
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
