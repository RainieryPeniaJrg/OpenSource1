"""Immutable regression manifests and execution evidence for the Part 3 campaign."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import re
from pathlib import Path
import xml.etree.ElementTree as ET


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def file_manifest(root: Path, paths) -> dict:
    return {str(p): {"sha256": sha256(root / p), "bytes": (root / p).stat().st_size}
            for p in sorted(paths) if (root / p).is_file()}


def freeze_baseline(root: Path) -> dict:
    paths = []
    for base in ("tests", ".github/workflows"):
        for path in (root / base).rglob("*"):
            relative = path.relative_to(root)
            if path.is_file() and not any(part in {"bin", "obj", "node_modules", "__pycache__",
                    "test-results", "playwright-report", "OpenSource1.Parte3Tests", "bootstrap"}
                    for part in relative.parts):
                paths.append(relative)
    paths.extend(p.relative_to(root) for p in (root / "scripts").glob("parte2*.py"))
    return file_manifest(root, paths)


def verify_baseline(root: Path, manifest: dict) -> list[str]:
    return [name for name, expected in manifest.items()
            if not (root / name).is_file() or sha256(root / name) != expected["sha256"]]


def verify_runtime(root: Path, manifest: dict) -> list[str]:
    immutable = {name: value for name, value in manifest.items()
                 if not re.search(r"(?:^|/)logs/api-\d{8}\.log$", name)}
    return verify_baseline(root, immutable)


def read_trx(path: Path) -> list[dict]:
    document = ET.parse(path)
    return [{"id": item.attrib["testId"], "name": item.attrib["testName"],
             "outcome": item.attrib["outcome"]}
            for item in document.iter() if item.tag.rsplit("}", 1)[-1] == "UnitTestResult"]


def read_unittest(output: str) -> list[dict]:
    # Warnings can be written between the verbose test heading and its result.
    # Never credit a warning (or a missing terminal result) as a passing test.
    headers = list(re.finditer(r"^(test\S+) \(([^\n]+)\) \.\.\. (.*)$", output, re.MULTILINE))
    cases = []
    result_pattern = r"(?:ok|FAIL|ERROR|skipped .+|expected failure|unexpected success)"
    for index, header in enumerate(headers):
        name, identity, inline = header.groups()
        if re.fullmatch(result_pattern, inline):
            result = inline
        else:
            end = headers[index + 1].start() if index + 1 < len(headers) else len(output)
            terminal = re.search(r"^(" + result_pattern + r")\s*$", output[header.end():end], re.MULTILINE)
            result = terminal.group(1) if terminal else "Incomplete"
        cases.append({"id": identity, "name": name, "outcome": "Passed" if result == "ok" else result})
    return cases


def partition_discovery(output: str) -> dict[str, list[str]]:
    groups = {}
    # CLI records end at LF. Unicode LS/PS are valid *data* inside an xUnit Theory name.
    for line in output.split("\n"):
        name = line.strip()
        if name.startswith("OpenSource1.SmokeTests."):
            owner = name.split("(", 1)[0].rsplit(".", 1)[0]
            groups.setdefault(owner, []).append(name)
    if not groups:
        raise ValueError("No original classes discovered; refusing an empty baseline")
    return groups


def reconcile_discovery(expected: list[str], observed: list[dict]) -> list[str]:
    def matches(template, name):
        return template == name or ("(" not in template and name.startswith(template + "("))
    errors = [f"not executed: {template}" for template in expected
              if not any(matches(template, case["name"]) for case in observed)]
    errors.extend(f"not discovered: {case['name']}" for case in observed
                  if not any(matches(template, case["name"]) for template in expected))
    identities = Counter((c["id"], c["name"]) for c in observed)
    errors.extend(f"duplicate execution: {identity}" for identity, count in identities.items() if count > 1)
    return errors


def validate_execution(exit_code: int, cases: list[dict], required: list[dict] | None = None) -> list[str]:
    errors = []
    if exit_code:
        errors.append(f"process exited {exit_code}")
    if not cases:
        errors.append("no executed test cases")
    for case in cases:
        if case["outcome"] != "Passed":
            errors.append(f'{case["name"]}: {case["outcome"]}')
    identities = lambda entries: Counter((c["id"], c["name"]) for c in entries)
    duplicate = {identity: count for identity, count in identities(cases).items() if count > 1}
    if duplicate:
        errors.append(f"duplicate executed identities: {duplicate}")
    if required is not None:
        missing = identities(required) - identities(cases)
        if missing:
            errors.append(f"missing original identities: {dict(missing)}")
        extra = identities(cases) - identities(required)
        if extra:
            errors.append(f"unexpected original identities: {dict(extra)}")
    return errors


def write_receipt(directory: Path, label: str, value: dict) -> Path:
    """Exclusive creation: failures and previous successful evidence cannot be overwritten."""
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    target = directory / f"{stamp}-{label}.json"
    with target.open("x", encoding="utf-8") as output:
        json.dump({"recorded_at": stamp, **value}, output, indent=2, ensure_ascii=False)
        output.write("\n")
    return target
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
