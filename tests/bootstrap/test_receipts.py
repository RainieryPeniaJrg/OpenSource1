"""Catch silent changes to frozen tests and false-positive test receipts."""
import os
from pathlib import Path
import tempfile
import unittest
from scripts.parte3.receipts import (freeze_baseline, verify_baseline, read_trx, read_unittest,
                                    validate_execution, partition_discovery, reconcile_discovery)
from scripts.parte3.receipts import file_manifest, verify_runtime


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR"))
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def test_detecta_cambio_de_assert_fixture_runner_y_untracked(self):
        paths = ["tests/OriginalTests/Assert.cs", "tests/OriginalTests/Fixture.cs",
                 "tests/e2e/playwright.config.ts", "tests/e2e/untracked.spec.ts",
                 "tests/e2e/snapshots/page.png"]
        for name in paths:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("original")
        manifest = freeze_baseline(self.root)
        (self.root / "tests/OriginalTests/Assert.cs").write_text("weakened assertion")
        (self.root / "tests/OriginalTests/Fixture.cs").unlink()
        for name in paths[2:]:
            (self.root / name).write_text("modified")
        own = self.root / "tests/OpenSource1.Parte3Tests/New.cs"
        own.parent.mkdir(parents=True)
        own.write_text("new own test")
        self.assertEqual(set(paths), set(verify_baseline(self.root, manifest)))

    def test_nuevo_archivo_no_cambia_baseline_y_conserva_sha_conocido(self):
        target = self.root / "tests/original.cs"
        target.parent.mkdir()
        target.write_bytes(b"abc")
        manifest = freeze_baseline(self.root)
        self.assertIn("tests/original.cs", manifest)
        self.assertEqual("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", manifest["tests/original.cs"]["sha256"])
        (target.parent / "new.cs").write_text("new")
        self.assertEqual([], verify_baseline(self.root, manifest))

    def test_runtime_excluye_solo_log_serilog_mutable_y_sigue_protegiendo_binarios_y_deps(self):
        names = ['bin/logs/api-20261112.log', 'bin/OpenSource1.Api.dll', 'bin/OpenSource1.Api.deps.json']
        for name in names:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('original')
        manifest = file_manifest(self.root, names)
        (self.root / names[0]).write_text('appended runtime log')
        self.assertEqual([], verify_runtime(self.root, manifest))
        (self.root / names[1]).write_text('modified binary')
        (self.root / names[2]).unlink()
        self.assertEqual(set(names[1:]), set(verify_runtime(self.root, manifest)))

    def test_rechaza_rc0_sin_casos_y_suite_incompleta(self):
        cases = [{"id": "a", "name": "Theory(value: 1)", "outcome": "Passed"},
                 {"id": "b", "name": "Theory(value: 2)", "outcome": "Passed"}]
        self.assertTrue(validate_execution(0, []))
        self.assertTrue(validate_execution(0, cases[:1], cases))
        self.assertTrue(validate_execution(1, cases))
        self.assertTrue(validate_execution(0, [dict(cases[0], outcome="NotExecuted")]))
        self.assertEqual([], validate_execution(0, cases, cases))

    def test_trx_conserva_identidades_de_theory_y_resultados(self):
        report = self.root / "tests.trx"
        report.write_text('''<TestRun xmlns="http://microsoft.com/schemas/VisualStudio/TeamTest/2010"><Results>
        <UnitTestResult testId="a" testName="Class.Theory(value: 1)" outcome="Passed" />
        <UnitTestResult testId="b" testName="Class.Theory(value: 2)" outcome="Failed" />
        </Results></TestRun>''')
        self.assertEqual([{"id": "a", "name": "Class.Theory(value: 1)", "outcome": "Passed"},
                          {"id": "b", "name": "Class.Theory(value: 2)", "outcome": "Failed"}], read_trx(report))

    def test_required_identity_comparison_rechaza_extras_y_duplicados_aunque_todos_pasaron(self):
        expected = [{"id": "a", "name": "Ns.C.Fact", "outcome": "Passed"}]
        self.assertTrue(validate_execution(0, expected + expected, expected))
        self.assertTrue(validate_execution(0, expected + [{"id": "b", "name": "Ns.C.Extra", "outcome": "Passed"}], expected))
        self.assertTrue(validate_execution(0, expected + expected))
        self.assertEqual([], validate_execution(0, expected, expected))

    def test_python_runner_no_puede_anunciar_exito_sin_casos(self):
        self.assertEqual([], read_unittest("Ran 0 tests in 0.001s\nOK"))
        cases = read_unittest("test_reject (test_receipts.ReceiptTests.test_reject) ... ok\n")
        self.assertEqual([{"id": "test_receipts.ReceiptTests.test_reject", "name": "test_reject", "outcome": "Passed"}], cases)
        self.assertTrue(validate_execution(0, read_unittest("Ran 0 tests\nOK")))

    def test_unittest_warning_interleaving_keeps_real_outcome_and_never_infers_green(self):
        text = ('test_ok (suite.Case.test_ok) ... /owned/probe.py:4: DeprecationWarning: library warning\n'
                '  dependency_call()\nok\n'
                'test_fail (suite.Case.test_fail) ... warning context\nFAIL\n'
                'test_incomplete (suite.Case.test_incomplete) ... warning but no result\n')
        actual = read_unittest(text)
        self.assertEqual([
            {'id': 'suite.Case.test_ok', 'name': 'test_ok', 'outcome': 'Passed'},
            {'id': 'suite.Case.test_fail', 'name': 'test_fail', 'outcome': 'FAIL'},
            {'id': 'suite.Case.test_incomplete', 'name': 'test_incomplete', 'outcome': 'Incomplete'}], actual)
        self.assertTrue(validate_execution(0, actual))

    def test_particiones_no_confunden_clases_ni_decimales_de_theory(self):
        prefix = "OpenSource1.SmokeTests.Unit."
        output = "noise\n    " + prefix + "FooTests.Theory(value: 1.25)\n    " + prefix + "FooTestsExtra.Fact\n"
        self.assertEqual({prefix + "FooTests": [prefix + "FooTests.Theory(value: 1.25)"],
                          prefix + "FooTestsExtra": [prefix + "FooTestsExtra.Fact"]}, partition_discovery(output))

    def test_discovery_preserva_separadores_unicode_dentro_de_datos_theory(self):
        owner = "OpenSource1.SmokeTests.Core.Common.FormatoNumeroSerieTests"
        first = owner + '.Theory(texto: "FV\u20280001")'
        second = owner + '.Theory(texto: "FV\u20290002")'
        self.assertEqual({owner: [first, second]}, partition_discovery(f"    {first}\n    {second}\n"))

    def test_reconciliacion_rechaza_faltantes_extras_y_duplicados_y_conserva_discovery_diferido(self):
        expected = ["Ns.C.Fact", "Ns.C.Theory(value: 1)", "Ns.C.Deferred"]
        cases = [{"id": "a", "name": "Ns.C.Fact", "outcome": "Passed"},
                 {"id": "b", "name": "Ns.C.Theory(value: 1)", "outcome": "Passed"},
                 {"id": "c", "name": "Ns.C.Deferred(value: object-data)", "outcome": "Passed"}]
        self.assertTrue(reconcile_discovery(expected, cases[:1]))
        self.assertTrue(reconcile_discovery(expected, cases + [dict(cases[0], id="x", name="Ns.C.Extra")]))
        self.assertTrue(reconcile_discovery(expected, cases + cases[:1]))
        self.assertEqual([], reconcile_discovery(expected, cases))


if __name__ == "__main__":
    unittest.main()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
