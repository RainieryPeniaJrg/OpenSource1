"""Regression controls on production handoff/readback, with Docker transport doubled."""
import json
from pathlib import Path
from subprocess import CompletedProcess
import unittest
from unittest.mock import patch

from parte3 import runtime, runtime_v2, ingress_v2
from parte3.config import ConfigError
from test_tailnet_publication_compatibility import legacy, endpoint, NODE, NET

B='axion-parte3-tn-test-backend'
E='e'*64
F='f'*64
OTHER='d'*64


class Fixture:
    def __init__(self):
        self.c=legacy();self.d=ingress_v2.shared_resources(self.c,None)
        self.d['networks']['ingress']={'external':True,'name':NET}
        self.apps=[endpoint('web','b'*64,[B,NET]),endpoint('api','c'*64,[B,NET]),endpoint('gateway','8'*64,[],'container:'+NODE)]
        pg=endpoint('postgres','7'*64,[B]);pg['Mounts']=[{'Destination':'/var/lib/postgresql/data','Type':'volume','Name':'axion-parte3-tn-test_postgres','RW':True}];self.apps.append(pg)
        self.node=endpoint('tailscale',NODE,[NET],NET); self.node['Config']['Hostname']='axionerp'
        labels={'axion.parte3.owner':'axion-parte3','axion.parte3.scope':'tailnet','com.docker.compose.project':'fixture-node'}
        self.node['Config']['Labels'].update(labels);self.node['Mounts']=[{'Destination':'/var/lib/tailscale','Type':'volume','Name':'fixture-state','RW':True}]
        self.net={B:dict(Name=B,Id=F,Driver='bridge',Internal=True,EnableIPv6=False,Options={},IPAM={'Config':[{'Subnet':'172.23.0.0/24'}]},Labels={'axion.parte3.owner':'tn-test','com.docker.compose.project':'axion-parte3-tn-test','com.docker.compose.network':'backend'}),NET:dict(Name=NET,Id=E,Driver='bridge',Internal=False,EnableIPv6=False,Options={},Labels={**labels,'com.docker.compose.network':'private'})}
        self.vol={'fixture-state':dict(Name='fixture-state',Driver='local',Mountpoint='/fixture/state',Labels={**labels,'com.docker.compose.volume':'state'}),'axion-parte3-tn-test_postgres':dict(Name='axion-parte3-tn-test_postgres',Driver='local',Mountpoint='/fixture/pg',Labels={'axion.parte3.owner':'tn-test','com.docker.compose.project':'axion-parte3-tn-test','com.docker.compose.volume':'postgres'})}
        self.d['services']={role:{'networks':{'backend':{},'ingress':{}}} for role in ('web','api')}
        self.d['services']['gateway']={'network_mode':'container:'+NODE}
        for i,x in enumerate([self.node,*self.apps]):
            name=x['Name'][1:];role=x['Config']['Labels']['com.docker.compose.service']
            for n,ep in x['NetworkSettings']['Networks'].items():
                ep.update(NetworkID=self.net[n]['Id'],Aliases=[name,role],DNSNames=[name,role,x['Id'][:12]],IPAddress=f'172.{22 if n==NET else 23}.0.{10+i}')
        self.foreign=[];self.effects=[];self.bad_inventory=None

    def transport(self,a,**kw):
        all_objects=[self.node,*self.apps,*self.foreign]; byid={x['Id']:x for x in all_objects}; val=None
        if a[:4]==['ps','-aq','--no-trunc','--filter']:
            val=NODE if a[4]=='volume=fixture-state' else ''
        elif a==['ps','-aq','--no-trunc']:val='\n'.join(byid)
        elif a[:2]==['inspect','--format']:
            if 'NetworkSettings' in a[2]:
                rows=[[x['Id'],x['Name'],x['HostConfig']['NetworkMode'],{'':None,**{n:e['NetworkID'] for n,e in x['NetworkSettings']['Networks'].items()}}] for x in all_objects]
                if self.bad_inventory=='missing':rows.pop()
                if self.bad_inventory=='duplicate':rows.append(rows[0])
                if self.bad_inventory=='unknown':rows.append(['9'*64,'/unknown','none',{}])
                if self.bad_inventory=='malformed':rows[0][3]=None
                val='\n'.join(map(json.dumps,rows))
            else:val='\n'.join(x['Id']+' '+x['HostConfig']['NetworkMode'] for x in all_objects)
        elif a[:2]==['container','inspect']:val=[byid[a[2]]]
        elif a[:2]==['volume','inspect']:val=[self.vol[a[2]]]
        elif a[:2]==['network','inspect']:
            name=a[2];members={x['Id']:{'Name':x['Name'][1:],'IPv4Address':x['NetworkSettings']['Networks'][name]['IPAddress']+'/24'} for x in all_objects if x['State']['Running'] and name in x['NetworkSettings']['Networks']};val=[{**self.net[name],'Containers':members}]
        elif a[0]=='exec':
            t=self.c['tailnet']; fq=t['fqdn'];val={'BackendState':'Running','Self':{'Online':True,'ID':t['node_id'],'DNSName':fq+'.','TailscaleIPs':[t['tail_ip']]}} if a[3]=='status' else {'TCP':{str(p):{'HTTPS':True} for p in (443,8443)},'Web':{f'{fq}:{p}':{'Handlers':{'/':{'Proxy':f'http://127.0.0.1:{u}'}}} for p,u in ((443,18080),(8443,18081))}}
        else:self.effects.append(a);raise AssertionError('unexpected transition effect')
        return CompletedProcess(a,0,(val if isinstance(val,str) else json.dumps(val)).encode(),b'')

    def call(self, which='graph'):
        with patch.object(runtime,'docker',self.transport),patch.object(runtime,'container_infos',return_value=self.apps),patch.object(runtime,'write_json',side_effect=lambda *a:self.effects.append('journal')):
            if which=='handoff':runtime_v2._handoff(self.c,Path('/fixture'),self.d,{'topologyReady':True,'endpointPlan':[]})
            elif which=='graph':
                runtime_v2._graph(self.c,Path('/fixture'),self.d,['web','api','gateway'],{})
            else:return runtime_v2._resources(self.c,self.d,self.apps)

    def outsider(self,mode,networks):
        x=endpoint('outsider',OTHER,networks,mode);x['State'].update(Running=False,Pid=0);self.foreign.append(x)
        return x


class TopologyAttestationTests(unittest.TestCase):
    def rejects(self,f,caller):
        with self.assertRaises(ConfigError):f.call(caller)
        self.assertEqual(f.effects,[])

    def test_owned_alias_collision_ingress_rejected_at_readback(self):
        f=Fixture();f.apps[0]['NetworkSettings']['Networks'][NET]['Aliases'].append('api')
        self.rejects(f,'graph')

    def test_owned_alias_collision_backend_rejected_before_handoff(self):
        f=Fixture();f.apps[1]['NetworkSettings']['Networks'][B]['Aliases'].append('web')
        self.rejects(f,'handoff')

    def test_stopped_foreign_ingress_by_persisted_network(self):
        f=Fixture();f.outsider('none',[NET]);self.rejects(f,'handoff')

    def test_stopped_foreign_backend_by_mode_only(self):
        f=Fixture();f.outsider(F,[]);self.rejects(f,'handoff')

    def test_docker_dnsnames_cannot_hide_contradictory_owners(self):
        f=Fixture();f.apps[0]['NetworkSettings']['Networks'][NET]['DNSNames'].append('api');self.rejects(f,'resources')

    def test_legacy_and_stopped_owned_metadata_with_exact_namespace(self):
        f=Fixture();f.node['NetworkSettings']['Networks'][NET]['DNSNames'].append('axionerp')
        self.assertEqual(f.call('resources')['ingress']['container'],NODE)
        for x in f.apps:x['State'].update(Running=False,Pid=0)
        self.assertEqual(f.call('resources')['backend']['id'],F)
        f.call('handoff');self.assertEqual(f.effects,[])

    def test_foreign_shared_namespace_rejected_when_stopped(self):
        f=Fixture();f.outsider('container:'+NODE,[]);self.rejects(f,'resources')

    def test_missing_duplicate_unknown_and_malformed_inventory_rejected(self):
        for kind in ('missing','duplicate','unknown','malformed'):
            with self.subTest(kind=kind):
                f=Fixture();f.bad_inventory=kind;self.rejects(f,'resources')
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
