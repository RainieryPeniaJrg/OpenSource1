"""Opt-in real Docker collision regression, owned synthetic volumes ONLY.

Creates no application services. Helper containers are networkless/cap-drop and
bounded; no foreign volume is opened. Owned sentinel volumes are retained.
"""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
import axion
from parte3 import runtime, backup
from parte3.config import ConfigError, create

IMAGE = json.loads((ROOT / 'deploy/parte3/images.lock.json').read_text())['infrastructureImages'][0]


class ExactVolumeCollisionTests(unittest.TestCase):
    def volume(self, incompatible):
        instance = 'fx-' + format(time.time_ns(), 'x')
        project = 'axion-parte3-' + instance
        name = project + '_postgres'
        self.assertEqual(b'', runtime.docker(['volume', 'ls', '-q', '--filter', 'name=^' + name + '$']).stdout.strip())
        labels = {'axion.fix.run': instance, **incompatible}
        args = ['volume', 'create']
        for k, v in labels.items():
            args += ['--label', k + '=' + v]
        runtime.docker([*args, name])
        self.helper(name, instance, 'printf owned-fix-sentinel > /var/lib/postgresql/data/sentinel', readonly=False)
        return instance, name

    def helper(self, name, instance, command, readonly=True):
        # Official PostgreSQL VOLUME is explicitly covered: no anonymous volume.
        mount = 'type=volume,src=' + name + ',dst=/var/lib/postgresql/data' + (',readonly' if readonly else '')
        return runtime.docker(['run', '--rm', '--pull=never', '--name', 'axion-fix-helper-' + instance,
                               '--label', 'axion.fix.run=' + instance, '--network', 'none', '--restart', 'no',
                               '--memory', '32m', '--memory-swap', '64m', '--cpus', '0.25', '--pids-limit', '32',
                               '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges:true',
                               '--mount', mount, '--entrypoint', 'sh', IMAGE, '-c', command]).stdout

    def state(self, name, instance):
        info = json.loads(runtime.docker(['volume', 'inspect', name]).stdout)[0]
        sentinel = self.helper(name, instance, 'cat /var/lib/postgresql/data/sentinel')
        return {'volume': info, 'sentinel_sha256': hashlib.sha256(sentinel).hexdigest()}

    def tree(self, root):
        return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in root.rglob('*') if p.is_file()}

    def variants(self):
        return [
            {'axion.parte3.owner': 'foreign-fixture', 'com.docker.compose.project': 'foreign-fixture'},
            {},
            {'axion.parte3.owner': 'foreign-fixture'},
        ]

    def test_fresh_up_refuses_exact_volume_before_config_and_preserves_sentinel(self):
        for incompatible in self.variants():
            with self.subTest(labels=incompatible), tempfile.TemporaryDirectory() as d:
                instance, name = self.volume(incompatible)
                before = self.state(name, instance)
                data = Path(d)
                (data / 'unrelated-marker').write_text('preserve this owned fixture')
                files = self.tree(data)
                output = io.StringIO()
                # Stop the old buggy CLI after config creation, before any app/image
                # effects. Detection and sentinel I/O use the REAL Docker daemon.
                with patch.object(runtime, 'up', return_value={'status': 'unexpected-config-created'}), contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                    code = axion.main(['up', '--instance', instance, '--data-dir', str(data), '--web-port', '19881', '--api-port', '19882'])
                after = self.state(name, instance)
                self.assertEqual(before, after, 'Sentinel/volume metadata must never be adopted or relabelled')
                self.assertEqual(2, code, 'Homonymous foreign volume must be rejected, not create config')
                self.assertEqual(files, self.tree(data), 'No new instance/private configuration on refusal')
                self.assertFalse((data / instance).exists())
                self.assertEqual([], runtime.container_infos(instance))
                print(json.dumps({'kind': 'real-volume-fresh', 'instance': instance, 'name': name, 'preserved': before == after, 'rejected': code == 2}))

    def test_restore_refuses_exact_volume_before_staging_and_preserves_source(self):
        for incompatible in self.variants():
            with self.subTest(labels=incompatible), tempfile.TemporaryDirectory() as d:
                target, name = self.volume(incompatible)
                data = Path(d)
                c = create(data, 'source-unit', 'demo', 'build', 19881, 19882, '172.31.251.0/24')
                archive = data / 'archive.enc'
                archive.write_bytes(b'not-decrypted-by-this-preflight-test')
                before = self.state(name, target)
                files = self.tree(data)
                with patch.object(backup, 'run_cipher', side_effect=AssertionError('Reached decryption before rejecting foreign volume')):
                    with self.assertRaises(ConfigError):
                        backup.restore(c, data, archive, target)
                self.assertEqual(before, self.state(name, target))
                self.assertEqual(files, self.tree(data))
                self.assertFalse((data / target).exists())
                self.assertEqual([], list(data.glob('.restore-*')))
                self.assertEqual([], runtime.container_infos(target))
                print(json.dumps({'kind': 'real-volume-restore', 'instance': target, 'name': name, 'preserved': True, 'rejected_before_decrypt': True}))
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
