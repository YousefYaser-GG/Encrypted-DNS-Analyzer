"""Direct in-process relay tests; no special Linux network privileges required."""
import asyncio
import socket
import pytest

from edns_analyzer.relay import LabUDP, relay_tcp


@pytest.mark.asyncio
async def test_udp_relay_handles_bidirectional_data():
    class Upstream(asyncio.DatagramProtocol):
        def connection_made(self, transport):
            self.transport = transport
        def datagram_received(self, data, address):
            self.transport.sendto(b"reply:" + data, address)
    loop = asyncio.get_running_loop()
    upstream, _ = await loop.create_datagram_endpoint(Upstream, local_addr=("127.0.0.1", 0))
    upport = upstream.get_extra_info("sockname")[1]
    protocol = LabUDP("127.0.0.1", upport)
    downstream, _ = await loop.create_datagram_endpoint(lambda: protocol, local_addr=("127.0.0.1", 0))
    downport = downstream.get_extra_info("sockname")[1]
    got = loop.create_future()
    class Client(asyncio.DatagramProtocol):
        def datagram_received(self, data, _addr):
            if not got.done(): got.set_result(data)
    client, _ = await loop.create_datagram_endpoint(Client, local_addr=("127.0.0.1", 0))
    try:
        client.sendto(b"ping", ("127.0.0.1", downport))
        assert await asyncio.wait_for(got, 3) == b"reply:ping"
    finally:
        for sess in protocol.sessions.values(): sess.transport.close()
        client.close()
        downstream.close()
        upstream.close()


@pytest.mark.asyncio
async def test_tcp_relay_bidirectional_exchange():
    async def server_echo(reader, writer):
        data = await reader.readexactly(5)
        writer.write(b"world" if data == b"hello" else b"bad")
        await writer.drain()
        writer.close()
        await writer.wait_closed()
    upstream = await asyncio.start_server(server_echo, "127.0.0.1", 0)
    upstream_port = upstream.sockets[0].getsockname()[1]
    gateway = await asyncio.start_server(
        lambda reader, writer: relay_tcp(reader, writer, upstream_port, "127.0.0.1"),
        "127.0.0.1", 0,
    )
    gateway_port = gateway.sockets[0].getsockname()[1]
    try:
        reader, writer = await asyncio.open_connection("127.0.0.1", gateway_port)
        writer.write(b"hello")
        await writer.drain()
        assert await asyncio.wait_for(reader.readexactly(5), 3) == b"world"
        writer.close()
        await writer.wait_closed()
    finally:
        gateway.close()
        upstream.close()
        await gateway.wait_closed()
        await upstream.wait_closed()
