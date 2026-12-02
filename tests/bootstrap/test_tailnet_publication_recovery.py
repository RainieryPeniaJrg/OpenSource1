"""Tailnet recovery before effects; subprocess and unrelated lifecycle I/O doubled."""
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch

from parte3 import runtime, runtime_v2
from parte3.config import ConfigError
from test_tailnet_publication_topology import B, Fixture

ROOT=Path('/fixture/tn-test')
STAGE=ROOT/'generations/100/tn-test'


class RecoveryTests(unittest.TestCase):
    def fixture(self, *, ready=True):
        f=Fixture();plan=[]
        for i,x in enumerate(y for y in f.apps if y['Config']['Labels']['com.docker.compose.service']!='gateway'):
            role=x['Config']['Labels']['com.docker.compose.service'];ep=x['NetworkSettings']['Networks'][B];aliases=sorted(ep['Aliases']);ip=f'172.23.0.{128+i}'
            if ready:
                # Native-3 stopped reconnect: live fields empty; persisted IPAM
                # and both Compose aliases remain. Stop also clears ingress IP.
                x['State'].update(Running=False,Pid=0)
                ep.update(NetworkID='',EndpointID='',IPAddress='',IPAMConfig={'IPv4Address':ip},Aliases=aliases)
                for name,n in x['NetworkSettings']['Networks'].items():
                    if name!=B:n['IPAddress']=''
                plan.append(dict(id=x['Id'],role=role,ip=ip,aliases=aliases,state='connected'))
            spec=f.d['services'].setdefault(role,{'networks':{'backend':{}}})
            spec['networks']['backend']={'ipv4_address':{'postgres':'172.23.0.3','api':'172.23.0.5','web':'172.23.0.6'}[role]}
            spec.update(image='sha256:'+'2'*64,labels={'axion.parte3.owner':'tn-test','axion.parte3.source':'p3c-fixture','axion.parte3.run':'fixture'})
        f.c['cliente']={'enabled':False};f.c['release']={'id':'p3c-fixture'}
        j=dict(legacyUpgrade=True,migrate=True,fresh=False,state='failed')
        if ready:
            f.apps[2]['State'].update(Running=False,Pid=0)
            j.update(topologyReady=True,endpointPlan=plan,stage=str(STAGE))
        return f,j

    def execute(self,f,j,positive=False):
        reached=[]
        class StopProof(Exception):pass
        def compose(c,data,args):
            reached.append(args)
            if not positive:raise AssertionError('Compose reached before attestation')
        def bootstrap(c,data,mode):
            reached.append(mode)
            if mode!='verify':raise AssertionError('unexpected DDL replay')
            raise StopProof()
        with ExitStack() as s:
            for target,attr,value in ((runtime,'docker',f.transport),(runtime,'container_infos',lambda _:f.apps),(runtime,'write_json',lambda *a:reached.append('journal')),(runtime,'compose',compose),(runtime,'bootstrap',bootstrap),(runtime_v2,'require_complete_restore',lambda *a:None),(runtime_v2,'instance_dir',lambda *a:ROOT),(runtime_v2,'validate_selection',lambda *a:None),(runtime_v2,'_source_resources',lambda *a:f.d)):
                s.enter_context(patch.object(target,attr,side_effect=value))
            before=deepcopy(j)
            if positive:
                # End the unit at the real recovery sequence's first verify call.
                s.enter_context(patch.object(runtime_v2,'_graph',return_value=None))
                with self.assertRaises(StopProof):runtime_v2._execute(f.c,ROOT.parent,STAGE,j)
                return reached
            with self.assertRaises(ConfigError):runtime_v2._execute(f.c,ROOT.parent,STAGE,j)
            self.assertEqual(reached,[]);self.assertEqual(f.effects,[]);self.assertEqual(j,before)

    def test_topology_ready_wrong_ipam_before_effects(self):
        f,j=self.fixture();f.apps[0]['NetworkSettings']['Networks'][B]['IPAMConfig']={'IPv4Address':'172.23.0.199'}
        self.execute(f,j)

    def test_topology_ready_missing_ipam_before_effects(self):
        f,j=self.fixture();f.apps[1]['NetworkSettings']['Networks'][B]['IPAMConfig']=None
        self.execute(f,j)

    def test_topology_ready_id_role_or_alias_plan_drift_before_effects(self):
        for key,value in (('id','9'*64),('role','api'),('aliases',['web'])):
            with self.subTest(key=key):
                f,j=self.fixture();j['endpointPlan'][0][key]=value;self.execute(f,j)

    def test_exact_reserved_stopped_legacy_handoff_recovery(self):
        f,j=self.fixture()
        with patch.object(runtime,'docker',side_effect=f.transport),patch.object(runtime,'container_infos',return_value=f.apps),patch.object(runtime,'write_json',side_effect=AssertionError('unexpected journal rewrite')):
            runtime_v2._handoff(f.c,ROOT,f.d,j)
        self.assertEqual(f.effects,[])

    def replacement(self,f,j):
        x=f.apps[-1];x['Id']='5'*64;spec=f.d['services']['postgres']
        x['Config']['Labels'].update(spec['labels'],**{'com.docker.compose.project.config_files':str(STAGE/'compose.json')});x['Config']['Image']=spec['image']
        ep=x['NetworkSettings']['Networks'][B];ep['DNSNames'][-1]=x['Id'][:12];ep['IPAMConfig']={'IPv4Address':'172.23.0.3'}
        j.update(preparedPostgres=x['Id'],ddlStarted=True,ddlComplete=True)

    def test_selected_postddl_replacement_uses_exact_id_without_ddl_replay(self):
        f,j=self.fixture();self.replacement(f,j);reached=self.execute(f,j,positive=True)
        self.assertEqual([x for x in reached if x!='journal'], [['up','-d','--no-deps','--no-build','--no-recreate','--wait','--wait-timeout','120','postgres'],'verify'])

    def test_prepared_postgres_id_drift_before_effects(self):
        f,j=self.fixture();self.replacement(f,j);j['preparedPostgres']='9'*64;self.execute(f,j)

    def test_selected_replacement_wrong_stage_before_effects(self):
        f,j=self.fixture();self.replacement(f,j);f.apps[-1]['Config']['Labels']['com.docker.compose.project.config_files']='/another/compose.json';self.execute(f,j)

    def test_running_legacy_before_first_handoff_is_admitted(self):
        f,j=self.fixture(ready=False)
        class FirstStop(Exception):pass
        def boundary(a,**kw):
            if a[0]=='stop':raise FirstStop()
            return f.transport(a,**kw)
        with patch.object(runtime,'docker',side_effect=boundary),patch.object(runtime,'container_infos',return_value=f.apps),patch.object(runtime,'write_json'):
            with self.assertRaises(FirstStop):runtime_v2._handoff(f.c,ROOT,f.d,j)
        self.assertEqual({x['role'] for x in j['endpointPlan']},{'postgres','api','web'})
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
