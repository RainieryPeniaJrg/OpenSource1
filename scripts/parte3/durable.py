"""Content-addressed private copies; references never depend on disposable scratch."""
import hashlib
import os
from pathlib import Path
import shutil


def preserve_artifact(source: Path, directory: Path) -> dict:
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    directory.mkdir(parents=True, mode=0o700, exist_ok=True)
    directory.chmod(0o700)
    target = directory / (digest + source.suffix)
    try:
        fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise ValueError('durable artifact hash mismatch')
    else:
        with os.fdopen(fd, 'wb') as out, source.open('rb') as stream:
            shutil.copyfileobj(stream, out)
            out.flush()
            os.fsync(out.fileno())
    ref = {'original_path': str(source), 'path': str(target), 'sha256': digest}
    if not verify_artifact(ref):
        raise ValueError('durable artifact hash mismatch')
    return ref


def verify_artifact(reference: dict) -> bool:
    target = Path(reference['path'])
    return target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == reference['sha256']
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
