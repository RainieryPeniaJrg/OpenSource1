#!/usr/bin/env python3
"""Portable AxionERP installer. Python stdlib and Docker Compose, no host SDK required."""
import argparse
import json
import os
from pathlib import Path
import sys
from parte3.config import ConfigError,create,load,instance_dir,lock,validate_instance
from parte3 import runtime

def instance_argument(value):
    try:return validate_instance(value)
    except ConfigError as error:raise argparse.ArgumentTypeError(str(error)) from None

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['doctor','up','status','seed','backup','verify','stop','upgrade','cliente-enable','cliente-disable','restore'])
    parser.add_argument('--instance',default='demo',type=instance_argument)
    parser.add_argument('--data-dir',type=Path,default=runtime.ROOT/'.local/parte3/instances')
    parser.add_argument('--profile',choices=['base','demo'])
    parser.add_argument('--source',choices=['build','registry','local-id'])
    parser.add_argument('--release-lock',type=Path)
    parser.add_argument('--cliente',choices=['enabled','disabled'])
    parser.add_argument('--local-https-port',type=int)
    parser.add_argument('--local-api-https-port',type=int)
    parser.add_argument('--tls-cert-file',type=Path)
    parser.add_argument('--tls-key-file',type=Path)
    parser.add_argument('--tls-ca-file',type=Path)
    parser.add_argument('--backup-receipt',type=Path)
    parser.add_argument('--tailnet',action='store_true')
    parser.add_argument('--demo-test-password-file',type=Path)
    parser.add_argument('--allow-demo-test-password',action='store_true')
    parser.add_argument('--web-port',type=int,default=18320)
    parser.add_argument('--api-port',type=int,default=18321)
    parser.add_argument('--builder',default=os.environ.get('AXION_BUILDER'))
    parser.add_argument('--restore-to')
    parser.add_argument('--archive',type=Path)
    args=parser.parse_args(argv)
    try:
        path=instance_dir(args.data_dir,args.instance)
        from parte3 import runtime_v2
        lifecycle=runtime_v2.restore_lifecycle(args.instance,args.data_dir)
        if lifecycle and lifecycle['state'] not in ('installed','disabled'):
            # Before schema/config loading: an early restore error can predate it.
            # No public selection flag, legacy fallback or warm action bypasses it.
            if args.action not in ('status','stop'):runtime_v2.require_complete_restore(args.instance,args.data_dir)
            with lock(args.data_dir,args.instance):
                result=runtime_v2.restore_observation(args.instance,args.data_dir) if args.action=='status' else runtime_v2.stop_incomplete_restore(args.instance,args.data_dir)
            print(json.dumps({'action':args.action,**result},indent=2));return 0
        pending=(path/'transition.json').exists()
        existing=(path/'instance.json').exists() or pending
        schema=json.loads((path/'instance.json').read_text()).get('schema') if (path/'instance.json').exists() else 2 if pending else None
        if pending and schema==1 and args.action!='upgrade':raise ConfigError('Pending explicit v2 upgrade must be recovered through upgrade with its verified backup; no legacy up bypass.')
        v2flags=any(getattr(args,k) is not None for k in ('release_lock','cliente','local_https_port','local_api_https_port','tls_cert_file','tls_key_file','tls_ca_file','backup_receipt')) or args.source=='local-id'
        if schema==2 or v2flags or args.action in ('upgrade','cliente-enable','cliente-disable','restore'):
            from parte3 import runtime_v2,config_v2
            if schema==1 and args.action!='upgrade':raise ConfigError('V2 flags cannot change schema1; explicit upgrade and verified backup required.')
            if args.source=='build' or args.tailnet or args.demo_test_password_file or args.allow_demo_test_password:raise ConfigError('V2 requires immutable transport and explicit compatible ingress, no build/reset fallback.')
            with lock(args.data_dir,args.instance):
                if not existing:
                    if args.action!='up' or args.release_lock is None or args.cliente is None or args.source not in ('local-id','registry') or args.profile is None:raise ConfigError('Fresh v2 requires explicit profile/source/release-lock/cliente and all TLS flags.')
                    if any(getattr(args,k) is None for k in ('local_https_port','local_api_https_port','tls_cert_file','tls_key_file','tls_ca_file')):raise ConfigError('All explicit local HTTPS and private TLS handles required.')
                    if path.exists():raise ConfigError('Incomplete v2 target; recover its own journal/configuration without regenerating secrets.')
                    runtime.preflight(args.instance,[args.local_https_port,args.local_api_https_port],fresh=True)
                    subnet=runtime.choose_subnet(args.instance)
                    ingress={'mode':'local-https','webOrigin':f'https://localhost:{args.local_https_port}/','apiOrigin':f'https://localhost:{args.local_api_https_port}/','proxyIp':str(__import__('ipaddress').ip_network(subnet).network_address+2),'tlsCertFile':str(args.tls_cert_file.absolute()),'tlsKeyFile':str(args.tls_key_file.absolute()),'tlsCaFile':str(args.tls_ca_file.absolute())}
                    from parte3.release_v2 import validate_lock
                    selected=validate_lock(json.loads(args.release_lock.read_text()))
                    runtime_v2.prepare_images(selected,args.cliente=='enabled',args.source)
                    __import__('parte3.ingress_v2',fromlist=['validate_tls']).validate_tls(ingress)
                    c=config_v2.fresh_config(args.instance,args.profile,args.source,args.local_https_port,args.local_api_https_port,subnet,ingress,args.release_lock,args.cliente=='enabled')
                    result=runtime_v2.install(c,args.data_dir,args.release_lock)
                else:
                    c=config_v2.load_v2(args.data_dir,args.instance) if schema==2 else load(args.data_dir,args.instance)
                    if args.action=='upgrade':
                        if args.release_lock is None or args.cliente is None or args.backup_receipt is None:raise ConfigError('Upgrade requires release-lock, cliente and verified backup receipt.')
                        if args.source:c={**c,'source':args.source}
                        if c.get('tailnet'):
                            if args.source not in ('local-id','registry') or any(getattr(args,k) is not None for k in ('local_https_port','local_api_https_port','tls_cert_file','tls_key_file','tls_ca_file')):
                                raise ConfigError('Existing Tailnet upgrade requires explicit immutable source and no local TLS flags.')
                            c={**c,'ingress':config_v2.tailnet_ingress(c['tailnet'])}
                        elif schema==1:
                            if any(getattr(args,k) is None for k in ('local_https_port','local_api_https_port','tls_cert_file','tls_key_file','tls_ca_file')):raise ConfigError('V1 local upgrade requires all explicit HTTPS flags.')
                            c={**c,'web_port':args.local_https_port,'api_port':args.local_api_https_port,'ingress':{'mode':'local-https','webOrigin':f'https://localhost:{args.local_https_port}/','apiOrigin':f'https://localhost:{args.local_api_https_port}/','proxyIp':str(__import__('ipaddress').ip_network(c['subnet']).network_address+2),'tlsCertFile':str(args.tls_cert_file.absolute()),'tlsKeyFile':str(args.tls_key_file.absolute()),'tlsCaFile':str(args.tls_ca_file.absolute())}}
                        result=runtime_v2.upgrade(c,args.data_dir,args.release_lock,args.cliente=='enabled',args.backup_receipt)
                    else:
                        if args.action=='restore':
                            if schema!=2 or args.archive is None or args.restore_to is None:raise ConfigError('Restore2 requires schema2 source, archive and a NEW explicit restore-to target.')
                            if any(getattr(args,k) is not None for k in ('release_lock','cliente','backup_receipt','source','profile')):raise ConfigError('Restore inherits archived selection/activation; target selection overrides are forbidden.')
                            if any(getattr(args,k) is None for k in ('local_https_port','local_api_https_port','tls_cert_file','tls_key_file','tls_ca_file')):raise ConfigError('Restore requires every explicit destination HTTPS/TLS handle.')
                            from parte3.backup_v2 import restore
                            ingress={'mode':'local-https','webOrigin':f'https://localhost:{args.local_https_port}/','apiOrigin':f'https://localhost:{args.local_api_https_port}/','tlsCertFile':str(args.tls_cert_file.absolute()),'tlsKeyFile':str(args.tls_key_file.absolute()),'tlsCaFile':str(args.tls_ca_file.absolute())}
                            result=restore(c,args.data_dir,args.archive,args.restore_to,ingress)
                        elif v2flags or args.profile and args.profile!=c['profile']:raise ConfigError('Warm v2 consumes installed selection only; contradictory/new selection flags rejected.')
                        elif args.action=='up':result=runtime_v2.up(c,args.data_dir)
                        elif args.action=='status':result=runtime_v2.status(c,args.data_dir)
                        elif args.action=='verify':result=runtime_v2.verify(c,args.data_dir)
                        elif args.action=='stop':result=runtime_v2.stop(c,args.data_dir)
                        elif args.action in ('cliente-enable','cliente-disable'):result=runtime_v2.set_cliente(c,args.data_dir,args.action=='cliente-enable')
                        elif args.action=='seed':result=runtime.bootstrap(c,args.data_dir,'seed')
                        elif args.action=='backup':
                            if args.archive is not None or args.restore_to is not None:raise ConfigError('Use explicit restore for schema2; legacy backup --restore-to remains schema1 only.')
                            from parte3.backup_v2 import backup
                            result=backup(c,args.data_dir)
                        elif args.action=='doctor':result=runtime_v2.preflight(c,args.data_dir) or {'instance':args.instance,'status':'compatible'}
                        else:raise ConfigError('Unsupported v2 action.')
            print(json.dumps({'action':args.action,**result},indent=2));return 0
        demo_password=None
        if args.demo_test_password_file is not None or args.allow_demo_test_password:
            if (not args.allow_demo_test_password or args.demo_test_password_file is None
                or args.action!='up' or existing or path.exists() or args.profile!='demo'):
                raise ConfigError('Demo test password requires BOTH flags, explicit demo profile and a NEW up target; existing accounts are never reset.')
            from parte3.config import read_demo_test_password
            demo_password=read_demo_test_password(args.demo_test_password_file)
        if args.action=='doctor':
            c=load(args.data_dir,args.instance) if existing else None
            result=runtime.preflight(args.instance,[] if c and c.get('tailnet') else [c['web_port'],c['api_port']] if c else [args.web_port,args.api_port],c['subnet'] if c else None)
            result.update(instance=args.instance,status='compatible' if existing else 'not-installed',registry='pending-unpublished')
        elif args.action=='status' and not existing:result={'instance':args.instance,'status':'partial' if path.exists() else 'not-installed'}
        else:
            with lock(args.data_dir,args.instance):
                if args.action=='up' and not existing:
                    if path.exists():raise ConfigError('Incomplete instance directory; refusing to regenerate credentials.')
                    # Discover collisions before generating any private config or volume.
                    tail=None
                    if args.tailnet:
                        from parte3.tailnet import discover
                        tail=discover()
                    runtime.preflight(args.instance,[] if tail else [args.web_port,args.api_port],fresh=True,tailnet=tail)
                    if args.source=='registry':
                        lockfile=runtime.ROOT/'deploy/parte3/images.lock.json'
                        info=json.loads(lockfile.read_text()) if lockfile.exists() else {}
                        runtime.image_references(info,registry=True)
                    subnet=runtime.choose_subnet(args.instance)
                    c=create(args.data_dir,args.instance,args.profile or 'demo',args.source or 'build',args.web_port,args.api_port,subnet,tail,
                        demo_test_password=demo_password,allow_demo_test_password=args.allow_demo_test_password)
                else:c=load(args.data_dir,args.instance)
                if args.profile and args.profile!=c['profile']:raise ConfigError('Profile/config mismatch; explicit profile migration is required.')
                if args.tailnet and not c.get('tailnet'):raise ConfigError('Local instance cannot silently change its security boundary; choose a new instance.')
                if args.action=='up':result=runtime.up(c,args.data_dir,args.source or c['source'],args.builder)
                elif args.action=='status':result=runtime.status(c,args.data_dir)
                elif args.action=='verify':result=runtime.verify(c,args.data_dir)
                elif args.action=='seed':result=runtime.bootstrap(c,args.data_dir,'seed')
                elif args.action=='stop':result=runtime.stop(c,args.data_dir)
                elif args.action=='backup':
                    from parte3.backup import backup,restore
                    result=restore(c,args.data_dir,args.archive,args.restore_to) if args.restore_to else backup(c,args.data_dir)
                else:raise ConfigError('Unsupported action.')
        print(json.dumps({'action':args.action,**result},indent=2));return 0
    except (ConfigError,ValueError,OSError) as error:
        # Never include subprocess stderr or secret values in the public channel.
        message=str(error) if isinstance(error,ConfigError) else type(error).__name__
        print(json.dumps({'action':args.action,'instance':args.instance,'status':'failed','cause':message}),file=sys.stderr)
        return 2

if __name__=='__main__':sys.exit(main())
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
