"""Create private, untracked demo credentials without printing them."""
import os
from pathlib import Path
import secrets

target = Path(__file__).resolve().parents[1] / ".local" / "parte2.env"
target.parent.mkdir(exist_ok=True, mode=0o700)
if target.exists():
    print("Existing private environment preserved:", target)
else:
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as output:
        output.write(f"POSTGRES_PASSWORD={secrets.token_hex(24)}\n")
        output.write(f"JWT_SIGNING_KEY={secrets.token_hex(48)}\n")
        output.write(f"AUTH_SEED_DEFAULT_PASSWORD=Aa1{secrets.token_hex(20)}\n")
    print("Private demo environment created:", target)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
