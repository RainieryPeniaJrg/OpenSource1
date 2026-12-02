"""Real v2 source discovery and hashing; selection metadata in these tests is UNIT-only."""
import json
import os
from pathlib import Path
import tempfile
import unittest

from parte3.config import ConfigError
from parte3.installation_provenance_v2 import capture_binding_v2, input_paths_v2, sha, verify_reuse_v2
from parte3.release_v2 import ROLES

ROOT = Path(__file__).resolve().parents[2]
FOCAL = 'tests/e2e/ampliacion/t6-review-regressions.spec.mjs'
NODE = 'tests/e2e/ampliacion/notificaciones-state-transitions.test.mjs'
SELF = 'tests/bootstrap/test_cliente_binding_membership_r2.py'
LEGACY = {'scripts/parte3/backup_v2.py', 'tests/bootstrap/install/test_cliente_runtime_v2.py',
          'tests/e2e/ampliacion/journey.spec.mjs', 'tests/integral/test_cliente_notificaciones_journey.py',
          'tests/e2e/playwright.ampliacion.config.mjs', 'Dockerfile.cliente'}


class ClienteBindingMembershipR2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.members = input_paths_v2(ROOT)
        cls.selection = {'enabled': True, 'activeRoles': list(ROLES),
                         'imageIds': {k: 'sha256:' + format(i, '064x') for i, k in enumerate(ROLES, 1)},
                         **{k: 'a' * 64 for k in ('lockSha256', 'configSha256', 'activationSha256')}}

    def mirror(self):
        root = Path(tempfile.mkdtemp(prefix='binding-r2-', dir=os.environ.get('AXION_SCRATCH')))
        for name in set(self.members) | {FOCAL, NODE, SELF}:
            p = ROOT / name
            dest = root / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'wb') as stream:
                stream.write(p.read_bytes())
        self.assertEqual(self.members, input_paths_v2(root))
        return root

    def manifest(self, root, *, omit=None):
        path = root / 'source.json'
        records = {name: {'sha256': sha(root / name)} for name in self.members if name != omit}
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as stream:
            json.dump({'files': records}, stream)
        return {'path': str(path), 'sha256': sha(path)}

    def test_focal_and_legacy_members_enter_real_binding(self):
        root = self.mirror()
        binding = capture_binding_v2(self.manifest(root), root, self.selection)
        for name in sorted(LEGACY | {FOCAL, NODE, SELF}):
            self.assertEqual(binding['inputs'].get(name), sha(root / name), name)
        self.assertEqual(binding, verify_reuse_v2(binding, root, self.selection))

    def test_omitted_focal_source_and_incompatible_binding_rejected(self):
        root = self.mirror()
        with self.assertRaisesRegex(ConfigError, 'capture rejected'):
            capture_binding_v2(self.manifest(root, omit=FOCAL), root, self.selection)
        root = self.mirror()
        old = capture_binding_v2(self.manifest(root), root, self.selection)
        old['inputs'].pop(FOCAL, None)
        with self.assertRaisesRegex(ConfigError, 'reuse rejected'):
            verify_reuse_v2(old, root, self.selection)

    def test_drift_in_assertion_body_rejects_capture_and_reuse(self):
        root = self.mirror()
        source = self.manifest(root)
        binding = capture_binding_v2(source, root, self.selection)
        path = root / FOCAL
        original = path.read_bytes()
        needle = b"expect(new URL(page.url()).search).toBe('');"
        self.assertEqual(original.count(needle), 1)
        altered = original.replace(needle, b"expect(new URL(page.url()).search).toBe('?drift=1');")
        self.assertEqual(original.count(b'\n'), altered.count(b'\n'))
        self.assertEqual([(i, x) for i, x in enumerate(original.splitlines()) if x.lstrip().startswith(b'test(')],
                         [(i, x) for i, x in enumerate(altered.splitlines()) if x.lstrip().startswith(b'test(')])
        path.write_bytes(altered)
        self.assertNotEqual(sha(path), sha(ROOT / FOCAL))
        with self.assertRaisesRegex(ConfigError, 'capture rejected'):
            capture_binding_v2(source, root, self.selection)
        with self.assertRaisesRegex(ConfigError, 'reuse rejected'):
            verify_reuse_v2(binding, root, self.selection)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
