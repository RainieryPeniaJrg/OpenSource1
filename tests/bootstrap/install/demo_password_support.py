"""Private opt-in acceptance helpers; no credential values in results/errors."""
import base64
import hashlib
import hmac
import http.client
import json
from pathlib import Path
import re
import ssl
import struct
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from parte3 import runtime
from parte3.config import ConfigError
from parte3.tailnet import request


def require(value, message):
    if not value:
        raise ConfigError(message)


def whitelist():
    source = ROOT / 'src/OpenSource1.Infrastructure/Identity/IdentitySeedHostedService.cs'
    roles = dict(re.findall(r'public const string (\w+) = "([^"]+)";',
                           (ROOT / 'src/OpenSource1.Application/Security/ApplicationRoles.cs').read_text()))
    pattern = r'await EnsureUserAsync\(userManager,\s*"([^"]+)",\s*"([^"]+)",\s*"([^"]+)",\s*ApplicationRoles\.(\w+),\s*seedOptions\.Value\.DefaultPassword([^;]*?)\);'
    result = [dict(user=user, email=email, name=name, role=roles[role], active=not bool(re.search(r'isActive\s*:\s*false', tail)))
              for user, email, name, role, tail in re.findall(pattern, source.read_text(), re.S)]
    require(len(result) == 10 and len({u['user'] for u in result}) == 10, 'Inspect changed seed whitelist')
    return result


def matches(encoded, password):
    raw = base64.b64decode(encoded, validate=True)
    require(raw[0] == 1 and len(raw) >= 29, 'Unsupported Identity password record')
    prf, iterations, length = struct.unpack('>III', raw[1:13])
    require(prf in (0, 1, 2) and 1 <= iterations <= 2000000 and 8 <= length <= 64, 'Unsupported Identity parameters')
    salt, expected = raw[13:13 + length], raw[13 + length:]
    require(16 <= len(expected) <= 128, 'Invalid Identity record length')
    digest = hashlib.pbkdf2_hmac({0: 'sha1', 1: 'sha256', 2: 'sha512'}[prf], password.encode(), salt, iterations, len(expected))
    return hmac.compare_digest(digest, expected)


def users(config, data):
    return [json.loads(line) for line in runtime.sql(config, data, 'axion_identity',
            'SELECT row_to_json(u)::text FROM "AspNetUsers" u ORDER BY "Id" COLLATE "C";').splitlines()]


def api(config, route, payload=None, token=None, tls=None):
    tail = config.get('tailnet')
    url = ('https://' + tail['fqdn'] + ':8443') if tail else 'http://127.0.0.1:' + str(config['api_port'])
    if tls:
        conn = http.client.HTTPSConnection('localhost', tls['port'], context=ssl.create_default_context(cafile=str(tls['ca'])), timeout=30)
        try:
            headers = {'Content-Type': 'application/json'}
            if token: headers['Authorization'] = 'Bearer ' + token
            conn.request('POST' if payload is not None else 'GET', route, None if payload is None else json.dumps(payload).encode(), headers)
            response = conn.getresponse(); body = response.read()
            status = response.status
        finally:
            conn.close()
    else:
        response = request(url + route, tail, None if payload is None else json.dumps(payload).encode(), token=token,
                           host=None if tail else 'api:8080', details=True)
        status, body = response['status'], response['body']
    try: parsed = json.loads(body) if body else None
    except ValueError: parsed = None
    return status, parsed


def login(config, user, password, tls=None):
    code, body = api(config, '/api/auth/login', {'userNameOrEmail': user, 'password': password}, tls=tls)
    token = (body.get('accessToken') or body.get('token')) if isinstance(body, dict) else None
    return code, token


def inventory(config, data, password, tls=None):
    rows = users(config, data)
    code, token = login(config, 'admin', password, tls)
    require(code == 200 and token, 'Admin inventory login failed')
    code, metadata = api(config, '/api/users', token=token, tls=tls)
    require(code == 200 and isinstance(metadata, list), 'Inventory unavailable')
    managed = []
    for seed in whitelist():
        found = [r for r in rows if r['UserName'] == seed['user'] and r['Email'] == seed['email']]
        require(len(found) == 1, 'Missing or ambiguous demo identity')
        row = found[0]
        info = next((u for u in metadata if u['id'] == row['Id']), None)
        require(info and info['fullName'] == seed['name'] and info['isActive'] == seed['active']
                and info['roles'] == [seed['role']], 'Demo metadata mismatch; no adoption')
        managed.append({**seed, 'id': row['Id']})
    return rows, metadata, managed


def verify_all(config, data, password, tls=None):
    rows, metadata, managed = inventory(config, data, password, tls)
    summary = []
    for item in managed:
        row = next(r for r in rows if r['Id'] == item['id'])
        valid = matches(row['PasswordHash'], password)
        require(valid, 'Stored seed password did not verify')
        status, token = login(config, item['user'], password, tls)
        require((status == 200 and token) if item['active'] else (status == 401 and not token), 'Active/inactive login invariant failed')
        summary.append({**item, 'passwordVerified': valid, 'loginStatus': status})
    return summary


def snapshot(config, data):
    result = {}
    for db in ('axion_app', 'axion_identity'):
        tables = runtime.sql(config, data, db, "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename;").splitlines()
        for table in tables:
            # The journal's verified-at changes on an explicit reseed; business and
            # ALL Identity columns (including stamps/hash/roles) must remain equal.
            if table == 'BootstrapSeedOperations': continue
            quoted = '"' + table.replace('"', '""') + '"'
            result[db + '/' + table] = runtime.sql(config, data, db,
                f"SELECT coalesce(jsonb_agg(to_jsonb(t) ORDER BY to_jsonb(t)::text COLLATE \"C\")::text,'[]') FROM {quoted} t;").strip()
    return result


def explicit_operation(config, data, password, provenance, backup, *, permit=False, tls=None):
    """One-shot native Identity API flow, never called by up/seed/startup.

    Provenance is a private, previously sealed exact fresh/owner inventory, not
    discovery by role/name. A matching password alone does not establish ownership.
    Backup failure stops BEFORE a reset. Later API failure retains the backup and
    reports failure; restoring it requires an explicit new lab/owner operation.
    """
    require(permit is True and config['profile'] == 'demo', 'Explicit DEMO permission required')
    credentials = config.get('verificationCredentials', {'password': config['secrets']['seed']})
    rows, metadata, actual = inventory(config, data, credentials['password'], tls)
    require(actual == provenance, 'Unproven demo identity; no adoption')
    pending = [u for u in actual if not matches(next(r['PasswordHash'] for r in rows if r['Id'] == u['id']), password)]
    if not pending:
        return {'changed': 0, 'backup': None, 'state': 'no-difference-no-reset'}
    saved = backup()  # mandatory BEFORE the first Identity API write
    require(saved and Path(saved['archive']).is_file(), 'Backup unavailable; no reset attempted')
    code, token = login(config, 'admin', credentials['password'], tls)
    require(code == 200 and token, 'Operator unavailable after backup')
    for user in sorted(pending, key=lambda u: u['user'] == 'admin'):
        code, _ = api(config, '/api/users/' + user['id'] + '/reset-password', {'newPassword': password}, token=token, tls=tls)
        require(code == 204, 'Native Identity reset failed; retain backup and inspect')
    verify_all(config, data, password, tls)
    return {'changed': len(pending), 'backup': saved, 'state': 'applied-read-back'}
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
