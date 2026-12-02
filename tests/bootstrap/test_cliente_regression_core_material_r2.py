import unittest
from pathlib import Path
from hashlib import sha256

from parte3.cliente_regression_core import contract, CORE, TEST, CALC, FORMAT, RESULT
from parte3.config import ConfigError

ROOT = Path(__file__).resolve().parents[2]
SOURCE = TEST + 'Common/CalculoNumeroSerieTests.cs'
PREFIX = 'OpenSource1.SmokeTests.Core.Common.CalculoNumeroSerieTests'
ROWS = (
    ('ceab56bd-657d-23aa-7c94-97d77e4dfcb2', 'EsTextoAviso_ReconoceElAvisoGenerado_YRechazaTextoLibre', 10),
    ('ddcf3594-7b84-9475-7274-a510b93547df', 'EsTextoAviso_CasosLimite', 33),
    ('3a6543d9-8ff5-8595-9cb0-0c7cec0769a0', 'NumeroDeAviso_AvisaAlAlcanzarlo_YNoAntes', 123),
)


class CoreNoticeMaterialTests(unittest.TestCase):
    def observe(self):
        return {p: sha256((ROOT / p).read_bytes()).hexdigest() for p in
                (SOURCE, *(CORE + p for p in (CALC, FORMAT, RESULT, 'Common/NumeroGenerado.cs')))}

    def resolve(self, index, observed=None, ident=None):
        case, member, line = ROWS[index]
        return contract(ROOT, {'id': ident or case, 'name': PREFIX + '.' + member},
                        {'source': SOURCE, 'class': PREFIX, 'methodLine': line},
                        self.observe() if observed is None else observed)

    def test_only_nonnegative_notice_recognition_drops_culture_premise(self):
        for index in (0, 1):
            result = self.resolve(index)
            self.assertNotIn('CORE_NOTICE_CURRENT_CULTURE', result['historicalGaps'])
            self.assertIn('CORE_CLR_FRAMEWORK_BINDING', result['historicalGaps'])
            self.assertEqual(result['cultureAudit']['remainingInt64'], [9])
        result = self.resolve(2)
        self.assertIn('CORE_NOTICE_CURRENT_CULTURE', result['historicalGaps'])
        self.assertEqual(result['cultureAudit']['comparison'], 'Assert.Contains:CurrentCulture')

    def test_no_culture_resolution_for_a_borrowed_case_or_omitted_formatter(self):
        with self.assertRaisesRegex(ConfigError, 'notice.*pair'):
            self.resolve(0, ident=ROWS[1][0])
        captured = self.observe()
        captured.pop(CORE + FORMAT)
        with self.assertRaisesRegex(ConfigError, 'Unbound Core consumed source'):
            self.resolve(0, captured)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
#
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
