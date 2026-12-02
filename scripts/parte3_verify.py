"""Serial evidence runner. A task without executable checks fails closed."""
# Installed runtime verification must not import campaign state, Linux fcntl or a host SDK.
import sys
if __name__ == '__main__' and '--installation' in sys.argv:
    from axion import main as installation_main
    sys.exit(installation_main(['verify', *[a for a in sys.argv[1:] if a != '--installation']]))
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time

from parte3.receipts import (file_manifest, read_trx, read_unittest, sha256, validate_execution,
                            verify_baseline, verify_runtime, write_receipt, partition_discovery, reconcile_discovery)
from parte3.durable import preserve_artifact

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".superpowers/sdd/2026-11-12-parte3-implementacion-integral"
RUN = json.loads((WORK / "run.json").read_text())
HISTORICAL_EVIDENCE = ROOT / "docs/entregable-parte-3/evidencias" / RUN["run_id"]
EVIDENCE = ROOT / ".local/parte3/recovery-20261117/receipts"
DURABLE = EVIDENCE.parent / "artifacts"
SCRATCH = Path(os.environ.get("AXION_SCRATCH", ROOT / ".local/parte3"))


def check_originals():
    manifest = json.loads((WORK / "immutable-tests-baseline.json").read_text())
    source_only = "tests/e2e/scripts/parte2-deck-academico.cjs"
    candidate = {k: v for k, v in manifest.items() if k != source_only}
    differences = verify_baseline(ROOT, candidate)
    differences.extend(verify_baseline(Path(RUN["source"]), {source_only: manifest[source_only]}))
    return {"count": len(manifest), "differences": differences,
            "source_only": [source_only], "manifest_sha256": sha256(WORK / "immutable-tests-baseline.json")}


def source_snapshot():
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    untracked = subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard", "-z"], cwd=ROOT).decode().split("\0")
    paths = {p for p in tracked + untracked if p and (p.startswith(("src/", "scripts/", "tests/"))
             or p in {"test.slnx", "init-postgres.sh", ".dockerignore", ".gitignore"}
             or p.startswith(("Dockerfile", "docker-compose", "deploy/parte3/")))}
    value = {"files": file_manifest(ROOT, paths), "missing": sorted(p for p in paths if not (ROOT / p).is_file())}
    content = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    digest = hashlib.sha256(content).hexdigest()
    target = EVIDENCE / f"sources-{digest}.json"
    if not target.exists():
        with target.open("xb") as stream:
            stream.write(content)
    return {"path": str(target), "sha256": digest}


def execute(label, command, env, *, trx=None, required=None, cwd=ROOT):
    stamp = str(time.time_ns())
    output = SCRATCH / f"{label}-{stamp}.log"
    source = source_snapshot() if cwd == ROOT else {"pristine_source_root": str(cwd)}
    with output.open("x") as stream:
        result = subprocess.run(command, cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT)
    cases = read_trx(trx) if trx and trx.exists() else read_unittest(output.read_text())
    errors = validate_execution(result.returncode, cases, required)
    if result.returncode and not errors:
        errors.append(f"process exited {result.returncode}")
    raw_log = preserve_artifact(output, DURABLE)
    retained = [preserve_artifact(trx, DURABLE)] if trx and trx.exists() else []
    receipt = write_receipt(EVIDENCE, label, {"command": command, "cwd": str(cwd),
        "exit_code": result.returncode, "cases": cases, "errors": errors,
        "source_manifest": source,
        "artifacts": retained, "raw_log": raw_log,
        "log": raw_log["path"], "log_sha256": raw_log["sha256"], "original_integrity": check_originals()})
    print(f"{label}: exit={result.returncode}, cases={len(cases)}, errors={len(errors)}, receipt={receipt}", flush=True)
    print("\n".join(output.read_text().splitlines()[-12:]), flush=True)
    return result.returncode or (1 if errors else 0), cases


def original_environment(env):
    docker = shutil.which("docker")
    if not docker:
        raise RuntimeError("Docker CLI unavailable")
    existing = subprocess.run([docker, "ps", "-aq", "--filter", "name=^/opensource1-tests-postgres$"],
                              capture_output=True, text=True, env=env, check=True)
    if existing.stdout.strip():
        raise RuntimeError("Original fixture name already occupied; no process was stopped")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 65432))
    launch = SCRATCH / "bin"
    launch.mkdir(exist_ok=True)
    launcher = launch / "docker"
    # This launcher is a safety adapter, not a replacement test runner.
    launcher.write_text(f'#!/bin/sh\nexec python3 "{ROOT}/scripts/parte3/docker_guard.py" "$@"\n')
    launcher.chmod(0o700)
    env = {**env, "AXION_REAL_DOCKER": docker, "AXION_RUN_ID": RUN["run_id"],
           "AXION_SCRATCH": str(SCRATCH), "PATH": str(launch) + os.pathsep + env["PATH"]}
    return env


def run_original(env, filter_expression=None):
    env = original_environment(env)
    results = SCRATCH / f"original-{time.time_ns()}"
    command = ["dotnet", "test", "tests/OpenSource1.SmokeTests/OpenSource1.SmokeTests.csproj",
               "--disable-build-servers", "-m:1", "-p:UseSharedCompilation=false",
               "--logger", "trx;LogFileName=original.trx", "--results-directory", str(results)]
    if filter_expression:
        command.extend(["--filter", filter_expression])
    required_path = WORK / "original-cases.json"
    required = json.loads(required_path.read_text()) if required_path.exists() and not filter_expression else None
    label = "original-compatibility" if filter_expression else "original-baseline"
    code, cases = execute(label, command, {**env, "DOTNET_GCHeapHardLimit": "0x20000000"},
                          trx=results / "original.trx", required=required)
    if cases and required is None and not filter_expression:
        with required_path.open("x") as stream:
            json.dump(cases, stream, indent=2)
    return code


def verify_preserved_baseline():
    """Read-only revalidation. Resuming must never rerun the successful pristine suite."""
    path = HISTORICAL_EVIDENCE / "20261113T021645220428Z-original-baseline-reconciled.json"
    record = json.loads(path.read_text())
    errors = list(record["errors"])
    if record["status"] != "passed" or record["classes"] != 184:
        errors.append("preserved baseline was not accepted")
    observed = []
    for artifact in record["artifacts"]:
        for field in ["receipt", "trx"]:
            if sha256(Path(artifact[field])) != artifact[field + "_sha256"]:
                errors.append("preserved baseline artifact hash mismatch: " + artifact[field])
        partition = json.loads(Path(artifact["receipt"]).read_text())
        if sha256(Path(partition["log"])) != partition["log_sha256"]:
            errors.append("preserved baseline raw log hash mismatch: " + partition["log"])
        observed.extend(read_trx(Path(artifact["trx"])))
    required = json.loads((WORK / "original-cases.json").read_text())
    errors.extend(validate_execution(0, record["cases"], required))
    errors.extend(validate_execution(0, observed, required))
    errors.extend(check_originals()["differences"])
    receipt = write_receipt(EVIDENCE, "preserved-baseline-verified", {"status": "failed" if errors else "passed",
        "errors": errors, "baseline_receipt": str(path), "baseline_sha256": sha256(path),
        "cases": len(record["cases"]), "scope": "read-only retained pristine proof; no test rerun"})
    print(f"Preserved baseline: cases={len(record['cases'])}, errors={len(errors)}, receipt={receipt}", flush=True)
    return 1 if errors else 0


def run_candidate_originals(env, owners=None):
    """Rebuild current candidate, then execute exact original identities per class, serially."""
    env = {**original_environment(env), "DOTNET_GCHeapHardLimit": "0x20000000"}
    required = json.loads((WORK / "original-cases.json").read_text())
    all_owners = sorted({c["name"].split("(", 1)[0].rsplit(".", 1)[0] for c in required})
    if len(all_owners) != 184:
        raise RuntimeError("Preserved original owner grouping differs from 184 classes")
    owners = sorted(owners or all_owners)
    if not set(owners).issubset(all_owners):
        raise RuntimeError("Candidate requested an unknown original class")
    build = ["dotnet", "build", "tests/OpenSource1.SmokeTests/OpenSource1.SmokeTests.csproj",
             "--disable-build-servers", "-m:1", "-p:UseSharedCompilation=false"]
    manifest = source_snapshot()
    log = SCRATCH / f"candidate-original-build-{time.time_ns()}.log"
    with log.open("x") as stream:
        result = subprocess.run(build, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT)
    build_receipt = write_receipt(EVIDENCE, "candidate-original-build", {"command": build, "exit_code": result.returncode,
        "source_manifest": manifest, "log": str(log), "log_sha256": sha256(log), "scope": "build only; no test cases inferred"})
    print(f"Candidate original build: exit={result.returncode}, receipt={build_receipt}", flush=True)
    if result.returncode:
        print("\n".join(log.read_text().splitlines()[-12:]), flush=True)
        return result.returncode
    assembly = ROOT / "tests/OpenSource1.SmokeTests/bin/Debug/net10.0/OpenSource1.SmokeTests.dll"
    all_cases = []
    errors = []
    expected = [c for c in required if any(c["name"].startswith(owner + ".") for owner in owners)]
    for index, owner in enumerate(owners, 1):
        results = SCRATCH / f"candidate-original-{index}-{time.time_ns()}"
        names = [c for c in required if c["name"].startswith(owner + ".")]
        command = ["dotnet", "vstest", str(assembly), f"/TestCaseFilter:FullyQualifiedName~{owner}.",
            "/Logger:trx;LogFileName=candidate.trx", f"/ResultsDirectory:{results}"]
        code, cases = execute(f"candidate-original-{index}", command, env, trx=results / "candidate.trx", required=names)
        if code:
            errors.append({"class": owner, "exit_code": code})
        all_cases.extend(cases)
    errors.extend(validate_execution(0, all_cases, expected))
    receipt = write_receipt(EVIDENCE, "candidate-original-summary", {"status": "failed" if errors else "passed",
        "classes": owners, "cases": all_cases, "errors": errors, "assembly_sha256": sha256(assembly),
        "source_manifest": manifest, "build_receipt": str(build_receipt), "original_integrity": check_originals(),
        "scope": "full candidate original regression" if len(owners) == 184 else "focused candidate original regression; not full suite"})
    print(f"Candidate original summary: classes={len(owners)}, cases={len(all_cases)}, errors={len(errors)}, receipt={receipt}", flush=True)
    return 1 if errors else 0


def run_pristine_partitions(env):
    """Run every discovered original class from the preserved pre-change runtime, serially."""
    env = {**original_environment(env), "DOTNET_GCHeapHardLimit": "0x20000000"}
    snapshot = SCRATCH / "baseline-f82ae237"
    provenance = sorted(HISTORICAL_EVIDENCE.glob("*-original-runtime-snapshot.json"))
    if not provenance:
        raise RuntimeError("Pristine runtime provenance missing; refusing to substitute the candidate")
    record = json.loads(provenance[-1].read_text())
    if str(snapshot) != record["snapshot"] or verify_runtime(snapshot, record["runtime_files"]):
        raise RuntimeError("Pristine runtime hash mismatch")
    frozen = json.loads((WORK / "immutable-tests-baseline.json").read_text())
    frozen.pop("tests/e2e/scripts/parte2-deck-academico.cjs")
    if verify_baseline(snapshot, frozen):
        raise RuntimeError("Pristine source test hash mismatch")
    assembly = snapshot / "tests/OpenSource1.SmokeTests/bin/Debug/net10.0/OpenSource1.SmokeTests.dll"
    command = ["dotnet", "vstest", str(assembly), "/ListTests"]
    discovery_log = SCRATCH / f"original-discovery-{time.time_ns()}.log"
    with discovery_log.open("x") as stream:
        result = subprocess.run(command, cwd=snapshot, env=env, stdout=stream, stderr=subprocess.STDOUT)
    if result.returncode:
        write_receipt(EVIDENCE, "original-discovery-failed", {"command": command, "exit_code": result.returncode,
            "log": str(discovery_log), "log_sha256": sha256(discovery_log)})
        raise RuntimeError("Original discovery failed; inspect its receipt")
    groups = partition_discovery(discovery_log.read_text())
    write_receipt(EVIDENCE, "original-discovery", {"command": command, "exit_code": 0,
        "classes": groups, "log": str(discovery_log), "log_sha256": sha256(discovery_log),
        "assembly_sha256": sha256(assembly), "scope": "discovery only, not a passing suite"})
    all_cases = []
    errors = []
    for index, (owner, expected) in enumerate(sorted(groups.items()), 1):
        results = SCRATCH / f"original-partition-{index}-{time.time_ns()}"
        command = ["dotnet", "vstest", str(assembly), f"/TestCaseFilter:FullyQualifiedName~{owner}.",
                   "/Logger:trx;LogFileName=partition.trx", f"/ResultsDirectory:{results}"]
        code, cases = execute(f"original-partition-{index}", command, env,
                              trx=results / "partition.trx", cwd=snapshot)
        differences = reconcile_discovery(expected, cases)
        if code or differences:
            errors.append({"class": owner, "exit_code": code, "differences": differences})
        all_cases.extend(cases)
        print(f"Original partition {index}/{len(groups)}: {owner}, cases={len(cases)}, exit={code}", flush=True)
    errors.extend(reconcile_discovery([n for names in groups.values() for n in names], all_cases))
    required_path = WORK / "original-cases.json"
    required = json.loads(required_path.read_text()) if required_path.exists() else None
    validation = validate_execution(0, all_cases, required)
    errors.extend(validation)
    receipt = write_receipt(EVIDENCE, "original-partitions-summary", {"classes": len(groups), "cases": all_cases,
        "errors": errors, "status": "failed" if errors else "passed", "original_integrity": check_originals(),
        "scope": "pristine f82ae237 original runtime and source; not candidate regression"})
    if not errors and required is None:
        with required_path.open("x") as stream:
            json.dump(all_cases, stream, indent=2)
    print(f"Original partition summary: cases={len(all_cases)}, errors={len(errors)}, receipt={receipt}", flush=True)
    return 1 if errors else 0


def main():
    os.umask(0o077)
    EVIDENCE.mkdir(parents=True, mode=0o700, exist_ok=True)
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--task", choices=[f"T{i:02}" for i in range(19)])
    group.add_argument("--suite", choices=["baseline", "candidate", "focused", "all"])
    args = parser.parse_args()
    SCRATCH.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "TMPDIR": str(SCRATCH), "DOTNET_CLI_HOME": str(SCRATCH / "dotnet-home"),
           "DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_PROCESSOR_COUNT": "2",
           "MSBUILDDISABLENODEREUSE": "1", "NUGET_HTTP_CACHE_PATH": str(SCRATCH / "nuget-http")}
    env["NUGET_PACKAGES"] = str(SCRATCH / "packages")
    if args.suite == "all":
        # Global owns campaign.lock, children own serial.lock. Never hold the
        # child lock while launching T14/T15/UI, and never call pristine/T16.
        from parte3_global import run as run_global
        return run_global(env)
    if args.task == "T16":
        # T16's serial children acquire the standard batch lock themselves.
        from parte3_integral import main as integral_main
        return integral_main()
    with (SCRATCH / "serial.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        integrity = check_originals()
        if integrity["differences"]:
            raise RuntimeError(f"Frozen original integrity failure: {integrity['differences']}")
        if args.suite == "baseline":
            return verify_preserved_baseline()
        if args.suite == "candidate":
            return run_candidate_originals(env)
        if args.task == "T01" or args.suite == "focused":
            code, _ = execute("T01-harness", ["python3", "-m", "unittest", "discover", "-s",
                                            "tests/bootstrap", "-p", "test_*.py", "-v"], env)
            return code
        if args.task == "T02":
            results = SCRATCH / f"T02-{time.time_ns()}"
            code, _ = execute("T02-bootstrap", ["dotnet", "test",
                "tests/OpenSource1.Parte3Tests/OpenSource1.Parte3Tests.csproj",
                "--disable-build-servers", "-m:1", "-p:UseSharedCompilation=false",
                "--filter", "FullyQualifiedName~OpenSource1.Parte3Tests.Bootstrap.",
                "--logger", "trx;LogFileName=bootstrap.trx", "--results-directory", str(results)],
                {**env, "DOTNET_GCHeapHardLimit": "0x20000000"}, trx=results / "bootstrap.trx")
            if code:
                return code
            return run_original(env, "FullyQualifiedName~OpenSource1.SmokeTests.Infrastructure.CredencialesArranqueTests.|FullyQualifiedName~OpenSource1.SmokeTests.Infrastructure.DatabaseMigrationExecutorTests.")
        if args.task == "T03":
            results = SCRATCH / f"T03-{time.time_ns()}"
            code, _ = execute("T03-seed", ["dotnet", "test",
                "tests/OpenSource1.Parte3Tests/OpenSource1.Parte3Tests.csproj",
                "--disable-build-servers", "-m:1", "-p:UseSharedCompilation=false",
                "--filter", "FullyQualifiedName~OpenSource1.Parte3Tests.Seeding.",
                "--logger", "trx;LogFileName=seed.trx", "--results-directory", str(results)],
                {**env, "DOTNET_GCHeapHardLimit": "0x20000000"}, trx=results / "seed.trx")
            if code:
                return code
            code, _ = execute("T03-seed-cli", ["python3", "-m", "unittest", "discover", "-s",
                "tests/bootstrap/install", "-p", "test_seed_install.py", "-v"],
                {**env, "DOTNET_GCHeapHardLimit": "0x20000000", "AXION_RUN_ID": RUN["run_id"]})
            return code
        if args.task == "T04":
            results = SCRATCH / f"T04-{time.time_ns()}"
            code, _ = execute("T04-integration", ["dotnet", "test",
                "tests/OpenSource1.Parte3Tests/OpenSource1.Parte3Tests.csproj",
                "--disable-build-servers", "-m:1", "-p:UseSharedCompilation=false",
                "--filter", "FullyQualifiedName~OpenSource1.Parte3Tests.Integration.",
                "--logger", "trx;LogFileName=integration.trx", "--results-directory", str(results)],
                {**env, "DOTNET_GCHeapHardLimit": "0x20000000"}, trx=results / "integration.trx")
            if code:
                return code
            return run_original(env, "FullyQualifiedName~OpenSource1.SmokeTests.Infrastructure.AddFacturasVentaYLibroClientesMigrationTests.|FullyQualifiedName~OpenSource1.SmokeTests.Infrastructure.RedesPosteoFacturasVentaMigrationTests.")
        if args.task == "T05":
            results = SCRATCH / f"T05-{time.time_ns()}"
            code, _ = execute("T05-posteo", ["dotnet", "test",
                "tests/OpenSource1.Parte3Tests/OpenSource1.Parte3Tests.csproj",
                "--disable-build-servers", "-m:1", "-p:UseSharedCompilation=false",
                "--filter", "FullyQualifiedName~OpenSource1.Parte3Tests.Ventas.",
                "--logger", "trx;LogFileName=posteo.trx", "--results-directory", str(results)],
                {**env, "DOTNET_GCHeapHardLimit": "0x20000000"}, trx=results / "posteo.trx")
            if code:
                return code
            return run_candidate_originals(env, [
                "OpenSource1.SmokeTests.Features.FacturasVenta.PostearFacturaVentaTests",
                "OpenSource1.SmokeTests.Features.NotasCreditoVenta.PostearNotaCreditoVentaTests",
                "OpenSource1.SmokeTests.Features.Cobros.CobrosTests",
                "OpenSource1.SmokeTests.Api.FacturasVentaPosteoApiTests",
                "OpenSource1.SmokeTests.Services.PosteoCostoInventarioTests",
                "OpenSource1.SmokeTests.Features.DiariosInventario.PostearLoteDiarioTests"])
        if args.task == "T06":
            failed = 0
            for owner in ["Parte3RoutesTests", "VentaApiTests", "VentaConcurrencyTests", "Parte3OpenApiTests"]:
                results = SCRATCH / f"T06-{owner}-{time.time_ns()}"
                code, cases = execute("T06-" + owner, ["dotnet", "test",
                    "tests/OpenSource1.Parte3Tests/OpenSource1.Parte3Tests.csproj",
                    "--disable-build-servers", "-m:1", "-p:UseSharedCompilation=false",
                    "--filter", f"FullyQualifiedName~OpenSource1.Parte3Tests.Api.{owner}.",
                    "--logger", "trx;LogFileName=api.trx", "--results-directory", str(results)],
                    {**env, "DOTNET_GCHeapHardLimit": "0x20000000"}, trx=results / "api.trx")
                failed = failed or code
                if code and not cases:
                    return code  # A shared build failure cannot execute any remaining class.
            return failed
        if args.task == "T07":
            results = SCRATCH / f"T07-{time.time_ns()}"
            code, _ = execute("T07-messaging", ["dotnet", "test",
                "tests/OpenSource1.Parte3Tests/OpenSource1.Parte3Tests.csproj",
                "--disable-build-servers", "-m:1", "-p:UseSharedCompilation=false",
                "--filter", "FullyQualifiedName~OpenSource1.Parte3Tests.Messaging.",
                "--logger", "trx;LogFileName=messaging.trx", "--results-directory", str(results)],
                {**env, "DOTNET_GCHeapHardLimit": "0x20000000"}, trx=results / "messaging.trx")
            return code
        if args.task == "T08":
            results = SCRATCH / f"T08-{time.time_ns()}"
            code, _ = execute("T08-consumption", ["dotnet", "test",
                "tests/OpenSource1.Parte3Tests/OpenSource1.Parte3Tests.csproj",
                "--disable-build-servers", "-m:1", "-p:UseSharedCompilation=false",
                "--filter", "FullyQualifiedName~OpenSource1.Parte3Tests.Consumption.",
                "--logger", "trx;LogFileName=consumption.trx", "--results-directory", str(results)],
                {**env, "DOTNET_GCHeapHardLimit": "0x20000000"}, trx=results / "consumption.trx")
            return code
        if args.task == "T09":
            results = SCRATCH / f"T09-{time.time_ns()}"
            code, _ = execute("T09-operations", ["dotnet", "test",
                "tests/OpenSource1.Parte3Tests/OpenSource1.Parte3Tests.csproj",
                "--disable-build-servers", "-m:1", "-p:UseSharedCompilation=false",
                "--filter", "FullyQualifiedName~OpenSource1.Parte3Tests.Operations.",
                "--logger", "trx;LogFileName=operations.trx", "--results-directory", str(results)],
                {**env, "DOTNET_GCHeapHardLimit": "0x20000000"}, trx=results / "operations.trx")
            return code
        if args.task == "T10":
            results = SCRATCH / f"T10-{time.time_ns()}"
            code, _ = execute("T10-assets", ["dotnet", "test",
                "tests/OpenSource1.Parte3Tests/OpenSource1.Parte3Tests.csproj",
                "--disable-build-servers", "-m:1", "-p:UseSharedCompilation=false",
                "--filter", "FullyQualifiedName~OpenSource1.Parte3Tests.Frontend.LocalAssetsTests.",
                "--logger", "trx;LogFileName=assets.trx", "--results-directory", str(results)],
                {**env, "DOTNET_GCHeapHardLimit": "0x20000000"}, trx=results / "assets.trx")
            if code:
                return code
            from parte3_ui_verify import run as run_ui
            return run_ui("T10", env)
        if args.task == "T11":
            from parte3_ui_verify import run as run_ui
            return run_ui("T11", env)
        if args.task == "T13":
            results = SCRATCH / f"T13-{time.time_ns()}"
            code, _ = execute("T13-business-views", ["dotnet", "test",
                "tests/OpenSource1.Parte3Tests/OpenSource1.Parte3Tests.csproj",
                "--disable-build-servers", "-m:1", "-p:UseSharedCompilation=false",
                "--filter", "FullyQualifiedName~OpenSource1.Parte3Tests.Frontend.BusinessViewsTests.",
                "--logger", "trx;LogFileName=business.trx", "--results-directory", str(results)],
                {**env, "DOTNET_GCHeapHardLimit": "0x20000000"}, trx=results / "business.trx")
            if code:
                return code
            from parte3_ui_verify import run as run_ui
            return run_ui("T13", env)
        if args.task == "T12":
            results = SCRATCH / f"T12-{time.time_ns()}"
            code, _ = execute("T12-ui-source-contracts", ["dotnet", "test",
                "tests/OpenSource1.Parte3Tests/OpenSource1.Parte3Tests.csproj",
                "--disable-build-servers", "-m:1", "-p:UseSharedCompilation=false",
                "--filter", "FullyQualifiedName~OpenSource1.Parte3Tests.Frontend.UiContractsTests.",
                "--logger", "trx;LogFileName=ui-contracts.trx", "--results-directory", str(results)],
                {**env, "DOTNET_GCHeapHardLimit": "0x20000000"}, trx=results / "ui-contracts.trx")
            if code:
                return code
            from parte3_ui_verify import run as run_ui
            return run_ui("T12", env)
        if args.task == 'T17':
            code, _ = execute('T17-documents', ['python3', '-m', 'unittest', 'discover', '-s',
                'tests/bootstrap', '-p', 'test_documents.py', '-v'], env)
            if code:
                return code
            # Audit is a fail-closed artifact command, not invented unittest cases.
            log = EVIDENCE.parent / 'docs' / ('registered-audit-' + str(time.time_ns()) + '.log')
            with log.open('xb') as stream:
                result = subprocess.run(['python3', 'scripts/parte3_evidence_audit.py', '--private'],
                    cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT)
            raw = preserve_artifact(log, DURABLE)
            write_receipt(EVIDENCE, 'T17-private-audit', {'exit_code': result.returncode,
                'raw_log': raw, 'scope': 'Private values + nested ZIP/Office/PDF + links/evidence; not test cases'})
            print('T17 private artifact audit exit=' + str(result.returncode), flush=True)
            return result.returncode
        if args.task in ('T14','T15'):
            from parte3_runtime_campaign import run as run_runtime
            return run_runtime(args.task,env)
        write_receipt(EVIDENCE, args.task or args.suite,
                      {"status": "incomplete", "reason": "Task checks not yet registered; no success inferred"})
        return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, OSError, subprocess.CalledProcessError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
