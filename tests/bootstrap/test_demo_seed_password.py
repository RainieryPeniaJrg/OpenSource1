"""The demo exception is explicit, profile-scoped and never an infra-secret policy."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from parte3.config import ConfigError, validate


class DemoSeedPasswordTests(unittest.TestCase):
    def sample(self):
        return dict(schema=1, instance='demo-policy', profile='demo', source='build',
                    web_port=18320, api_port=18321, subnet='10.249.1.0/24',
                    secrets={key: 'Synthetic-Strong-Password9!LongEnough32' for key in
                             ('database', 'api', 'relay', 'consumer', 'seed', 'jwt', 'rabbit', 'cookie')})

    def test_explicit_demo_opt_in_accepts_identity_compatible_test_password(self):
        config = self.sample()
        config['allowDemoTestPassword'] = True
        config['secrets']['seed'] = 'DemoTest9'
        try:
            result = validate(config)
        except ConfigError:
            self.fail('Explicit DEMO opt-in rejected an Identity-compatible test password')
        self.assertEqual(config, result)

    def test_exception_rejected_outside_demo_even_with_strong_seed(self):
        config = self.sample()
        config.update(profile='base', allowDemoTestPassword=True)
        with self.assertRaises(ConfigError):
            validate(config)

    def test_opt_in_requires_boolean_not_truthy_data(self):
        for value in ('true', 'false', 1, None, {}, []):
            config = self.sample()
            config['allowDemoTestPassword'] = value
            with self.subTest(kind=type(value).__name__), self.assertRaises(ConfigError):
                validate(config)

    def test_default_and_other_secret_policies_stay_strong(self):
        for key in self.sample()['secrets']:
            config = self.sample()
            config['secrets'][key] = 'DemoTest9'
            if key != 'seed':
                config['allowDemoTestPassword'] = True
            with self.subTest(key=key), self.assertRaises(ConfigError):
                validate(config)

    def test_demo_exception_still_obeys_identity_and_transport_limits(self):
        for value in ('weak', 'Short9A', 'ALLUPPER9', 'alllower9', 'NoNumberHere',
                      'DemoTest9\n', 'DemoTest9;Host=x', 'Aa9' + 'x' * 98):
            config = self.sample()
            config['allowDemoTestPassword'] = True
            config['secrets']['seed'] = value
            with self.subTest(partition=len(value)), self.assertRaises(ConfigError):
                validate(config)


class DemoSeedCliTests(unittest.TestCase):
    def invoke(self, directory, options, existing=False):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        import axion
        from parte3.config import create
        data = Path(directory) / 'data'
        if existing:
            create(data, 'policy-lab', 'demo', 'build', 18320, 18321, '10.249.1.0/24')
        captured = []
        output = StringIO()
        with patch.object(axion.runtime, 'preflight'), patch.object(axion.runtime, 'choose_subnet', return_value='10.249.1.0/24'), \
             patch.object(axion.runtime, 'up', side_effect=lambda c, *a: captured.append(c) or {'status': 'unit-boundary'}), \
             redirect_stdout(output), redirect_stderr(output):
            code = axion.main(['up', '--instance', 'policy-lab', '--data-dir', str(data), *options])
        return code, captured, output.getvalue(), data

    def test_fresh_cli_requires_both_flags_and_applies_literal_only_to_seed(self):
        with tempfile.TemporaryDirectory() as directory:
            secret = Path(directory) / 'input'
            secret.write_text('DemoTest9'); secret.chmod(0o600)
            code, calls, output, data = self.invoke(directory, ['--profile', 'demo', '--allow-demo-test-password', '--demo-test-password-file', str(secret)])
            self.assertEqual(0, code)
            self.assertEqual(1, len(calls))
            config = calls[0]
            self.assertTrue(config['secrets']['seed'] == secret.read_text(), 'Literal input not used by seed')
            self.assertIs(config.get('allowDemoTestPassword'), True)
            self.assertTrue(all(len(value) >= 20 and value != secret.read_text() for key, value in config['secrets'].items() if key != 'seed'))
            self.assertNotIn(secret.read_text(), output)
            self.assertEqual(0o600, (data / 'policy-lab/instance.json').stat().st_mode & 0o777)

    def test_missing_permission_wrong_profile_or_existing_instance_refused_before_effects(self):
        for partition in ('permission', 'file', 'base', 'existing'):
            with self.subTest(partition=partition), tempfile.TemporaryDirectory() as directory:
                secret = Path(directory) / 'input'; secret.write_text('DemoTest9'); secret.chmod(0o600)
                options = ['--profile', 'base' if partition == 'base' else 'demo']
                if partition != 'permission': options.append('--allow-demo-test-password')
                if partition != 'file': options.extend(['--demo-test-password-file', str(secret)])
                code, calls, output, data = self.invoke(directory, options, existing=partition == 'existing')
                self.assertEqual(2, code)
                self.assertEqual([], calls)
                self.assertEqual(partition == 'existing', (data / 'policy-lab/instance.json').exists())
                self.assertNotIn(secret.read_text(), output)

    def test_nonregular_private_input_is_rejected_without_waiting_for_a_writer(self):
        with tempfile.TemporaryDirectory() as directory:
            fifo = Path(directory) / 'input'; os.mkfifo(fifo, 0o600)
            command = [sys.executable, '-c',
                "import sys;sys.path.insert(0,sys.argv[1]);from parte3.config import read_demo_test_password,ConfigError;"
                "\ntry: read_demo_test_password(sys.argv[2])\nexcept ConfigError: raise SystemExit(2)",
                str(ROOT / 'scripts'), str(fifo)]
            try:
                result = subprocess.run(command, capture_output=True, timeout=2)
            except subprocess.TimeoutExpired:
                self.fail('Nonregular input blocked before the regular-file guard')
            self.assertEqual(2, result.returncode)

    def test_private_input_invalid_or_symlink_is_rejected_without_configuration(self):
        for partition in ('permissions', 'directory', 'symlink', 'newline', 'invalid'):
            with self.subTest(partition=partition), tempfile.TemporaryDirectory() as directory:
                private = Path(directory) / 'private'; private.mkdir(mode=0o700)
                secret = private / 'input'
                secret.write_text('DemoTest9\n' if partition == 'newline' else 'weak' if partition == 'invalid' else 'DemoTest9')
                secret.chmod(0o644 if partition == 'permissions' else 0o600)
                if partition == 'directory': private.chmod(0o755)
                if partition == 'symlink':
                    linked = private / 'linked'; linked.symlink_to(secret); secret = linked
                code, calls, output, data = self.invoke(directory, ['--profile', 'demo', '--allow-demo-test-password', '--demo-test-password-file', str(secret)])
                self.assertEqual(2, code); self.assertEqual([], calls)
                self.assertFalse((data / 'policy-lab/instance.json').exists())
                self.assertNotIn('DemoTest9', output)


if __name__ == '__main__':
    unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
