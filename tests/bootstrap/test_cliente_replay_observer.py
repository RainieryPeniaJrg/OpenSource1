"""Independent synthetic wire vectors; never sent to a running broker."""
import asyncio
import struct
import unittest

from parte3.cliente_replay_observer import Evidence, WireError, completion, read_frame

EVENT = '40aeb54d-99e5-446c-aa12-38a75d0ac1f6'
OTHER = 'd21d52a9-7c82-4f48-9cc4-5e2573cb192f'


def delivery(e, conn, channel=1, tag=3, event=EVENT, at=10, size=0):
    e.frame(conn, False, 1, channel, b'\x00<\x00<\x01c'+struct.pack('!QB',tag,0)+b'\x0caxion.ventas\x12venta.realizada.v1',at)
    e.frame(conn, False, 2, channel, struct.pack('!HHQH',60,0,size,0x0080)+bytes([len(event)])+event.encode(),at+1)


def ack(e, conn, channel=1, tag=3, multiple=False, at=20):
    e.frame(conn, True, 1, channel, b'\x00<\x00P'+struct.pack('!QB',tag,multiple),at)


class ReplaySelection(unittest.TestCase):
    def test_wrong_event_tag_channel_connection_and_boundary(self):
        e=Evidence(); a=e.open(); b=e.open()
        delivery(e,a,event=OTHER); delivery(e,a,channel=2,tag=1,at=12)
        ack(e,a); ack(e,b,channel=2,tag=1); ack(e,a,channel=2,tag=2)
        self.assertIsNone(completion(e.snapshot(),EVENT,0))
        ack(e,a,channel=2,tag=1,at=21)
        self.assertIsNone(completion(e.snapshot(),EVENT,12))
        self.assertEqual((a,2,1),tuple(completion(e.snapshot(),EVENT,11)[k] for k in ('connection','channel','tag')))

    def test_multiple_ack_covers_only_same_channel_and_range(self):
        for tag in (2,0):
            with self.subTest(tag=tag):
                e=Evidence(); a=e.open(); delivery(e,a,tag=1);delivery(e,a,tag=3,at=12)
                ack(e,a,channel=2,tag=0,multiple=True);self.assertIsNone(completion(e.snapshot(),EVENT,0))
                ack(e,a,tag=tag,multiple=True)
                self.assertEqual(completion(e.snapshot(),EVENT,0)['tag'],1)
                self.assertEqual(len(e.snapshot()['acks']), 2 if tag==0 else 1)

    def test_retry_or_dlq_publish_invalidates_even_after_ack(self):
        for target in (b'axion.ventas.notificaciones.retry.1', b'axion.ventas.notificaciones.dlq'):
            with self.subTest(target=target):
                e=Evidence(); c=e.open();delivery(e,c)
                e.frame(c,True,1,2,b'\x00<\x00(\x00\x00\x00'+bytes([len(target)])+target+b'\x01',13)
                ack(e,c)
                self.assertIsNone(completion(e.snapshot(),EVENT,0))
                self.assertEqual(e.snapshot()['publishes'],[13])
                self.assertNotIn(target.decode(),str(e.snapshot()))

    def test_reconnect_does_not_inherit_delivery_tags(self):
        e=Evidence(); a=e.open(); delivery(e,a);e.close(a);b=e.open();ack(e,b)
        self.assertIsNone(completion(e.snapshot(),EVENT,0))
        delivery(e,b,at=25);ack(e,b,at=27)
        self.assertEqual(b,completion(e.snapshot(),EVENT,21)['connection'])

    def test_ack_requires_entire_content_and_never_saves_body(self):
        e=Evidence(); c=e.open(); delivery(e,c,size=5)
        e.frame(c,False,3,1,b'abc',12); ack(e,c)
        self.assertIsNone(completion(e.snapshot(),EVENT,0))
        e.frame(c,False,3,1,b'de',21); ack(e,c,at=22)
        self.assertEqual(completion(e.snapshot(),EVENT,0)['ackAt'],22)
        self.assertNotIn('abcde',str(e.snapshot()))

    def test_truncated_header_and_capacity_fail_closed(self):
        e=Evidence(limit=1); a=e.open();delivery(e,a);ack(e,a);delivery(e,a,tag=4,at=21);ack(e,a,tag=4,at=23)
        with self.assertRaises(WireError): completion(e.snapshot(),EVENT,0)
        e=Evidence();a=e.open()
        with self.assertRaises(WireError): e.frame(a,False,2,1,b'\x00',10)
        e=Evidence(limit=1); a=e.open(); delivery(e,a)
        with self.assertRaises(WireError): delivery(e,a,tag=4,at=21)


class FrameReader(unittest.IsolatedAsyncioTestCase):
    async def test_fragmented_frame_reads_exactly_one_and_retains_next(self):
        r=asyncio.StreamReader(); frame=b'\x01\x00\x01\x00\x00\x00\x04\x00<\x00P\xce'; task=asyncio.create_task(read_frame(r))
        for b in frame[:-1]:
            r.feed_data(bytes([b])); await asyncio.sleep(0)
            self.assertFalse(task.done())
        heartbeat=b'\x08\x00\x00\x00\x00\x00\x00\xce';r.feed_data(frame[-1:]+heartbeat)
        self.assertEqual((1,1,b'\x00<\x00P',frame),await task)
        self.assertEqual((8,0,b'',heartbeat),await read_frame(r))

    async def test_rejects_bad_end_oversize_and_partial_eof(self):
        for wire in (b'\x08\x00\x00\x00\x00\x00\x00\x00',b'\x03\x00\x01\xff\xff\xff\xff',b'\x01\x00'):
            with self.subTest(wire=wire):
                r=asyncio.StreamReader();r.feed_data(wire);r.feed_eof()
                with self.assertRaises(WireError):await read_frame(r)
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
