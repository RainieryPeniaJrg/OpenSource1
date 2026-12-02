import unittest
from pathlib import Path
from hashlib import sha256

from parte3.cliente_regression_callers import smoke_source_bindings

ROOT = Path(__file__).resolve().parents[2]
SOURCE = 'tests/OpenSource1.SmokeTests/Core/Common/FormatoNumeroSerieTests.cs'
PRODUCT = 'src/OpenSource1.Core/Common/FormatoNumeroSerie.cs'
PREFIX = 'OpenSource1.SmokeTests.Core.Common.FormatoNumeroSerieTests.'
REJECT = 'TryParse_Rechaza_SinDigitosFinales_EspaciosExteriores_MasDe20CaracteresOMasDe18Digitos'


class CoreCallerTests(unittest.TestCase):
    def binding(self, base, display):
        observed = {p: sha256((ROOT / p).read_bytes()).hexdigest() for p in (SOURCE, PRODUCT)}
        row = {'id': 'e46b924d-a97a-46ae-5aea-991f9ab0e262', 'name': PREFIX + REJECT + display}
        return smoke_source_bindings(ROOT, [row], {SOURCE}, observed, set())[row['id'], row['name']]

    def test_empty_format_short_circuits_before_numeric_runtime(self):
        row = self.binding(ROOT, '(texto: "")')
        contract = row.get('semanticContract', {})
        self.assertEqual(contract.get('branch'), 'empty')
        self.assertIn(PRODUCT, contract['inputs'])
        self.assertNotIn('Int64.Parse(InvariantCulture)', contract['edges'])
        self.assertIn('CORE_CLR_FRAMEWORK_BINDING', contract['historicalGaps'])

    def test_format_theory_cannot_borrow_a_non_selected_argument(self):
        from parte3.config import ConfigError
        with self.assertRaisesRegex(ConfigError, 'Core Theory'):
            self.binding(ROOT, '(texto: "999")')
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
#
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
