"""R-T18-01 entrypoint regression: orchestration double, not passing suite evidence."""
import sys,types,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import parte3_verify as proof

class GlobalEntrypointTests(unittest.TestCase):
    def test_all_runs_current_global_outside_child_serial_lock_not_pristine(self):
        with tempfile.TemporaryDirectory() as tmp:
            invoke=Mock(return_value=3)
            module=types.SimpleNamespace(run=invoke)
            with patch.dict(sys.modules,{'parte3_global':module}),patch.object(sys,'argv',['parte3_verify.py','--suite','all']),patch.object(proof,'SCRATCH',Path(tmp)),patch.object(proof,'EVIDENCE',Path(tmp)),patch.object(proof,'check_originals',return_value={'differences':[]}),patch.object(proof,'verify_preserved_baseline',return_value=0) as historical,patch.object(proof,'write_receipt'):
                code=proof.main()
            self.assertEqual(3,code,'all must propagate current local/external outcome, not placeholder2')
            invoke.assert_called_once()
            historical.assert_not_called()
            # A fresh process must be free to acquire standard serial.lock.
            import fcntl
            with (Path(tmp)/'serial.lock').open('a') as lock:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)

class GlobalEvidencePolicyTests(unittest.TestCase):
    def test_external_pending_cannot_be_global_pass(self):
        from parte3_global import status_for
        self.assertEqual(('LOCAL_PASSED_EXTERNAL_PENDING',3),status_for([{'status':'PASSED','exitCode':0}],[{'id':'legal','status':'PENDING'}],True,{'differences':[]}))
    def test_empty_or_failed_or_pending_local_gate_is_not_local_pass(self):
        from parte3_global import status_for
        for gates in ([],[{'status':'FAILED','exitCode':1}],[{'status':'PENDING','exitCode':0}]):
            with self.subTest(gates=gates):self.assertEqual(('LOCAL_FAILED',1),status_for(gates,[{'id':'legal'}],True,{'differences':[]}))
    def test_source_or_original_drift_is_not_local_pass(self):
        from parte3_global import status_for
        for same,differences in ((False,[]),(True,['frozen'])):
            self.assertEqual(('LOCAL_FAILED',1),status_for([{'status':'PASSED','exitCode':0}],[],same,{'differences':differences}))
    def test_corrupt_evidence_hash_fails_closed(self):
        from parte3_global import checked,ref
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'raw';p.write_text('UNIT actual bytes');reference=ref(p);p.write_text('changed')
            with self.assertRaises(RuntimeError):checked(reference)
    def test_retained_component_rejects_relevant_change_and_missing_file(self):
        import json
        from parte3_global import source_component,ref
        with tempfile.TemporaryDirectory() as tmp:
            a=Path(tmp)/'old.json';b=Path(tmp)/'current.json';a.write_text(json.dumps({'files':{'src/a.cs':{'sha256':'a'*64}}}))
            for files in ({'src/a.cs':{'sha256':'b'*64}},{}):
                b.write_text(json.dumps({'files':files}))
                with self.assertRaises(RuntimeError):source_component(ref(a),ref(b),('src/',))

if __name__=='__main__':unittest.main()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
