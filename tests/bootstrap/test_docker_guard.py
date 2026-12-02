"""Run the immutable-fixture safety adapter against a controlled Docker boundary."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class DockerGuardTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR"))
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.docker = self.root / "docker"
        self.docker.write_text('''#!/usr/bin/env python3
import json,os,sys
from pathlib import Path
if sys.argv[1:3] == ['container','inspect']:
    labels = os.environ.get('TEST_LABELS')
    if not labels: sys.exit(1)
    print(labels);sys.exit(0)
Path(os.environ['TEST_ARGS']).write_text(json.dumps(sys.argv[1:]))
''')
        self.docker.chmod(0o700)
        self.env = {**os.environ, "AXION_REAL_DOCKER": str(self.docker),
                    "AXION_RUN_ID": "test-run", "AXION_SCRATCH": str(self.root),
                    "TEST_ARGS": str(self.root / "args.json")}
        self.env.pop("TEST_LABELS", None)

    def run_guard(self, *arguments):
        return subprocess.run(["python3", str(ROOT / "scripts/parte3/docker_guard.py"), *arguments],
                              env=self.env, capture_output=True, text=True)

    def test_refuses_deleting_or_executing_on_foreign_fixture(self):
        self.env["TEST_LABELS"] = '{"other-project":"true"}'
        for command in [("rm", "-f", "opensource1-tests-postgres"),
                        ("exec", "opensource1-tests-postgres", "psql")]:
            self.assertNotEqual(0, self.run_guard(*command).returncode)
            self.assertFalse((self.root / "args.json").exists())

    def test_owned_fixture_cleanup_runs_real_docker_operation(self):
        self.env["TEST_LABELS"] = '{"axion-parte3":"true","axion-parte3.run":"test-run"}'
        self.assertEqual(0, self.run_guard("rm", "-f", "opensource1-tests-postgres").returncode)
        self.assertEqual(["rm", "-f", "opensource1-tests-postgres"], json.loads((self.root / "args.json").read_text()))

    def test_run_scopes_port_budget_labels_and_keeps_password_out_of_docker_argv(self):
        result = self.run_guard("run", "-d", "--name", "opensource1-tests-postgres", "-e",
                                "POSTGRES_PASSWORD=synthetic-canary", "-p", "65432:5432", "postgres:17-alpine")
        self.assertEqual(0, result.returncode, result.stderr)
        arguments = json.loads((self.root / "args.json").read_text())
        self.assertIn("127.0.0.1:65432:5432", arguments)
        self.assertIn("384m", arguments)
        self.assertIn("axion-parte3.run=test-run", arguments)
        self.assertIn("--tmpfs", arguments)
        self.assertIn("/var/lib/postgresql/data:rw,size=192m", arguments)
        self.assertNotIn("POSTGRES_PASSWORD=synthetic-canary", arguments)
        private = self.root / "original-postgres.env"
        self.assertEqual("POSTGRES_PASSWORD=synthetic-canary\n", private.read_text())
        self.assertEqual(0o600, private.stat().st_mode & 0o777)


if __name__ == "__main__":
    unittest.main()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
