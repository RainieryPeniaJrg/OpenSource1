"""Reject accidental inclusion of this lab's real credentials in delivery artifacts."""
from pathlib import Path
import base64
from io import BytesIO
import re
import sys
from zipfile import is_zipfile, ZipFile

root = Path(__file__).resolve().parents[1]
environment = root / ".local" / "parte2.env"
secrets = [line.partition("=")[2].encode() for line in environment.read_text().splitlines() if "=" in line]
exposed = []
def contains_secret(payload):
    if any(value in payload for value in secrets if value):
        return True
    stream = BytesIO(payload)
    if is_zipfile(stream):
        with ZipFile(stream) as archive:
            if any(contains_secret(archive.read(name)) for name in archive.namelist() if not name.endswith("/")):
                return True
    for encoded in re.findall(rb"data:application/zip;base64,([A-Za-z0-9+/=]+)", payload):
        if contains_secret(base64.b64decode(encoded)):
            return True
    return False

for item in (root / "docs" / "entregable-parte-2").rglob("*"):
    if item.is_file() and contains_secret(item.read_bytes()):
        exposed.append(str(item.relative_to(root)))
if exposed:
    sys.exit("Credential content detected in delivery files: " + ", ".join(exposed))
print("Delivery audit passed: no private lab credentials in artifacts.")
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
