"""Safety adapter for the immutable original fixture; never changes test semantics.

Invoke through a private PATH launcher, with AXION_REAL_DOCKER and AXION_RUN_ID.
The fixture's fixed name is guarded by labels; all resources are bounded.
"""
import json
import os
from pathlib import Path
import subprocess
import sys


def main(arguments: list[str]) -> int:
    docker = os.environ["AXION_REAL_DOCKER"]
    run = os.environ["AXION_RUN_ID"]
    name = "opensource1-tests-postgres"
    owner = {"axion-parte3": "true", "axion-parte3.run": run}
    if not arguments or arguments[0] not in {"run", "rm", "exec"} or name not in arguments:
        raise RuntimeError("Original fixture Docker operation outside its authorized scope")
    found = subprocess.run([docker, "container", "inspect", "--format", "{{json .Config.Labels}}", name],
                           text=True, capture_output=True)
    if found.returncode == 0:
        labels = json.loads(found.stdout) or {}
        if any(labels.get(key) != value for key, value in owner.items()):
            raise RuntimeError("Fixed fixture container belongs to another execution; refusing")
    elif arguments[0] == "rm":
        return 0
    if arguments[0] == "run":
        if found.returncode == 0:
            raise RuntimeError("Fixture container already exists")
        arguments[1:1] = ["--memory", "384m", "--memory-swap", "512m", "--cpus", "1",
                          "--pids-limit", "128", "--label", "axion-parte3=true",
                          "--tmpfs", "/var/lib/postgresql/data:rw,size=192m",
                          "--label", f"axion-parte3.run={run}"]
        arguments = ["127.0.0.1:65432:5432" if arg == "65432:5432" else arg for arg in arguments]
        # The frozen fixture uses a public synthetic password. Avoid forwarding it to Docker argv.
        for index, arg in enumerate(arguments):
            if arg.startswith("POSTGRES_PASSWORD=") and arguments[index - 1] == "-e":
                private = Path(os.environ["AXION_SCRATCH"]) / "original-postgres.env"
                descriptor = os.open(private, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(descriptor, "w") as output:
                    output.write(arg + "\n")
                arguments[index - 1:index + 1] = ["--env-file", str(private)]
                break
    return subprocess.run([docker, *arguments]).returncode


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (RuntimeError, KeyError):
        sys.exit("Docker fixture guard refused an unowned or unconfigured operation")
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
