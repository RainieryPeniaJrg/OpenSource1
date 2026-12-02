"""Raw execution evidence survives removal of disposable runtime directories."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest

from scripts.parte3.durable import preserve_artifact, verify_artifact


class DurableEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.TemporaryDirectory(dir=os.environ['TMPDIR'])
        self.addCleanup(self.work.cleanup)
        self.root = Path(self.work.name)

    def test_raw_log_remains_verifiable_after_scratch_is_removed(self):
        raw = self.root / 'raw.log'
        raw.write_bytes('Theory(value: "a\u2028b")\nPassed\n'.encode())
        ref = preserve_artifact(raw, self.root / 'durable')
        self.assertEqual(hashlib.sha256(raw.read_bytes()).hexdigest(), ref['sha256'])
        self.assertEqual(str(raw), ref['original_path'])
        raw.unlink()
        self.assertTrue(verify_artifact(ref))
        self.assertEqual(0o600, Path(ref['path']).stat().st_mode & 0o777)
        self.assertEqual(0o700, Path(ref['path']).parent.stat().st_mode & 0o777)

    def test_corruption_of_retained_blob_is_rejected(self):
        raw = self.root / 'raw.trx'
        raw.write_text('<TestRun/>')
        ref = preserve_artifact(raw, self.root / 'durable')
        Path(ref['path']).write_text('<corrupt/>')
        self.assertFalse(verify_artifact(ref))
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            preserve_artifact(raw, self.root / 'durable')

    def test_missing_raw_file_cannot_be_credited_as_retained(self):
        with self.assertRaises(FileNotFoundError):
            preserve_artifact(self.root / 'lost.log', self.root / 'durable')
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
