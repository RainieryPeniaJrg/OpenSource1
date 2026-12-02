"""UNIT policy, not retained or current installation execution evidence."""
import copy,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import parte3_global as g

class RetainedLocalGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.raw=self.root/'log';self.raw.write_text('UNIT raw actual bytes')
        files={'src/api.cs':{'sha256':'a'*64},'scripts/parte3/runtime.py':{'sha256':'b'*64},'scripts/parte3_global.py':{'sha256':'c'*64}}
        self.old=self.root/'source.json';self.old.write_text(json.dumps({'files':files,'missing':[]}));self.current=g.ref(self.old)
        self.command=['python3','tests/integral/test_journey.py']
        self.gate={'id':'integral-journey','status':'PASSED','exitCode':0,'command':self.command,'receipts':[g.ref(self.raw)],'identities':[{'name':'UNIT journey','outcome':'Passed'}]}
        self.prior={'scope':'Current candidate LOCAL execution + UNIT fixture','sourceBefore':g.ref(self.old),'sourceAfter':g.ref(self.old),'sourceUnchanged':True,'originalIntegrity':{'differences':[]},'gates':[self.gate]}
    def invoke(self):
        p=self.root/'prior.json';p.write_text(json.dumps(self.prior));return g.retained_local_gate(g.ref(p),self.current,'integral-journey',self.command)
    def test_same_epoch_valid_records_original_receipt_not_rerun(self):
        result=self.invoke();self.assertIn('reusedFrom',result)
    def test_relevant_source_change_rejected(self):
        records=json.loads(self.old.read_text());records['files']['scripts/parte3/runtime.py']['sha256']='d'*64
        p=self.root/'changed.json';p.write_text(json.dumps(records));self.current=g.ref(p)
        with self.assertRaises(RuntimeError):self.invoke()
    def test_foreign_execution_epoch_rejected(self):
        self.prior['sourceAfter']={'path':str(self.root/'foreign'),'sha256':'0'*64}
        with self.assertRaises(RuntimeError):self.invoke()
    def test_raw_corrupt_rejected(self):
        self.raw.write_text('corrupt')
        with self.assertRaises(RuntimeError):self.invoke()
    def test_failed_gate_cannot_be_reused(self):
        self.gate['exitCode']=1
        with self.assertRaises(RuntimeError):self.invoke()
    def test_command_identity_change_rejected(self):
        self.command=['python3','another-command']
        with self.assertRaises(RuntimeError):self.invoke()
    def test_installation_always_requires_its_own_affected_execution(self):
        self.gate['id']='installation-audit-portability'
        p=self.root/'prior.json';p.write_text(json.dumps(self.prior))
        with self.assertRaises(RuntimeError):g.retained_local_gate(g.ref(p),self.current,self.gate['id'],self.command)

class ColdCopyNetworkTests(unittest.TestCase):
    def test_owned_copy_network_uses_collision_checked_explicit_subnet(self):
        sys.path.insert(0,str(ROOT/'tests/integral'))
        import test_upgrade_copy as upgrade
        with patch.object(upgrade.runtime,'choose_subnet',return_value='10.240.7.0/24') as choose,patch.object(upgrade.runtime,'docker') as docker:
            upgrade.create_copy_network('UNIT-owned','cold',internal=True)
            choose.assert_called_once();self.assertIn('--subnet',docker.call_args.args[0]);self.assertIn('10.240.7.0/24',docker.call_args.args[0])

if __name__=='__main__':unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
