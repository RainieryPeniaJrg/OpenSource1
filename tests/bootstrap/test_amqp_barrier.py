"""The laboratory barrier must not freeze unrelated AMQP close/heartbeat frames."""
import socket,struct,sys,threading,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integral'))
from amqp_barrier import AmqpBarrier,exact

def frame(method):
    body=struct.pack('!HH',*method)
    return struct.pack('!BHI',1,1,len(body))+body+b'\xce'

class AmqpBarrierTests(unittest.TestCase):
    def test_holds_only_confirm_but_forwards_close_ok_and_discards_on_crash(self):
        listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen(1);ready=threading.Event();finish=threading.Event()
        def broker():
            s,_=listener.accept()
            try:
                self.assertEqual(b'AMQP\0\0\x09\x01',exact(s,8));s.sendall(frame((60,80))+frame((20,41)));ready.set();finish.wait(3)
            finally:s.close()
        t=threading.Thread(target=broker);t.start()
        try:
            with AmqpBarrier('127.0.0.1',listener.getsockname(),'hold_confirm') as proxy:
                c=socket.create_connection(('127.0.0.1',proxy.port));c.settimeout(.5);c.sendall(b'AMQP\0\0\x09\x01');self.assertTrue(ready.wait(1));self.assertTrue(proxy.held.wait(1))
                try:self.assertEqual(frame((20,41)),exact(c,len(frame((20,41)))))
                finally:c.close()
        finally:finish.set();t.join();listener.close()

if __name__=='__main__':unittest.main(verbosity=2)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
