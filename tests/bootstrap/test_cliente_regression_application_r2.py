import unittest
from hashlib import sha256
from pathlib import Path
from parte3.config import ConfigError
from parte3.cliente_regression_callers import smoke_source_bindings

ROOT = Path(__file__).resolve().parents[2]
SOURCE = 'tests/OpenSource1.SmokeTests/Application/Storage/RutaImagenTests.cs'
PRODUCT = 'src/OpenSource1.Application/Storage/RutaImagen.cs'
ERROR = 'src/OpenSource1.Core/Common/Error.cs'
PREFIX = 'OpenSource1.SmokeTests.Application.Storage.RutaImagenTests.'


class ApplicationCallerTests(unittest.TestCase):
    def ruta(self, display, omit=None):
        observed = {p: sha256((ROOT/p).read_bytes()).hexdigest()
                    for p in (SOURCE, PRODUCT, ERROR) if p != omit}
        row = {'id': '3d56107d-2b24-b9ea-de84-9c12b75e5243', 'name': PREFIX +
               'Validar_RutasLegitimas_SonValidas(' + display + ', carpeta: "clientes")'}
        return smoke_source_bindings(ROOT, [row], {SOURCE}, observed, set())[row['id'], row['name']]

    def test_truncated_display_binds_the_full_inline_literal(self):
        result = self.ruta('ruta: "/uploads/clientes/cliente-0123456789abcdef01234567"···').get('semanticContract', {})
        self.assertEqual(result.get('arguments', {}).get('ruta'),
                         '/uploads/clientes/cliente-0123456789abcdef0123456789abcdef.png')
        self.assertEqual(result['mode'], 'lexical-path')
        self.assertIn(PRODUCT, result['inputs'])

    def test_path_contract_rejects_borrowed_display_and_omitted_consumer(self):
        with self.assertRaisesRegex(ConfigError, 'Application Theory'):
            self.ruta('ruta: "never an InlineData row"')
        with self.assertRaisesRegex(ConfigError, 'Unbound Application consumed source'):
            self.ruta('ruta: "/uploads/clientes/cliente-0123456789abcdef01234567"···', PRODUCT)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
#
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
