"""Owned-lab-only AMQP 0-9-1 pass-through and sanitized completion evidence.

The worker has one serial consumer; any client publish in the observation
window disqualifies completion, even on another channel. No body, SASL,
properties other than canonical MessageId, or arbitrary routing strings persist.
"""
import asyncio
import json
import os
from pathlib import Path
import re
import signal
import struct
import sys
import time

IMAGE = 'python@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df'
MAX_FRAME = 131072
MAX_BODY = 65536
PROTOCOL = b'AMQP\x00\x00\x09\x01'
EVENT_ID = re.compile(rb'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')


class WireError(ValueError):
    pass


async def read_frame(reader):
    try:
        header = await reader.readexactly(7)
    except asyncio.IncompleteReadError as error:
        if not error.partial:
            raise EOFError from None
        raise WireError('partial frame prefix') from None
    kind, channel, size = struct.unpack('!BHI', header)
    if (size + 8 > MAX_FRAME or kind not in (1, 2, 3, 8)
            or (kind == 8 and (size or channel)) or (kind in (2, 3) and not channel)):
        raise WireError('unsupported frame shape or capacity')
    try:
        tail = await asyncio.wait_for(reader.readexactly(size + 1), 10)
    except (asyncio.IncompleteReadError, TimeoutError):
        raise WireError('partial frame payload') from None
    if tail[-1] != 0xce:
        raise WireError('bad frame terminator')
    return kind, channel, tail[:-1], header + tail


def short(data, offset):
    if offset >= len(data) or offset + 1 + data[offset] > len(data):
        raise WireError('truncated short string')
    end = offset + 1 + data[offset]
    return data[offset + 1:end], end


def properties(data):
    if len(data) < 14:
        raise WireError('truncated content header')
    cls, weight, size, flags = struct.unpack_from('!HHQH', data)
    if cls != 60 or weight or flags & 3 or size > MAX_BODY:
        raise WireError('unsupported Basic content header')
    offset = 14
    message_id = None
    # Basic class properties in wire order. Skip the opaque field table.
    for i, kind in enumerate('sstbbssssBssss'):
        if not flags & (0x8000 >> i):
            continue
        if kind == 's':
            value, offset = short(data, offset)
            if i == 8 and EVENT_ID.fullmatch(value):
                message_id = value.decode('ascii')
        elif kind == 't':
            if offset + 4 > len(data):
                raise WireError('truncated field table length')
            offset += 4 + struct.unpack_from('!I', data, offset)[0]
        else:
            offset += 8 if kind == 'B' else 1
    if offset != len(data):
        raise WireError('invalid content property extent')
    return size, message_id


class Evidence:
    def __init__(self, limit=256):
        self.limit = limit
        self.serial = 0
        self.active = {}
        self.acks = []
        self.publishes = []
        self.fault = None

    def open(self):
        if len(self.active) >= 4 or self.serial >= self.limit:
            raise WireError('connection capacity')
        self.serial += 1
        self.active[self.serial] = ({}, {})  # channel content, (channel, tag) outstanding
        return self.serial

    def close(self, connection):
        self.active.pop(connection, None)

    def add(self, rows, value):
        if len(rows) >= self.limit:
            self.fault = 'evidence capacity'
        else:
            rows.append(value)

    def snapshot(self):
        return {'fault': self.fault, 'active': list(self.active), 'connections': self.serial,
                'acks': list(self.acks), 'publishes': list(self.publishes)}

    def frame(self, connection, client, kind, channel, data, now):
        pending, outstanding = self.active[connection]
        if kind == 1:
            if len(data) < 4:
                raise WireError('truncated method')
            method = struct.unpack_from('!HH', data)
            if not client and channel in pending:
                raise WireError('delivery content interrupted')
            if method in ((20, 10), (20, 40), (20, 41)):
                pending.pop(channel, None)
                for key in list(outstanding):
                    if key[0] == channel:
                        del outstanding[key]
            if client and method == (60, 40):
                self.add(self.publishes, now)
            elif not client and method in ((60, 50), (60, 71)):
                raise WireError('unexpected broker content method')
            elif not client and method == (60, 60):
                _, pos = short(data, 4)
                if not channel or len(data) < pos + 9 or data[pos + 8] & ~1:
                    raise WireError('invalid delivery')
                tag, redelivered = struct.unpack_from('!QB', data, pos)
                exchange, pos = short(data, pos + 9)
                route, pos = short(data, pos)
                if pos != len(data) or not tag or len(pending) + len(outstanding) >= self.limit or (channel, tag) in outstanding:
                    raise WireError('delivery extent, tag or capacity')
                pending[channel] = [tag, now, None, None, exchange == b'axion.ventas' and route == b'venta.realizada.v1', bool(redelivered)]
            elif client and method in ((60, 80), (60, 90), (60, 120)):
                if not channel or len(data) != 13:
                    raise WireError('invalid settlement method')
                tag, flags = struct.unpack_from('!QB', data, 4)
                if flags & ~(3 if method == (60, 120) else 1):
                    raise WireError('invalid settlement flags')
                multiple = method != (60, 90) and bool(flags & 1)
                for key, row in list(outstanding.items()):
                    ch, delivered_tag = key
                    if ch != channel or not (delivered_tag == tag or (multiple and (tag == 0 or delivered_tag < tag))):
                        continue
                    del outstanding[key]
                    if method == (60, 80):
                        self.add(self.acks, {**row, 'ackTag': tag, 'multiple': multiple, 'ackAt': now})
            return
        if client or kind == 8:
            return
        item = pending.get(channel)
        if item is None:
            raise WireError('content without Basic.Deliver')
        if kind == 2 and item[2] is None:
            item[2], item[3] = properties(data)
        elif kind == 3 and item[2] is not None and 0 < len(data) <= item[2]:
            item[2] -= len(data)
        else:
            raise WireError('invalid delivery content sequence')
        if item[2] == 0:
            tag, delivered, _, event, direct, redelivered = pending.pop(channel)
            outstanding[channel, tag] = {'connection': connection, 'channel': channel, 'tag': tag,
                'deliverAt': delivered, 'contentAt': now, 'eventId': event, 'directRoute': direct,
                'redelivered': redelivered}


def completion(state, event, boundary):
    """Return only a covered success ACK; reject observer faults and retry transfers."""
    if state['fault'] is not None:
        raise WireError('observer fault: ' + state['fault'])
    for row in state['acks']:
        if (row['eventId'] == event and row['directRoute'] and not row['redelivered']
                and boundary < row['deliverAt'] <= row['contentAt'] < row['ackAt']
                and not any(boundary < publish <= row['ackAt'] for publish in state['publishes'])):
            return row
    return None


async def serve(owner, run, source, peer_ip):
    os.umask(0o077)
    evidence = Evidence()
    tasks = set()

    async def splice(client, broker, conn, outbound):
        while True:
            kind, channel, data, wire = await read_frame(client)
            broker.write(wire)
            if outbound:
                await asyncio.wait_for(broker.drain(), 10)
            evidence.frame(conn, outbound, kind, channel, data, time.monotonic_ns())
            if not outbound:
                await asyncio.wait_for(broker.drain(), 10)

    async def handle(reader, writer):
        current = asyncio.current_task()
        if writer.get_extra_info('peername')[0] != peer_ip or len(tasks) >= 4:
            writer.close()
            return
        tasks.add(current)
        upstream = None
        conn = None
        pumps = []
        try:
            handshake = await asyncio.wait_for(reader.readexactly(8), 10)
            if handshake != PROTOCOL:
                raise WireError('wrong AMQP preamble')
            server, upstream = await asyncio.wait_for(asyncio.open_connection('rabbitmq', 5672, limit=MAX_FRAME), 5)
            conn = evidence.open()
            upstream.write(handshake)
            await asyncio.wait_for(upstream.drain(), 10)
            pumps = [asyncio.create_task(splice(r, w, conn, direction)) for r, w, direction in
                     ((reader, upstream, True), (server, writer, False))]
            done, _ = await asyncio.wait(pumps, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                error = task.exception()
                if isinstance(error, WireError):
                    raise error
                if error is not None and not isinstance(error, (EOFError, OSError)):
                    raise WireError('unexpected transport termination')
        except WireError as error:
            evidence.fault = str(error)  # internal bounded vocabulary, no wire data
        except asyncio.IncompleteReadError as error:
            if error.partial:
                evidence.fault = 'partial AMQP preamble'
        except (TimeoutError, OSError):
            # The original journey genuinely takes the broker down; failed dials
            # have no observations and cannot complete anything.
            if conn is not None:
                evidence.fault = 'connected transport timeout or failure'
        finally:
            for task in pumps:
                task.cancel()
            await asyncio.gather(*pumps, return_exceptions=True)
            if conn is not None:
                evidence.close(conn)
            for stream in (writer, upstream):
                if stream is not None:
                    stream.close()
            tasks.discard(current)

    stop = asyncio.Event()
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, stop.set)
    async with await asyncio.start_server(handle, '0.0.0.0', 5672, limit=MAX_FRAME, backlog=4):
        while not stop.is_set():
            stamp = {'owner': owner, 'run': run, 'source': source, 'at': time.monotonic_ns(), **evidence.snapshot()}
            tmp = Path('/state/snapshot.next')
            tmp.write_text(json.dumps(stamp))
            tmp.replace('/state/snapshot.json')
            try:
                await asyncio.wait_for(stop.wait(), .1)
            except TimeoutError:
                pass
    for task in tasks.copy():
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


if __name__ == '__main__':
    asyncio.run(serve(*sys.argv[1:]))
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
