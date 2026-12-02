"""Compose effect model; production execute, admission, handoff and readback run unchanged."""
from contextlib import ExitStack
from copy import deepcopy
import unittest
from unittest.mock import patch

from parte3 import runtime, runtime_v2
from parte3.config import ConfigError
import test_tailnet_publication_recovery as recovery
from test_tailnet_publication_topology import B, F, NET


class ReadbackReached(Exception):
    pass


class ComposeModel:
    def __init__(self, fixture, *, drift=True, external_change=False):
        self.fixture = fixture
        self.drift = drift
        self.external_change = external_change
        self.pg = fixture.apps[-1]
        self.before_id = self.pg['Id']
        self.commands = []
        self.bootstrap_modes = []
        self.journal_writes = []

    def compose(self, config, data_dir, args):
        self.commands.append(list(args))
        if args[0] != 'up' or args[-1] != 'postgres':
            raise AssertionError('unexpected Compose effect')
        force, preserve = ('--force-recreate' in args, '--no-recreate' in args)
        if force and preserve:
            raise AssertionError('incompatible recreation options')
        # Compose normally replaces an existing shell on config hash drift.
        # Other admitted metadata stays valid, so only exact ID readback catches it.
        if self.external_change or force or (self.drift and not preserve):
            self.pg['Id'] = '6' * 64
        spec = self.fixture.d['services']['postgres']
        sel = spec['networks']['backend']['ipv4_address']
        self.pg['Config']['Labels'].update(spec['labels'], **{
            'com.docker.compose.project.config_files': str(recovery.STAGE / 'compose.json')})
        self.pg['Config']['Image'] = spec['image']
        ep = self.pg['NetworkSettings']['Networks'][B]
        ep.update(NetworkID=F, IPAddress=sel, EndpointID='4' * 64,
                  IPAMConfig={'IPv4Address': sel})
        ep['DNSNames'][-1] = self.pg['Id'][:12]
        self.pg['State'].update(Running=True, Pid=42)

    def bootstrap(self, config, data_dir, mode):
        self.bootstrap_modes.append(mode)
        if mode != 'verify':
            raise AssertionError('unexpected bootstrap write')
        raise ReadbackReached

    def execute(self, journal):
        f = self.fixture
        with ExitStack() as stack:
            for owner, name, effect in (
                (runtime, 'docker', f.transport),
                (runtime, 'container_infos', lambda _: f.apps),
                (runtime, 'compose', self.compose),
                (runtime, 'bootstrap', self.bootstrap),
                (runtime, 'grant_runtime', AssertionError('unexpected grants')),
                (runtime, 'write_json', lambda p, value: self.journal_writes.append(deepcopy(value))),
                (runtime_v2, 'require_complete_restore', lambda *a: None),
                (runtime_v2, 'instance_dir', lambda *a: recovery.ROOT),
                (runtime_v2, 'validate_selection', lambda *a: None),
                (runtime_v2, '_source_resources', lambda *a: f.d),
            ):
                stack.enter_context(patch.object(owner, name, side_effect=effect))
            runtime_v2._execute(f.c, recovery.ROOT.parent, recovery.STAGE, journal)


class PreparedPostgresEffectTests(unittest.TestCase):
    def prepared(self):
        fixture = recovery.RecoveryTests()
        f, j = fixture.fixture()
        fixture.replacement(f, j)
        return f, j

    def test_tailnet_config_drift_preserves_exact_id_and_reaches_verify(self):
        f, j = self.prepared()
        model = ComposeModel(f)
        try:
            model.execute(j)
        except (ConfigError, ReadbackReached) as result:
            self.assertEqual(model.pg['Id'], model.before_id, 'Compose recreated the prepared PostgreSQL ID')
            self.assertIsInstance(result, ReadbackReached)
        else:
            self.fail('expected the verification boundary')
        self.assertEqual(len(model.commands), 1)
        self.assertEqual(j['graphReadbacks'][-1]['postgres'], model.before_id)
        self.assertEqual(model.bootstrap_modes, ['verify'])

    def test_wrong_prepared_id_is_rejected_before_any_effect(self):
        f, j = self.prepared()
        j['preparedPostgres'] = '9' * 64
        before = deepcopy(j)
        model = ComposeModel(f)
        with self.assertRaises(ConfigError):
            model.execute(j)
        self.assertEqual((model.commands, model.bootstrap_modes, model.journal_writes, f.effects), ([], [], [], []))
        self.assertEqual(j, before)

    def test_post_up_readback_rejects_even_an_external_id_change(self):
        f, j = self.prepared()
        model = ComposeModel(f, drift=False, external_change=True)
        with self.assertRaises(ConfigError):
            model.execute(j)
        self.assertEqual(len(model.commands), 1)
        self.assertNotEqual(model.pg['Id'], model.before_id)
        self.assertEqual(j['preparedPostgres'], model.before_id)
        self.assertEqual(model.bootstrap_modes, [])

    def test_first_legacy_replacement_still_recreates_without_config_drift(self):
        f, j = recovery.RecoveryTests().fixture()
        j['migrate'] = False  # End at verify; this test exercises only replacement.
        model = ComposeModel(f, drift=False)
        with self.assertRaises(ReadbackReached):
            model.execute(j)
        self.assertNotEqual(model.before_id, model.pg['Id'])
        self.assertEqual(j['preparedPostgres'], model.pg['Id'])
        self.assertEqual(model.bootstrap_modes, ['verify'])

    def test_local_prepared_id_retains_normal_reconcile(self):
        f, j = self.prepared()
        f.c.pop('tailnet')
        f.d['networks'].pop('ingress')
        for x in f.apps:
            x['NetworkSettings']['Networks'].pop(NET, None)
        j['legacyUpgrade'] = False
        model = ComposeModel(f)
        with self.assertRaisesRegex(ConfigError, 'Prepared PostgreSQL was incidentally replaced'):
            model.execute(j)
        self.assertEqual(len(model.commands), 1)
        self.assertNotEqual(model.pg['Id'], model.before_id)
        self.assertEqual(model.bootstrap_modes, [])
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
