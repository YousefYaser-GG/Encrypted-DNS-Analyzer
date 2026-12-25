"""Loopback-to-veth relay for a completely separate Linux network namespace.

The user's existing AdGuard remains bound to 127.0.0.1 and untouched.
This relay only listens on the lab veth IP, never 0.0.0.0.
A distinct persistent upstream UDP socket is allocated per source endpoint;
this is required for QUIC connection identifiers and source-port continuity.
"""
from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass
import time


class UpstreamUDP(asyncio.DatagramProtocol):
    def __init__(self, callback):
        self.callback = callback

    def datagram_received(self, data, _addr):
        self.callback(data)


@dataclass
class Session:
    transport: asyncio.DatagramTransport
    touched: float


class LabUDP(asyncio.DatagramProtocol):
    def __init__(self, upstream_host: str, port: int):
        self.upstream_host = upstream_host
        self.port = port
        self.downstream = None
        self.sessions: dict[tuple[str, int], Session] = {}
        self.pending: dict[tuple[str, int], asyncio.Task] = {}
        self.buffers: dict[tuple[str, int], list[bytes]] = {}

    def connection_made(self, transport):
        self.downstream = transport

    def datagram_received(self, data, address):
        key = tuple(address)
        old = self.sessions.get(key)
        if old:
            old.touched = time.monotonic()
            old.transport.sendto(data)
            return
        # First packet and any packets arriving during socket establishment
        # are queued rather than dropped. QUIC often sends multiple Initials.
        task = self.pending.get(key)
        if task:
            self.buffers[key].append(data)
            return
        task = asyncio.create_task(self._new_session(key, data))
        self.buffers[key] = []
        self.pending[key] = task

    async def _new_session(self, key, first):
        loop = asyncio.get_running_loop()
        try:
            transport, _ = await loop.create_datagram_endpoint(
                lambda: UpstreamUDP(lambda packet: self.downstream.sendto(packet, key)),
                remote_addr=(self.upstream_host, self.port),
            )
            self.sessions[key] = Session(transport, time.monotonic())
            transport.sendto(first)
            # Wait for additional datagrams that arrived while socket opened.
            for packet in self.buffers.get(key, []):
                transport.sendto(packet)
        finally:
            self.pending.pop(key, None)
            self.buffers.pop(key, None)

    def sweep(self):
        now = time.monotonic()
        for key, session in list(self.sessions.items()):
            if now - session.touched > 120:
                session.transport.close()
                del self.sessions[key]


async def relay_tcp(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, port: int, host: str):
    try:
        upstream_reader, upstream_writer = await asyncio.open_connection(host, port)
    except OSError:
        writer.close()
        await writer.wait_closed()
        return

    async def copy(src, dst):
        try:
            while data := await src.read(65536):
                dst.write(data)
                await dst.drain()
        except (ConnectionError, OSError, asyncio.CancelledError):
            pass

    tasks = [asyncio.create_task(copy(reader, upstream_writer)),
             asyncio.create_task(copy(upstream_reader, writer))]
    done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    writer.close()
    upstream_writer.close()
    await asyncio.gather(writer.wait_closed(), upstream_writer.wait_closed(), return_exceptions=True)


async def serve(listen: str, upstream: str, ports: list[int]):
    loop = asyncio.get_running_loop()
    udp_servers = []
    tcp_servers = []
    protocols: list[LabUDP] = []
    for port in ports:
        protocol = LabUDP(upstream, port)
        transport, _ = await loop.create_datagram_endpoint(
            lambda p=protocol: p, local_addr=(listen, port)
        )
        udp_servers.append(transport)
        protocols.append(protocol)
        server = await asyncio.start_server(
            lambda r, w, p=port: relay_tcp(r, w, p, upstream), listen, port
        )
        tcp_servers.append(server)
    print(f"DNS lab relay {listen} -> {upstream}, TCP/UDP ports {ports}", flush=True)
    try:
        while True:
            await asyncio.sleep(10)
            for protocol in protocols:
                protocol.sweep()
    finally:
        for transport in udp_servers:
            transport.close()
        for server in tcp_servers:
            server.close()
            await server.wait_closed()


def main():
    ap = argparse.ArgumentParser(description="Isolated veth-to-loopback DNS relay")
    ap.add_argument("--listen", default="10.77.0.1")
    ap.add_argument("--upstream", default="127.0.0.1")
    ap.add_argument("--ports", type=int, nargs="+", default=[1053, 8443, 8853])
    args = ap.parse_args()
    try:
        asyncio.run(serve(args.listen, args.upstream, args.ports))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
