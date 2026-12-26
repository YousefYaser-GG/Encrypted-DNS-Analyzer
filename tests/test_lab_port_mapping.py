"""The isolated client and the existing resolver use separate port numbers."""
import asyncio
from pathlib import Path
import socket

import pytest

from edns_analyzer.config import load_config
from edns_analyzer.pcap_metrics import parse_tshark_tsv
from edns_analyzer.relay import LAB_TCP, LAB_UDP, open_relay

ROOT = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"


@pytest.mark.parametrize("profile", ["lab.yaml", "lab-controlled.yaml"])
def test_ports_match_lab_and_host(profile):
    client = load_config(ROOT / "config" / profile).endpoint("adguard")
    real = load_config(ROOT / "config" / "controlled.yaml").endpoint("adguard")
    assert client.address == client.doh_bootstrap == "10.77.0.1"
    assert client.tls_hostname == real.tls_hostname == "localhost"
    assert LAB_TCP == {client.dot_port: real.dot_port, client.doh_port: real.doh_port}
    assert LAB_UDP == {client.udp_port: real.udp_port, client.doq_port: real.doq_port}
    for ports in (LAB_TCP, LAB_UDP):
        assert set(ports).isdisjoint(ports.values())


def test_lab_frames_are_still_identified():
    rows = [
        "72\t17\t\t45772,11053",
        "112\t17\t\t18853,48944",
        "138\t6\t48022,18853\t",
        "213\t6\t18443,48444\t",
    ]
    summary = parse_tshark_tsv("\n".join(rows))
    assert set(summary) == {"do53", "doq", "dot", "doh"}
    assert all(info["frames"] == 1 for info in summary.values())


@pytest.mark.asyncio
async def test_udp_and_tcp_use_independent_upstream_ports():
    async def echo(reader, writer):
        try:
            writer.write(b"tcp:" + await reader.readexactly(4))
            await writer.drain()
        finally:
            writer.close()
            await writer.wait_closed()

    loop = asyncio.get_running_loop()
    server = await asyncio.start_server(echo, HOST, 0)
    async with server, asyncio.timeout(5):
        tcp_target = server.sockets[0].getsockname()[1]
        with socket.socket(type=socket.SOCK_DGRAM) as real, socket.socket(
            type=socket.SOCK_DGRAM
        ) as client:
            real.setblocking(False)
            client.setblocking(False)
            real.bind((HOST, 0))
            udp_target = real.getsockname()[1]
            async with open_relay(HOST, HOST, {0: udp_target}, {0: tcp_target}) as (udp, tcp):
                front = udp[0].downstream.get_extra_info("sockname")
                assert front[1] != udp_target
                await loop.sock_sendto(client, b"ping", front)
                payload, peer = await loop.sock_recvfrom(real, 64)
                await loop.sock_sendto(real, b"udp:" + payload, peer)
                assert await loop.sock_recvfrom(client, 64) == (b"udp:ping", front)
                port = tcp[0].sockets[0].getsockname()[1]
                assert port != tcp_target
                reader, writer = await asyncio.open_connection(HOST, port)
                try:
                    writer.write(b"ping")
                    await writer.drain()
                    assert await reader.readexactly(8) == b"tcp:ping"
                finally:
                    writer.close()
                    await writer.wait_closed()


@pytest.mark.asyncio
async def test_busy_udp_reports_listening_address():
    with socket.socket(type=socket.SOCK_DGRAM) as busy:
        busy.bind((HOST, 0))
        port = busy.getsockname()[1]
        with pytest.raises(OSError, match=f"Cannot bind UDP {HOST}:{port}"):
            async with open_relay(HOST, HOST, {port: 1053}, {}):
                pytest.fail("The relay should refuse a busy port")
