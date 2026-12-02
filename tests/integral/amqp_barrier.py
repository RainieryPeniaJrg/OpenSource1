"""AMQP0-9-1 transparent byte barrier. Lab-only; NEVER synthesizes frames."""
import socket,struct,threading,time

def exact(s,n):
    parts=[]
    while n:
        b=s.recv(n)
        if not b:raise EOFError()
        parts.append(b);n-=len(b)
    return b''.join(parts)

class AmqpBarrier:
    def __init__(self,listen,upstream,mode):
        assert mode in ('hold_ack','hold_confirm','pass')
        self.mode=mode;self.upstream=upstream;self.closed=threading.Event();self.release=threading.Event();self.held=threading.Event();self.records=[];self.sockets=[]
        self.server=socket.socket();self.server.bind((listen,0));self.server.listen(8);self.server.settimeout(.2);self.port=self.server.getsockname()[1]
        self.pending=[];self.pending_lock=threading.Lock()
        self.flush_thread=threading.Thread(target=self.flush,daemon=True);self.flush_thread.start()
        self.thread=threading.Thread(target=self.accept,daemon=True);self.thread.start()
    def flush(self):
        while not self.closed.is_set():
            if not self.release.wait(.05):continue
            with self.pending_lock:pending,self.pending=self.pending,[]
            for target,data in pending:
                if self.closed.is_set():return
                try:target.sendall(data)
                except OSError:pass
            time.sleep(.02)
    def accept(self):
        while not self.closed.is_set():
            try:client,_=self.server.accept()
            except socket.timeout:continue
            except OSError:return
            upstream=socket.create_connection(self.upstream,timeout=3);upstream.settimeout(None);self.sockets.extend([client,upstream])
            threading.Thread(target=self.connection,args=(client,upstream),daemon=True).start()
    def connection(self,client,upstream):
        try:
            handshake=exact(client,8)
            if handshake!=b'AMQP\x00\x00\x09\x01':raise ValueError('AMQP handshake required')
            upstream.sendall(handshake)
            threading.Thread(target=self.frames,args=(upstream,client,'broker'),daemon=True).start()
            self.frames(client,upstream,'client')
        except (OSError,EOFError,ValueError):pass
        finally:
            for s in (client,upstream):
                try:s.shutdown(socket.SHUT_RDWR)
                except OSError:pass
                s.close()
    def frames(self,source,target,direction):
        try:
            while not self.closed.is_set():
                header=exact(source,7);kind,channel,size=struct.unpack('!BHI',header)
                if size>2*1024*1024:raise ValueError('bounded frame required')
                payload=exact(source,size);end=exact(source,1)
                if end!=b'\xce':raise ValueError('bad frame terminator')
                method=struct.unpack('!HH',payload[:4]) if kind==1 and len(payload)>=4 else None
                record={'direction':direction,'kind':kind,'channel':channel,'method':method,'at':time.monotonic()}
                if method==(60,60):
                    n=payload[4];record['redelivered']=bool(payload[5+n+8]&1)
                should_hold=method==(60,80) and ((self.mode=='hold_ack' and direction=='client') or (self.mode=='hold_confirm' and direction=='broker'))
                record['held']=should_hold;self.records.append(record)
                if should_hold and not self.release.is_set():
                    with self.pending_lock:self.pending.append((target,header+payload+end))
                    self.held.set()
                    continue  # Keep forwarding unrelated protocol/heartbeat/close frames.
                if self.closed.is_set():return
                target.sendall(header+payload+end)
        except (OSError,EOFError,ValueError):pass
    def close(self):
        self.closed.set();self.server.close()
        for s in self.sockets:
            try:s.shutdown(socket.SHUT_RDWR)
            except OSError:pass
            s.close()
        self.thread.join(timeout=1)
    def __enter__(self):return self
    def __exit__(self,*a):self.close()
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
