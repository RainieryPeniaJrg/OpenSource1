"""Runtime fix regressions. Compose tests invoke the real CLI, never start services.

Registry branch tests below are UNIT tests with simulated registry I/O, NOT a
public registry acceptance or an assertion that any release is published.
"""
import contextlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from parte3 import runtime
from parte3.config import ConfigError, create


class RegistryLockUnitTests(unittest.TestCase):
    """SIMULATED registry I/O: fixture digest bytes are real LOCAL image IDs,
    deliberately assigned to registry.invalid solely to test branch behavior.
    They are not registry manifest digests and must never be published/pulled.
    """
    def fixture_lock(self):
        import copy
        value = copy.deepcopy(json.loads((ROOT / 'deploy/parte3/images.lock.json').read_text()))
        for name, entry in value['images'].items():
            entry['repository'] = 'registry.invalid/unit-only/' + name
            entry['registryDigest'] = entry.pop('localImageId')
            entry.pop('localTag')
        return value

    def test_registry_branch_persists_effective_immutable_service_refs_for_backup(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            c = create(root / 'data', 'registry-unit', 'demo', 'registry', 19881, 19882, '172.31.251.0/24')
            lock = self.fixture_lock()
            (root / 'deploy/parte3').mkdir(parents=True)
            (root / 'deploy/parte3/images.lock.json').write_text(json.dumps(lock))
            def registry_io(args, **kwargs):
                if args[0] == 'pull':
                    self.assertIn(args[1], [e['repository'] + '@' + e['registryDigest'] for e in lock['images'].values()])
                    return subprocess.CompletedProcess(args, 0, b'', b'')
                self.fail('Unexpected external operation in registry UNIT: ' + args[0])
            with patch.object(runtime, 'ROOT', root), patch.object(runtime, 'docker', side_effect=registry_io), patch.object(runtime, 'create_context', side_effect=AssertionError('No build fallback')):
                images = runtime.images_for(c, root / 'data', 'registry')
            saved = root / 'data/registry-unit/images.lock.json'
            self.assertTrue(saved.is_file(), 'Registry install must persist the lock required by backup')
            actual = json.loads(saved.read_text())
            for name, entry in lock['images'].items():
                expected = entry['repository'] + '@' + entry['registryDigest']
                self.assertEqual(expected, images[name])
                self.assertEqual(expected, actual['images'][name]['effectiveReference'])
            self.assertEqual(lock['sourceManifestSha256'], actual['sourceManifestSha256'])

    def test_legacy_build_lock_uses_image_id_and_rejects_tag_only_or_malformed_registry(self):
        lock = json.loads((ROOT / 'deploy/parte3/images.lock.json').read_text())
        expected = {s: lock['images'][s]['localImageId'] for s in ('api', 'web', 'worker', 'bootstrap', 'gateway')}
        self.assertEqual(expected, runtime.image_references(lock))
        for entry in lock['images'].values():
            entry.pop('localImageId')
            entry.pop('effectiveReference',None)  # The negative fixture is tag-only, not another valid immutable lock.
        with self.assertRaises(ConfigError):
            runtime.image_references(lock)
        fixture = self.fixture_lock()
        fixture['images']['api']['registryDigest'] = 'not-a-digest'
        with self.assertRaises(ConfigError):
            runtime.image_references(fixture, registry=True)

    def test_partial_registry_pull_failure_does_not_replace_prior_instance_lock_unit(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            c = create(root / 'data', 'failed-unit', 'demo', 'registry', 19881, 19882, '172.31.251.0/24')
            (root / 'deploy/parte3').mkdir(parents=True)
            (root / 'deploy/parte3/images.lock.json').write_text(json.dumps(self.fixture_lock()))
            saved = root / 'data/failed-unit/images.lock.json'
            saved.write_text('prior-instance-lock-marker')
            failure = ConfigError('Simulated registry network failure; UNIT only')
            with patch.object(runtime, 'ROOT', root), patch.object(runtime, 'docker', side_effect=[subprocess.CompletedProcess([], 0, b'', b''), failure]):
                with self.assertRaises(ConfigError):
                    runtime.images_for(c, root / 'data', 'registry')
            self.assertEqual('prior-instance-lock-marker', saved.read_text())

    def test_unpublished_registry_refused_before_creating_instance(self):
        import axion
        with tempfile.TemporaryDirectory() as d:
            data = Path(d)
            with patch.object(runtime, 'preflight'), patch.object(runtime, 'container_infos', return_value=[]), \
                    patch.object(runtime, 'docker', return_value=subprocess.CompletedProcess([], 0, b'', b'')), \
                    contextlib.redirect_stderr(__import__('io').StringIO()):
                self.assertEqual(2, axion.main(['up', '--instance', 'null-unit', '--source', 'registry', '--data-dir', str(data)]))
            self.assertFalse((data / 'null-unit').exists())

    def test_pull_only_backup_restore_uses_locked_ref_not_local_tag_unit(self):
        # Real file hashing/archive/encryption; SIMULATED DB, registry and runtime.
        from parte3 import backup
        with tempfile.TemporaryDirectory() as d:
            data = Path(d)
            c = create(data, 'pull-unit', 'demo', 'registry', 19881, 19882, '172.31.251.0/24')
            root = data / 'pull-unit'
            for name in ('storage/uploads', 'storage/keys', 'broker', 'private'):
                (root / name).mkdir(parents=True, exist_ok=True)
            (root / 'storage/uploads/sentinel').write_text('unit sentinel')
            lock = self.fixture_lock()
            for e in lock['images'].values():
                e['effectiveReference'] = e['repository'] + '@' + e['registryDigest']
            (root / 'images.lock.json').write_text(json.dumps(lock))
            fake = subprocess.CompletedProcess([], 0, b'unit-db-dump-not-real', b'')
            with patch.object(runtime, 'container_infos', return_value=[]), \
                    patch.object(runtime, 'compose', return_value=subprocess.CompletedProcess([], 0, b'unit-pg', b'')), \
                    patch.object(runtime, 'docker', return_value=fake):
                receipt = backup.backup(c, data)
            rendered = {}
            def render(config, data_dir, images):
                rendered.update(images)
            def io(args, **kwargs):
                if args[:2] == ['image', 'inspect']:
                    self.assertIn(args[2], [e['effectiveReference'] for e in lock['images'].values()])
                elif args[0] not in ('volume', 'exec'):
                    self.fail('No SDK/build/tag/pull fallback allowed in cached UNIT: ' + repr(args))
                return subprocess.CompletedProcess(args, 0, b'', b'')
            with patch.object(runtime, 'container_infos', return_value=[]), patch.object(runtime, 'docker', side_effect=io), \
                    patch.object(runtime, 'choose_subnet', return_value='172.31.250.0/24'), patch.object(runtime, 'preflight'), \
                    patch.object(runtime, 'render', side_effect=render), patch.object(runtime, 'compose', return_value=fake), \
                    patch.object(runtime, 'sql'), patch.object(runtime, 'grant_runtime'), patch.object(runtime, 'bootstrap'), \
                    patch.object(runtime, 'verify', return_value={'status': 'unit-only'}):
                try:
                    result = backup.restore(c, data, receipt['archive'], 'restored-unit')
                except KeyError as error:
                    self.fail('Pull-only restore incorrectly requires historical tag: ' + str(error))
            self.assertTrue(result['restoreTested'])
            self.assertEqual({s: e['effectiveReference'] for s, e in lock['images'].items()}, rendered)
            self.assertEqual('unit sentinel', (data / 'restored-unit/storage/uploads/sentinel').read_text())


class ResourceOwnershipUnitTests(unittest.TestCase):
    def test_each_effective_resource_requires_owner_project_and_role(self):
        # Unit boundary inventory, not a Docker acceptance. Real sentinel tests
        # independently exercise the exact-volume path against the daemon.
        for kind, role in [('volume', 'postgres'), ('network', 'backend'), ('network', 'local'), ('container', 'api')]:
            name = 'axion-parte3-owner-unit' + ('_postgres' if kind == 'volume' else '-' + role + ('-1' if kind == 'container' else ''))
            labels = {'axion.parte3.owner': 'owner-unit', 'com.docker.compose.project': 'axion-parte3-owner-unit', 'com.docker.compose.' + ('service' if kind == 'container' else kind): role}
            for missing in [None, *labels]:
                actual = dict(labels)
                if missing:
                    actual.pop(missing)
                row = {'Labels': actual} if kind != 'container' else {'Config': {'Labels': actual}}
                def io(args, **kwargs):
                    if args[:2] == ['volume', 'ls']:
                        return subprocess.CompletedProcess(args, 0, (name if kind == 'volume' else '').encode(), b'')
                    if args[:2] == ['network', 'ls']:
                        return subprocess.CompletedProcess(args, 0, (name if kind == 'network' else '').encode(), b'')
                    if args[0] == 'ps':
                        return subprocess.CompletedProcess(args, 0, (name if kind == 'container' else '').encode(), b'')
                    return subprocess.CompletedProcess(args, 0, json.dumps([row]).encode(), b'')
                with self.subTest(kind=kind, role=role, missing=missing), patch.object(runtime, 'docker', side_effect=io):
                    if missing:
                        with self.assertRaises(ConfigError):
                            runtime.validate_resources('owner-unit')
                    else:
                        runtime.validate_resources('owner-unit')
                        with self.assertRaises(ConfigError):
                            runtime.validate_resources('owner-unit', fresh=True)


class ComposeEnvironmentTests(unittest.TestCase):
    def test_real_effective_compose_rejects_all_inherited_internal_overrides(self):
        # Break caught: inherited AXION_* winning over generated instance values.
        with tempfile.TemporaryDirectory() as d:
            data = Path(d)
            c = create(data, 'fix-env', 'demo', 'build', 19881, 19882, '172.31.251.0/24')
            images = {s: 'not-executed-' + s + ':fixture' for s in ('api', 'web', 'worker', 'bootstrap', 'gateway')}
            poison = {
                'AXION_INSTANCE': 'foreign-marker', 'AXION_PROJECT': 'foreign-project',
                'AXION_UID': '0', 'AXION_GID': '0', 'AXION_PRIVATE': str(data / 'foreign-private'),
                'AXION_STORAGE': str(data / 'foreign-storage'), 'AXION_BROKER': str(data / 'foreign-broker'),
                'AXION_SUBNET': '10.242.1.0/24', 'AXION_PROFILE': 'base',
                'AXION_ENVIRONMENT': 'Poison', 'AXION_API_PORT': '29881', 'AXION_WEB_PORT': '29882',
                **{'AXION_' + s.upper() + '_IMAGE': 'foreign-' + s + ':fixture' for s in images},
                'COMPOSE_FILE': str(data / 'missing.yml'), 'COMPOSE_PROJECT_NAME': 'foreign-project',
                'COMPOSE_ENV_FILES': str(data / 'missing.env'), 'COMPOSE_PROFILES': 'foreign-profile',
            }
            (data / '.env').write_text('\n'.join(k + '=' + v for k, v in poison.items()) + '\n')
            # Only network discovery is isolated; Docker Compose interpolation is REAL.
            with patch.dict(os.environ, poison), contextlib.chdir(data), \
                    patch.object(runtime, 'network_inventory', return_value=[]), \
                    patch.object(runtime, 'choose_subnet', return_value='172.31.250.0/24'):
                runtime.render(c, data, images)
                effective = json.loads(runtime.compose(c, data, ['--profile', 'admin', 'config', '--format', 'json']).stdout)
            services = effective['services']
            self.assertEqual('axion-parte3-fix-env', effective['name'])
            for s in services.values():
                self.assertEqual('fix-env', s['labels']['axion.parte3.owner'])
            for name in ('api', 'web', 'bootstrap', 'relay', 'consumer', 'rabbitmq'):
                self.assertEqual(f'{os.getuid()}:{os.getgid()}', services[name]['user'])
            for name, image in [('api', 'api'), ('web', 'web'), ('relay', 'worker'), ('consumer', 'worker'), ('bootstrap', 'bootstrap')]:
                self.assertEqual(images[image], services[name]['image'])
            self.assertEqual(['verify', 'demo'], services['bootstrap']['command'])
            for name in ('api', 'web', 'relay', 'consumer'):
                self.assertEqual('Development', services[name]['environment']['DOTNET_ENVIRONMENT'])
            for name, port in [('api', 19882), ('web', 19881)]:
                self.assertEqual('127.0.0.1', services[name]['ports'][0]['host_ip'])
                self.assertEqual(str(port), services[name]['ports'][0]['published'])
            root = data / 'fix-env'
            mounts = {m['target']: m['source'] for m in services['web']['volumes']}
            self.assertEqual(str(root / 'private/web.json'), mounts['/app/appsettings.Development.json'])
            self.assertEqual(str(root / 'storage'), mounts['/app/storage'])
            broker_mounts = {m['target']: m['source'] for m in services['rabbitmq']['volumes']}
            self.assertEqual(str(root / 'broker'), broker_mounts['/var/lib/rabbitmq'])
            self.assertEqual('axion-parte3-fix-env_postgres', effective['volumes']['postgres']['name'])
            self.assertEqual('axion-parte3-fix-env-backend', effective['networks']['backend']['name'])
            self.assertEqual('172.31.251.0/24', effective['networks']['backend']['ipam']['config'][0]['subnet'])
            self.assertNotIn('foreign-', json.dumps(effective))
            # No silently using .env if the instance-specific file is absent.
            (root / 'compose.env').unlink()
            with contextlib.chdir(data):
                with self.assertRaises(ConfigError):
                    runtime.compose(c, data, ['config', '--format', 'json'])

    def test_operational_docker_context_config_and_explicit_builder_boundary_survive(self):
        # CLI consumes AXION_BUILDER before child-env sanitization.
        import axion
        with tempfile.TemporaryDirectory() as d:
            data = Path(d)
            c = create(data, 'fix-cli', 'demo', 'build', 19881, 19882, '172.31.251.0/24')
            with patch.dict(os.environ, {'DOCKER_CONTEXT': 'operator-context', 'DOCKER_CONFIG': str(data / 'docker-config'), 'AXION_BUILDER': 'operator-builder'}):
                clean = runtime.clean_environment()
                self.assertEqual('operator-context', clean['DOCKER_CONTEXT'])
                self.assertEqual(str(data / 'docker-config'), clean['DOCKER_CONFIG'])
                with patch.object(runtime, 'up', return_value={'status': 'unit-only'}) as up, contextlib.redirect_stdout(__import__('io').StringIO()):
                    self.assertEqual(0, axion.main(['up', '--instance', 'fix-cli', '--data-dir', str(data)]))
                    self.assertEqual('operator-builder', up.call_args.args[3])
                    self.assertEqual(0, axion.main(['up', '--instance', 'fix-cli', '--data-dir', str(data), '--builder', 'explicit-builder']))
                    self.assertEqual('explicit-builder', up.call_args.args[3])
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
