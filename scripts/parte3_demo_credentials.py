"""P01 tooling; the CLI cannot bootstrap its own operational trust.

Only reviewed in-process deployment code may supply Authority. No CLI flag,
JSON receipt, environment variable or plugin loads an authority.
"""
import argparse
from contextlib import contextmanager
import hashlib
import http.client
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import ssl
import stat
import time
from typing import Any, Protocol
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from parte3 import config

SEED = {name: local + '@opensource1.local' for name, local in (
    ('admin', 'admin'), ('supervisor', 'supervisor'), ('ejecutor', 'ejecutor'),
    ('vendedor', 'vendedor'), ('cmendes', 'carlos.mendes'), ('agarcia', 'ana.garcia'),
    ('ltorres', 'luis.torres'), ('mrodriguez', 'maria.rodriguez'),
    ('jperez', 'juan.perez'), ('svargas', 'sofia.vargas'),
)}
LIMIT = 4 * 1024 * 1024
FIELDS = {'id', 'email', 'fullName', 'isActive', 'roles'}


class Authority(Protocol):
    """Trusted observations independent of CLI documents, under the native lock.

    observe: verify owner grant for the run, live owned labels, route to the
      dedicated TLS node, native config, database identities and seed provenance.
    restored_backup: independently verify source-bound encryption, archive/key
      custody and actual fresh isolated restore; return binding, handles,
      ciphertext SHA and restore identity measured independently of CLI input.
    allow_old_probe: freshly verify lockout headroom and exclusive probe window;
      authorize one failure only, never change lockout limits.
    """

    def observe(self) -> tuple[dict, dict, dict]: ...  # binding, seed IDs, approved handles
    def restored_backup(self) -> dict: ...
    def allow_old_probe(self, binding: dict, user_id: str) -> bool: ...
    def approve_handle_update(self, completion: dict) -> tuple[dict, tuple[str, ...]]: ...
    # Finalizer returns independently observed copy evidence and scope of existing handles.
    # It must additionally attest current deployment, restart/relogin, persistence and custody.


class Rejected(Exception):
    pass


def require(condition):
    if not condition:
        raise Rejected


def keys(value, expected):
    return isinstance(value, dict) and set(value) == expected


def opaque(value):
    return isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9_.:-]{1,128}', value) is not None


def sha256_text(value):
    return isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value) is not None


def guid(value):
    try:
        return str(UUID(value)) == value and value != '00000000-0000-0000-0000-000000000000'
    except (ValueError, TypeError, AttributeError):
        return False


def parse_json(data):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs))
        return result
    def reject_constant(_):
        raise Rejected
    return json.loads(data, object_pairs_hook=unique, parse_constant=reject_constant)


def absolute(path):
    path = Path(path)
    require('..' not in path.parts and path.anchor != '//')
    return path.absolute()


@contextmanager
def directory(path):
    """Walk without symlinks. Only the final directory must be private."""
    path = absolute(path)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = os.open('/', flags)
    try:
        for name in path.parts[1:]:
            child = os.open(name, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            # Sticky ancestors (e.g. a temporary filesystem) cannot unlink
            # an owned child. Every opened child still must be owned/trusted.
            require(info.st_uid in (0, os.geteuid()) and (not info.st_mode & 0o022 or info.st_mode & stat.S_ISVTX))
        info = os.fstat(fd)
        require(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700)
        yield fd
    finally:
        os.close(fd)


@contextmanager
def private_file(path):
    path = absolute(path)
    with directory(path.parent) as parent:
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=parent)
        with os.fdopen(fd, 'rb') as f:
            info = os.fstat(f.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                    and stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1)
            yield f


def read_private(path, limit=LIMIT):
    with private_file(path) as f:
        data = f.read(limit + 1)
        require(len(data) <= limit)
        return data


def origin(binding):
    value = urlsplit(binding['apiOrigin'])
    host = value.hostname
    require(host is not None and 'laptop' not in host and len(host) <= 253
            and re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+ts\.net', host))
    require(binding['apiOrigin'] == f'https://{host}:8443')
    ip = ipaddress.IPv4Address(binding['tailIp'])
    require(str(ip) == binding['tailIp'] and ip in ipaddress.IPv4Network('100.64.0.0/10'))
    return host, 8443, str(ip)


class ScopedHTTPS(http.client.HTTPSConnection):
    """As in parte3.tailnet, pin the verified node IP, retain the DNS TLS identity.

    Construct the context explicitly so SSLKEYLOGFILE is never consulted.
    """
    def __init__(self, host, port, ip):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.load_default_certs(ssl.Purpose.SERVER_AUTH)
        super().__init__(host, port, timeout=15, context=context)
        self.ip = ip
        self.tls_context = context

    def connect(self):
        sock = socket.create_connection((self.ip, self.port), self.timeout)
        try:
            self.sock = self.tls_context.wrap_socket(sock, server_hostname=self.host)
        except BaseException:
            sock.close()
            raise


def https_transport(binding):
    destination = origin(binding)

    def send(method, path, body, token):
        # http.client never follows redirects or uses environment proxies.
        connection = ScopedHTTPS(*destination)
        try:
            headers = {'Accept': 'application/json'}
            if token is not None:
                headers['Authorization'] = 'Bearer ' + token
            if body is not None:
                headers['Content-Type'] = 'application/json'
            connection.request(method, path, body=None if body is None else json.dumps(body).encode(), headers=headers)
            response = connection.getresponse()
            try:
                if response.status not in (200, 401):
                    return response.status, None
                require(response.headers.get_content_type() == 'application/json')
                expected = response.length
                require(expected is None or 0 <= expected <= LIMIT)
                data = response.read(LIMIT + 1)
                require(len(data) <= LIMIT and (expected is None or len(data) == expected))
                return response.status, parse_json(data)
            finally:
                response.close()
        finally:
            connection.close()
    return send


def roles(value):
    require(isinstance(value, list) and all(isinstance(v, str) and v for v in value)
            and len(set(value)) == len(value))
    return sorted(value)


def row(value):
    require(keys(value, FIELDS) and guid(value['id']) and type(value['isActive']) is bool
            and all(isinstance(value[k], str) for k in ('fullName', 'email')))
    return {**value, 'roles': roles(value['roles'])}


class Api:
    def __init__(self, transport):
        self.send = transport
        self.token = None

    def login(self, name, password, account, *, expect='accepted'):
        status, data = self.send('POST', '/api/auth/login', {'userNameOrEmail': name, 'password': password}, None)
        if expect != 'accepted':
            require(status == 401 and keys(data, {'message','errors'}) and data['message'] == 'Login failed.'
                    and isinstance(data['errors'], list) and len(data['errors']) == 1 and isinstance(data['errors'][0], str))
            error = data['errors'][0]
            if expect == 'inactive':
                require(error == 'Usuario o contraseña incorrectos. Verifique sus credenciales.')
            else:
                require(re.fullmatch(r'Contraseña incorrecta\. Le quedan [1-9][0-9]* intento\(s\) antes del bloqueo temporal de la cuenta\.', error))
            return None
        require(status == 200 and keys(data, {'userId','email','fullName','roles','permissions','accessToken','expiresAtUtc'})
                and data['userId'] == account['id'] and data['email'] == account['email']
                and data['fullName'] == account['fullName'] and roles(data['roles']) == account['roles'])
        token = data['accessToken']
        require(isinstance(token, str) and re.fullmatch(r'[A-Za-z0-9_.-]{1,16384}', token))
        return token

    def auth(self, name, password, account):
        self.token = self.login(name, password, account)
        value = self.get('/api/auth/me')
        require(keys(value, {'userId','userName','email','profileImagePath','roles','permissions'})
                and value['userId'] == account['id'] and value['userName'] == name
                and value['email'] == account['email'] and roles(value['roles']) == account['roles']
                and 'Administrador' in account['roles'] and account['isActive'])

    def get(self, path):
        status, value = self.send('GET', path, None, self.token)
        require(status == 200)
        return value

    def users(self):
        users = self.get('/api/users')
        require(isinstance(users, list))
        parsed = [row(u) for u in users]
        result = {u['id']: u for u in parsed}
        require(len(result) == len(parsed))
        return result

    def user(self, uid):
        return row(self.get('/api/users/' + uid))

    def reset(self, uid, password):
        status, _ = self.send('POST', '/api/users/' + uid + '/reset-password', {'newPassword': password}, self.token)
        require(status == 204)


def check_backup(receipt, binding, authority):
    require(keys(receipt, {'binding','archive','keyFile','archiveSha256','restoreId'})
            and receipt['binding'] == binding and sha256_text(receipt['archiveSha256']) and opaque(receipt['restoreId']))
    require(absolute(receipt['archive']) != absolute(receipt['keyFile']))
    with private_file(receipt['keyFile']):
        pass  # ACL only; this utility never reads the encryption key.
    with private_file(receipt['archive']) as encrypted:
        require(hashlib.file_digest(encrypted, 'sha256').hexdigest() == receipt['archiveSha256'])
        require(authority.restored_backup() == receipt)


def identity_copy_matches(completion, evidence):
    """Bind trusted coordinator observations, not authenticate a JSON claim.

    The producer must verify encrypted post-rotation copy custody, isolated
    restore and private CheckPasswordAsync measurements. No publication decision.
    """
    try:
        accounts = completion['accounts']
        checks = evidence['checks']
        return (completion['state'] == 'pending_identity_copy' and len(accounts) == len(SEED)
                and all(guid(uid) and state == 'readback_ok' for uid, state in accounts.items())
                and keys(evidence, {'binding','rotationId','capturedAtNs','archiveSha256','isolatedRestoreId','checks'})
                and evidence['binding'] == completion['binding'] and guid(completion['rotationId'])
                and evidence['rotationId'] == completion['rotationId']
                and type(evidence['capturedAtNs']) is int and type(completion['finishedAtNs']) is int
                and evidence['capturedAtNs'] > completion['finishedAtNs']
                and sha256_text(completion['backupSha256']) and sha256_text(evidence['archiveSha256'])
                and evidence['archiveSha256'] != completion['backupSha256']
                and opaque(evidence['isolatedRestoreId']) and evidence['isolatedRestoreId'] != completion['backupRestoreId']
                and keys(checks, set(accounts))
                and all(keys(c, {'new','old'}) and c['new'] is True and c['old'] is False for c in checks.values()))
    except (TypeError, KeyError, AttributeError):
        return False


def prepare(args, authority):
    scope = parse_json(read_private(args.scope_file))
    require(keys(scope, {'binding','users','operator','oldPasswordFile'}) and keys(scope['users'], set(SEED)))
    binding = scope['binding']
    require(keys(binding, {'instance','profile','runId','config','outputDir','apiOrigin','tailIp','nodeId','containerIds','databaseIds','ownerApprovalId'})
            and binding['instance'] == 'tailnet' and binding['profile'] == 'demo' and guid(binding['runId'])
            and opaque(binding['ownerApprovalId']) and opaque(binding['nodeId'])
            and keys(binding['containerIds'], {'api','postgres','gateway','tailnet'})
            and all(sha256_text(v) for v in binding['containerIds'].values())
            and len(set(binding['containerIds'].values())) == 4
            and keys(binding['databaseIds'], {'axion_app','axion_identity'})
            and all(opaque(v) for v in binding['databaseIds'].values())
            and len(set(binding['databaseIds'].values())) == 2
            and absolute(binding['config']) == absolute(args.data_dir)/'tailnet'/'instance.json'
            and binding['outputDir'] == str(absolute(args.output_dir)))
    origin(binding)
    with private_file(binding['config']):
        pass  # Trusted adapter verifies actual profile, configuration and IDs.
    managed = {name: row(value) for name, value in scope['users'].items()}
    require(all(managed[n]['email'] == SEED[n] for n in SEED)
            and len({u['id'] for u in managed.values()}) == len(SEED))
    operator = scope['operator']
    require(operator in managed and managed[operator]['isActive'] and 'Administrador' in managed[operator]['roles'])
    observed_binding, seeded_ids, observed_handles = authority.observe()
    handles = dict(old=str(absolute(scope['oldPasswordFile'])), new=str(absolute(args.new_password_file)),
                   backupReceipt=str(absolute(args.backup_receipt)))
    require(observed_binding == binding and seeded_ids == {n:u['id'] for n,u in managed.items()}
            and observed_handles == handles and len(set(handles.values()) | {str(absolute(binding['config']))}) == 4)
    receipt = parse_json(read_private(args.backup_receipt))
    check_backup(receipt, binding, authority)
    return scope, managed, receipt


@contextmanager
def journal_file(out):
    with directory(out) as parent:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC
        fd = os.open('rotation.jsonl', flags, 0o600, dir_fd=parent)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            os.fsync(parent)
            yield f


def write_event(file, record):
    file.write(json.dumps(record, sort_keys=True) + '\n')
    file.flush()
    os.fsync(file.fileno())


def replace_private(path, expected, replacement):
    """Same-filesystem replacement of an existing verified file, never a default."""
    path = absolute(path)
    require(read_private(path) == expected)
    with directory(path.parent) as parent:
        temp = '.p01-' + uuid4().hex
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC
        fd = os.open(temp, flags, 0o600, dir_fd=parent)
        try:
            with os.fdopen(fd, 'wb') as f:
                f.write(replacement)
                f.flush()
                os.fsync(f.fileno())
            require(read_private(path) == expected)
            os.replace(temp, path.name, src_dir_fd=parent, dst_dir_fd=parent)
            os.fsync(parent)
        finally:
            try:
                os.unlink(temp, dir_fd=parent)
            except FileNotFoundError:
                pass
    require(read_private(path) == replacement)


def update_existing_handles(data_dir, completion, evidence, authority: Authority, selected):
    """Finalization seam for the reviewed operator, not a CLI command.

    True confirms only local file readback. False after the durable attempt
    marker requires recovery; never retry or put the old password back.
    """
    try:
        binding = completion['binding']
        require(binding['instance'] == 'tailnet' and binding['profile'] == 'demo'
                and binding['config'] == str(absolute(data_dir)/'tailnet'/'instance.json')
                and isinstance(selected, tuple) and selected and len(set(selected)) == len(selected)
                and set(selected) <= {'input', 'probe', 'seed'} and set(selected) & {'input','probe'})
        with directory(data_dir), config.lock(absolute(data_dir), 'tailnet'):
            journal = absolute(binding['outputDir'])/'rotation.jsonl'
            last = parse_json(read_private(journal).splitlines()[-1])
            observed, ids, handles = authority.observe()
            require(last == completion and binding == observed and handles == completion['handles']
                    and set(ids) == set(SEED) and set(ids.values()) == set(completion['accounts'])
                    and identity_copy_matches(completion, evidence)
                    and authority.approve_handle_update(completion) == (evidence, selected))
            old_path, new_path, config_path = (absolute(p) for p in (handles['old'], handles['new'], binding['config']))
            require(len({old_path, new_path, config_path, journal}) == 4)
            old = read_private(old_path, 100)
            new = read_private(new_path, 100)
            require(old != new and len(new) >= 32 and config.valid_secret(new.decode('ascii'), 'seed'))
            replacements = []
            if {'probe', 'seed'} & set(selected):
                current = read_private(config_path)
                data = parse_json(current)
                for selector, group, key in (('probe','verificationCredentials','password'), ('seed','secrets','seed')):
                    if selector in selected:
                        require(data[group][key] == old.decode('ascii'))
                        data[group][key] = new.decode('ascii')
                replacements.append((config_path, current, (json.dumps(data, indent=2, ensure_ascii=False)+'\n').encode()))
            if 'input' in selected:
                replacements.append((old_path, old, new))
            # All targets validated before touching any, without writing secrets to journal.
            with directory(journal.parent) as parent:
                fd = os.open(journal.name, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=parent)
                with os.fdopen(fd, 'a', encoding='utf-8') as log:
                    info = os.fstat(log.fileno())
                    require(stat.S_ISREG(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o600
                            and info.st_nlink == 1 and info.st_uid == os.geteuid())
                    write_event(log, {**completion, 'state':'handle_update_in_progress', 'selected':selected})
                    for path, expected, replacement in replacements:
                        replace_private(path, expected, replacement)
                    write_event(log, {**completion, 'state':'handles_readback_ok', 'selected':selected})
        return True
    except (Exception, KeyboardInterrupt):
        return False


def apply(args, scope, managed, receipt, authority, transport):
    old_path = absolute(scope['oldPasswordFile'])
    new_path = absolute(args.new_password_file)
    old = read_private(old_path, 100).decode('ascii')
    new = read_private(new_path, 100).decode('ascii')
    require(old and old.isprintable() and old.strip() == old and old != new
            and len(new) >= 32 and config.valid_secret(new, 'seed'))
    binding, operator = scope['binding'], scope['operator']
    api = Api(https_transport(binding) if transport is None else transport)
    require(authority.allow_old_probe(binding, managed[operator]['id']) is True)
    api.auth(operator, old, managed[operator])
    before = api.users()
    for name, account in managed.items():
        candidates = [u for u in before.values() if u['email'].casefold() == SEED[name].casefold()]
        require(candidates == [account] and api.user(account['id']) == account)
        if account['isActive']:
            require(authority.allow_old_probe(binding, account['id']) is True)
    record: dict[str, Any] = dict(binding=binding, rotationId=str(uuid4()), backupSha256=receipt['archiveSha256'],
                  backupRestoreId=receipt['restoreId'], accounts={u['id']:'not_attempted' for u in managed.values()},
                  handles=dict(old=str(old_path), new=str(new_path), backupReceipt=str(absolute(args.backup_receipt))),
                  state='prepared')
    with journal_file(args.output_dir) as log:
        write_event(log, record)
        try:
            for name in [n for n in SEED if n != operator] + [operator]:
                account = managed[name]
                uid = account['id']
                require(api.user(uid) == account)
                record['state'] = 'rotating'
                record['accounts'][uid] = 'outcome_unknown'
                write_event(log, record)
                api.reset(uid, new)
                record['accounts'][uid] = 'reset_acknowledged'
                write_event(log, record)
                if name == operator:
                    api.auth(name, new, account)
                require(api.user(uid) == account)
                if account['isActive']:
                    if name != operator:
                        api.login(name, new, account)
                    require(authority.allow_old_probe(binding, uid) is True)
                    api.login(name, old, account, expect='wrong_password')
                    api.login(name, new, account)
                else:
                    api.login(name, new, account, expect='inactive')
                    api.login(name, old, account, expect='inactive')
                record['accounts'][uid] = 'readback_ok'
                write_event(log, record)
            require(api.users() == before)
            record.update(state='pending_identity_copy', finishedAtNs=time.time_ns())
            write_event(log, record)
        except (Exception, KeyboardInterrupt):
            record.update(state='recovery_required')
            try:
                write_event(log, record)
            except (OSError, KeyboardInterrupt):
                pass  # Durable pre-POST attempt is the recovery floor; do not retry.
            return 4, 'RECOVERY_REQUIRED', 'STOP_AND_INSPECT_PRIVATE_JOURNAL'
    return 3, 'PENDING_IDENTITY_COPY', 'EXTERNAL_VERIFICATION_AND_HANDLE_UPDATE_REQUIRED'


class Parser(argparse.ArgumentParser):
    def error(self, _):
        # Argparse's default errors can echo a pasted credential.
        raise Rejected


def main(argv=None, *, authority: Authority | None = None, transport=None):
    parser = Parser(description='Prepare scoped demo password rotation. Requires trusted operational authority.', allow_abbrev=False)
    for flag in ('instance','data-dir','scope-file','new-password-file','backup-receipt','output-dir'):
        parser.add_argument('--' + flag, required=True)
    try:
        args = parser.parse_args(argv)
        require(args.instance == 'tailnet')
        if authority is None:
            code, status, reason = 2, 'BLOCKED', 'AUTHORITY_UNAVAILABLE'
        else:
            with directory(args.data_dir), config.lock(absolute(args.data_dir), 'tailnet'), directory(args.output_dir) as out:
                try:
                    os.stat('rotation.jsonl', dir_fd=out, follow_symlinks=False)
                except FileNotFoundError:
                    scope, managed, receipt = prepare(args, authority)
                    code, status, reason = apply(args, scope, managed, receipt, authority, transport)
                else:
                    code, status, reason = 2, 'BLOCKED', 'JOURNAL_EXISTS'
    except (Exception, KeyboardInterrupt):
        code, status, reason = 2, 'BLOCKED', 'PREFLIGHT_OR_INPUT_REJECTED'
    print(json.dumps(dict(status=status, reason=reason, p01Verified=False)))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
