"""R1/N1 round2: real private FS/CLI/validation, UNIT runtime boundaries.

The unittest runner is a subprocess. Only that process changes its umask,
restoring it in finally. No generation parents are supplied by positive fixtures.
Missing per-component private creation must break recovery/activation under022;
relaxed ownership/adoption must break the negative unchanged-state controls.
"""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import test_cliente_runtime_v2_fix_r1 as prior
from parte3 import config_v2, ingress_v2, release_v2, runtime, runtime_v2
from parte3.config import ConfigError, private_write


@contextlib.contextmanager
def caller_umask(mask):
    previous = os.umask(mask)
    try:
        yield
    finally:
        observed = os.umask(previous)
        if observed != mask:
            raise AssertionError('Product changed caller umask')


def tree_state(root):
    # Own UNIT fixture only; keep private bytes in memory, never in assertions.
    result = {}
    for p in [root, *sorted(root.rglob('*'))]:
        info = p.lstat()
        value = os.readlink(p) if p.is_symlink() else p.read_bytes() if p.is_file() else None
        result[str(p.relative_to(root))] = (info.st_uid, info.st_mode, value)
    return result


class GenerationUmaskTests(unittest.TestCase):
    masks = (0o022, 0o077)

    @contextlib.contextmanager
    def own(self, mask):
        with tempfile.TemporaryDirectory() as tmp, caller_umask(mask):
            data = Path(tmp)
            c, selected = prior.fixture(data, name='umask-r2')
            c['executionRun'] = 'UNIT-round2'
            yield data, c, selected

    def cli(self, data, c, action, *extra):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = prior.axion.main([action, '--instance', c['instance'], '--data-dir', str(data), *extra])
        return code, json.loads(out.getvalue() or err.getvalue())

    def fresh_args(self, selected):
        return ['--profile', 'demo', '--source', 'local-id', '--release-lock', str(selected),
                '--cliente', 'enabled', '--local-https-port', '18443', '--local-api-https-port', '18444',
                '--tls-cert-file', '/own/leaf.pem', '--tls-key-file', '/own/leaf.key', '--tls-ca-file', '/own/ca.pem']

    @contextlib.contextmanager
    def unit_environment(self, c):
        images = release_v2.resolve(prior.lock_fixture(), c['cliente']['enabled'], False)
        with patch.object(runtime, 'preflight'), patch.object(runtime_v2, 'preflight'), \
                patch.object(runtime_v2, 'prepare_images', side_effect=lambda lock, enabled, source: release_v2.resolve(lock, enabled, False)), \
                patch.object(ingress_v2, 'validate_tls'), patch.object(runtime, 'network_inventory', return_value=[]), \
                patch.object(runtime, 'choose_subnet', return_value='172.31.249.0/24'), \
                patch.object(runtime, 'container_infos', return_value=[]), \
                patch.object(runtime, 'docker', side_effect=AssertionError('UNIT must not call Docker')):
            yield images

    def private_generation(self, root, stage):
        self.assertTrue(stage.relative_to(root).parts[0] == 'generations')
        for p in (root, root/'generations', stage.parent, stage):
            info = p.lstat()
            self.assertEqual(stat.S_IMODE(info.st_mode), 0o700, 'NEW generation ancestor must be private independently of caller umask')
            self.assertEqual(info.st_uid, os.getuid())
            self.assertTrue(stat.S_ISDIR(info.st_mode) and not p.is_symlink())

    def failed_fresh(self, data, c, selected):
        with self.unit_environment(c), patch.object(config_v2, 'fresh_config', return_value=copy.deepcopy(c)), \
                patch.object(ingress_v2, 'render', side_effect=ConfigError('UNIT intentional preparation failure')):
            code, _ = self.cli(data, c, 'up', *self.fresh_args(selected))
        self.assertEqual(code, 2)
        root = data/c['instance']
        journal = json.loads((root/'transition.json').read_text())
        self.assertEqual((journal['state'], journal['phase']), ('failed', 'preparing'))
        return root, Path(journal['stage'])

    def test_failed_preparation_creates_all_new_ancestors_private(self):
        for mask in self.masks:
            with self.subTest(mask=oct(mask)), self.own(mask) as (data, c, selected):
                root, stage = self.failed_fresh(data, c, selected)
                self.private_generation(root, stage)

    def test_public_failed_status_and_warm_keep_original_private_target(self):
        for mask in self.masks:
            with self.subTest(mask=oct(mask)), self.own(mask) as (data, c, selected):
                root, stage = self.failed_fresh(data, c, selected)
                original = {n:(stage/n).read_bytes() for n in ('instance.json', 'images.lock.json', 'selection.json')}
                with self.unit_environment(c):
                    code, result = self.cli(data, c, 'status')
                self.assertEqual((code, result['status'], result.get('ready')), (0, 'failed', False))
                self.assertTrue(config_v2.load_v2(data, c['instance']) == c, 'original private configuration retained')
                with self.unit_environment(c), patch.object(config_v2, 'fresh_config', side_effect=AssertionError('No regeneration')), \
                        patch.object(runtime, 'compose', return_value=SimpleNamespace(stdout=b'', returncode=0)), \
                        patch.object(runtime_v2, '_execute', return_value={'status':'UNIT-prepared-not-started'}):
                    code, result = self.cli(data, c, 'up')
                self.assertEqual((code, result['status']), (0, 'UNIT-prepared-not-started'))
                self.assertTrue(all((stage/n).read_bytes() == b for n, b in original.items()), 'no private/lock/selection rewrite')
                self.assertEqual(json.loads((root/'transition.json').read_text())['phase'], 'executing')
                self.private_generation(root, stage)

    def test_fresh_complete_render_reaches_real_selection_validation_boundary(self):
        for mask in self.masks:
            with self.subTest(mask=oct(mask)), self.own(mask) as (data, c, selected):
                with self.unit_environment(c), patch.object(runtime, 'compose', return_value=SimpleNamespace(stdout=b'', returncode=0)), \
                        patch.object(runtime_v2, '_execute', return_value={'status':'UNIT-prepared-not-started'}):
                    try:
                        result = runtime_v2.install(c, data, selected)
                    except ConfigError:
                        self.fail('Owned fresh preparation rejected before its real validation boundary')
                self.assertEqual(result['status'], 'UNIT-prepared-not-started')
                root = data/c['instance'];journal = json.loads((root/'transition.json').read_text());stage = Path(journal['stage'])
                self.assertEqual((journal['state'], journal['phase']), ('transitioning', 'executing'))
                self.private_generation(root, stage)
                runtime_v2.validate_selection(c, stage.parent, root)

    def test_public_activation_validates_private_generation_before_runtime(self):
        for mask in self.masks:
            for enabled in (False, True):
                with self.subTest(mask=oct(mask), enabled=enabled), self.own(mask) as (data, c, selected):
                    c['cliente']['enabled'] = not enabled
                    root = prior.save_installed(c, data)
                    self.assertFalse((root/'generations').exists())
                    before = {n:(root/n).read_bytes() for n in ('instance.json', 'images.lock.json', 'selection.json', 'compose.json', 'compose.env')}
                    mutations = []
                    def compose(config, directory, args, **kwargs):
                        if 'config' in args:return SimpleNamespace(stdout=b'', returncode=0)
                        mutations.append(args)
                        raise ConfigError('UNIT activation mutation boundary')
                    with self.unit_environment(c), patch.object(runtime, 'compose', compose):
                        code, result = self.cli(data, c, 'cliente-enable' if enabled else 'cliente-disable')
                    self.assertEqual((code, result.get('cause')), (2, 'UNIT activation mutation boundary'))
                    self.assertEqual(len(mutations), 1)
                    journal = json.loads((root/'transition.json').read_text());stage = Path(journal['stage'])
                    self.assertTrue(journal['activationOnly'])
                    self.private_generation(root, stage)
                    self.assertTrue(all((root/n).read_bytes() == b for n, b in before.items()), 'old active files unchanged')

    def attempt(self, c, data, selected, callsite):
        with self.unit_environment(c), patch.object(runtime, 'compose', return_value=SimpleNamespace(stdout=b'', returncode=0)), \
                patch.object(runtime_v2, '_execute', return_value={'status':'UNIT-prepared-not-started'}), \
                patch.object(runtime_v2, '_activate', return_value={'status':'UNIT-activation-not-started'}):
            if callsite == 'transition':
                images = release_v2.resolve(prior.lock_fixture(), c['cliente']['enabled'], False)
                return runtime_v2._transition(c, data, selected.read_bytes(), images)
            return runtime_v2.set_cliente(c, data, not c['cliente']['enabled'])

    def guard(self, kind):
        for mask in self.masks:
            for callsite in ('transition', 'activation'):
                with self.subTest(mask=oct(mask), callsite=callsite, kind=kind), self.own(mask) as (data, c, selected):
                    root = prior.save_installed(c, data);g = root/'generations'
                    if kind == 'insecure':g.mkdir(mode=0o755);g.chmod(0o755)
                    elif kind == 'file':private_write(g, 'UNIT sentinel')
                    elif kind == 'symlink':
                        target = data/'outside';target.mkdir(mode=0o700);private_write(target/'sentinel', 'unchanged');g.symlink_to(target)
                    elif kind == 'dangling-symlink':g.symlink_to(data/'absent')
                    elif kind in ('timestamp', 'stage'):
                        g.mkdir(mode=0o700);stamp = g/'123456';stamp.mkdir(mode=0o700)
                        if kind == 'stage':(stamp/c['instance']).mkdir(mode=0o700)
                        private_write(stamp/'sentinel', 'unchanged')
                    elif kind == 'nonowned':g.mkdir(mode=0o700)
                    before = tree_state(data)
                    real_lstat = Path.lstat
                    def metadata(p, *args, **kwargs):
                        info = real_lstat(p, *args, **kwargs)
                        if p == g and kind == 'nonowned':
                            fields = list(info);fields[4] = os.getuid()+1
                            return os.stat_result(fields)
                        return info
                    with patch.object(runtime_v2.time, 'time_ns', return_value=123456), patch.object(Path, 'lstat', metadata):
                        with self.assertRaises((ConfigError, OSError), msg='Reject existing unsafe/unexpected state before any write'):
                            self.attempt(c, data, selected, callsite)
                    self.assertTrue(tree_state(data) == before, 'no repair/adoption/overwrite or new descendants on rejection')

    def test_insecure_generation_rejected_unchanged(self):self.guard('insecure')
    def test_unexpected_generation_file_rejected_unchanged(self):self.guard('file')
    def test_generation_symlink_rejected_unchanged(self):self.guard('symlink')
    def test_dangling_generation_symlink_rejected_unchanged(self):self.guard('dangling-symlink')
    def test_nonowned_generation_metadata_rejected_unchanged(self):self.guard('nonowned')
    def test_existing_timestamp_collision_rejected_unchanged(self):self.guard('timestamp')
    def test_existing_stage_collision_rejected_unchanged(self):self.guard('stage')

    def test_legitimate_existing_private_generations_remain_valid(self):
        for mask in self.masks:
            for callsite in ('transition', 'activation'):
                with self.subTest(mask=oct(mask), callsite=callsite), self.own(mask) as (data, c, selected):
                    root = prior.save_installed(c, data);g = root/'generations';g.mkdir(mode=0o700)
                    private_write(g/'sentinel', 'retained')
                    before = (g/'sentinel').read_bytes()
                    with patch.object(runtime_v2.time, 'time_ns', return_value=123456):
                        try:
                            self.attempt(c, data, selected, callsite)
                        except ConfigError:
                            self.fail('Legitimate owned private generations must remain usable')
                    self.private_generation(root, g/'123456'/c['instance'])
                    self.assertTrue((g/'sentinel').read_bytes() == before)


if __name__ == '__main__':unittest.main()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
