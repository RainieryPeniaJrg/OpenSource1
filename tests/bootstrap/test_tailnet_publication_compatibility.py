"""Publication compatibility controls; no operational node or credentials."""
import contextlib
import io
import json
import os
from pathlib import Path
from subprocess import CompletedProcess
import tempfile
import unittest
from unittest.mock import patch

import axion
from parte3 import backup, config, runtime, runtime_v2, config_v2

FQDN = 'axionerp.tail6fbe70.ts.net'
NODE = 'a'*64
NET = 'fixture-ingress'
TAIL = {'container':NODE,'fqdn':FQDN,'node_id':'fixture','tail_ip':'100.64.0.99',
        'network':NET,'proxy_ip':'172.22.0.10','state_volume':'fixture-state'}


def legacy():
    return dict(schema=1,instance='tn-test',profile='demo',source='build',web_port=18320,api_port=18321,
                subnet='172.23.0.0/24',tailnet=TAIL.copy(),secrets={k:'Aa9!'+k*4+'x'*32 for k in config.SECRET_KEYS})


class CliTests(unittest.TestCase):
    def call(self, flags):
        with tempfile.TemporaryDirectory() as p:
            d=Path(p); root=d/'tn-test';root.mkdir(mode=0o700)
            config.private_write(root/'instance.json',json.dumps(legacy()))
            with patch.object(runtime_v2,'upgrade',return_value={'status':'boundary'}) as boundary, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                rc=axion.main(['upgrade','--instance','tn-test','--data-dir',p,'--release-lock',p+'/lock','--backup-receipt',p+'/receipt','--cliente','enabled',*flags]);
            return rc,boundary.call_args

    def test_tailnet_upgrade_uses_owned_ingress_without_local_tls(self):
        rc,args=self.call(['--source','local-id'])
        self.assertEqual(rc,0)
        self.assertEqual(args.args[0]['ingress'],{'mode':'tailnet','webOrigin':'https://axionerp.tail6fbe70.ts.net/',
                         'apiOrigin':'https://axionerp.tail6fbe70.ts.net:8443/','proxyIp':'172.22.0.10'})
        self.assertEqual(args.args[0]['tailnet'],TAIL)
        self.assertEqual(args.args[0]['source'],'local-id')
        self.assertIs(args.args[3],True)

    def test_no_implicit_transport_or_mixed_local_flags(self):
        for flags in ([],['--source','local-id','--local-https-port','18443']):
            rc,args=self.call(flags)
            self.assertEqual(rc,2);self.assertIsNone(args)

    def test_schema2_rejects_local_ingress_with_a_tailnet_identity(self):
        c=legacy();c.update(schema=2,source='local-id',release={'id':'p3c-fixture','lockSha256':'0'*64},cliente={'enabled':True,'pathBase':'/cliente'})
        c['ingress']={'mode':'local-https','webOrigin':'https://localhost:18320/','apiOrigin':'https://localhost:18321/','proxyIp':'172.23.0.2',
                      **{k:'/fixture' for k in ('tlsCertFile','tlsKeyFile','tlsCaFile')}}
        with self.assertRaises(config.ConfigError):config_v2.validate_v2(c)


def endpoint(role, cid, networks, mode=None):
    project='axion-parte3-tn-test'
    return {'Id':cid,'Name':f'/{project}-{role}-1','Config':{'Labels':{'axion.parte3.owner':'tn-test','com.docker.compose.project':project,'com.docker.compose.service':role}},
            'State':{'Running':True,'Pid':42},'HostConfig':{'NetworkMode':mode or project+'-backend'},
            'NetworkSettings':{'Networks':{n:{'NetworkID':'e'*64,'Aliases':[role]} for n in networks}}}


class TopologyTests(unittest.TestCase):
    def test_mounts_accepts_only_tailnet_roles_and_exact_namespace(self):
        backend='axion-parte3-tn-test-backend'; web=endpoint('web','b'*64,[backend,NET]);gate=endpoint('gateway','c'*64,[],'container:'+NODE)
        with patch.object(runtime_v2,'_checked',return_value=CompletedProcess([],0,b'',b'')):
            try:runtime_v2._mounts(legacy(),Path('/fixture'),[web,gate])
            except config.ConfigError as e:self.fail(str(e))
            gate['HostConfig']['NetworkMode']='container:'+'f'*64
            with self.assertRaises(config.ConfigError):runtime_v2._mounts(legacy(),Path('/fixture'),[web,gate])

    def test_local_reference_is_not_relaxed(self):
        c=legacy();c['tailnet']=None
        b='axion-parte3-tn-test-backend';web=endpoint('web','b'*64,[b]);
        with patch.object(runtime_v2,'_checked',return_value=CompletedProcess([],0,b'',b'')):
            runtime_v2._mounts(c,Path('/fixture'),[web]);web['NetworkSettings']['Networks'][NET]={}
            with self.assertRaises(config.ConfigError):runtime_v2._mounts(c,Path('/fixture'),[web])

    def test_foreign_volume_consumer_is_rejected(self):
        with patch.object(runtime_v2,'_checked',return_value=CompletedProcess([],0,b'f'*64,b'')):
            with self.assertRaises(config.ConfigError):runtime_v2._mounts(legacy(),Path('/fixture'),[])


class BackupTests(unittest.TestCase):
    def prepare(self, folder):
        root=folder/'tn-test';root.mkdir(mode=0o700)
        config.private_write(root/'instance.json',json.dumps(legacy()))
        config.private_write(root/'images.lock.json','{}')
        for n in ('storage','broker','private'):(root/n).mkdir(mode=0o700)
        return root

    def run_cli(self, folder):
        # Double Docker transport only; public dispatch, archive and crypto are real.
        out=io.StringIO()
        with patch.object(runtime,'container_infos',return_value=[]), patch.object(runtime,'compose',return_value=CompletedProcess([],0,b'a'*64,b'')), patch.object(runtime,'docker',return_value=CompletedProcess([],0,b'PGDMPfixture',b'')), contextlib.redirect_stdout(out),contextlib.redirect_stderr(io.StringIO()):
            rc=axion.main(['backup','--instance','tn-test','--data-dir',str(folder)])
        return rc,json.loads(out.getvalue()) if out.getvalue() else None

    def test_native_backup_caller_creates_private_tree_under_both_masks(self):
        for mask in (0o022,0o077):
            with self.subTest(mask=mask),tempfile.TemporaryDirectory() as p:
                folder=Path(p); root=self.prepare(folder); old=os.umask(mask)
                try:rc,data=self.run_cli(folder)
                finally:os.umask(old)
                self.assertEqual(rc,0)
                archive=Path(data['archive']); self.assertTrue(archive.is_file())
                self.assertTrue(all(x.stat().st_mode&0o777==0o700 for x in (folder,root,root/'backups',archive.parent)))
                self.assertTrue(all(x.stat().st_mode&0o777==0o600 for x in (archive,archive.parent/'receipt.json',Path(data['keyFile']))))

    def test_backup_refuses_insecure_or_symlinked_parent_without_repair(self):
        for symlink in (False,True):
            with self.subTest(symlink=symlink),tempfile.TemporaryDirectory() as p:
                folder=Path(p); root=self.prepare(folder); b=root/'backups'
                if symlink:
                    other=folder/'other';other.mkdir(mode=0o700);b.symlink_to(other,target_is_directory=True)
                else:b.mkdir(mode=0o700);b.chmod(0o755)
                rc,_=self.run_cli(folder)
                self.assertEqual(rc,2); self.assertEqual(list(b.iterdir()),[])
                self.assertEqual(b.is_symlink(),symlink)
                if not symlink:self.assertEqual(b.stat().st_mode&0o777,0o755)
                self.assertFalse((folder/'.backup-key').exists())
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
