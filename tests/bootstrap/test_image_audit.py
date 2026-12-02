"""Audit input coverage. Synthetic unit values are not integration proof."""
import base64
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import parte3_image_audit as audit


class PrivateAuditInputsTests(unittest.TestCase):
    def test_preserved_identity_probe_password_is_scanned_alongside_component_secrets(self):
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as tmp:
            data = Path(tmp)
            instance = data / 'unit-only'
            instance.mkdir()
            values = ['unit-component-value', 'unit-preserved-probe-value']
            (instance / 'instance.json').write_text(json.dumps({'secrets': {'api': values[0]}, 'verificationCredentials': {'password': values[1]}}))
            actual = audit.private_needles(data, 'unit-canary')
            self.assertIn(b'unit-canary', actual)
            for value in values:
                self.assertIn(value.encode(), actual)
                self.assertIn(base64.b64encode(value.encode()), actual)
            self.assertEqual(len(actual), len(set(actual)))


if __name__ == '__main__':
    unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
