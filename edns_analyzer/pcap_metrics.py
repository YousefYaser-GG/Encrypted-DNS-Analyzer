"""Optional true traffic volume summary from an actual lab-link packet capture.

Requires `tshark` (Wireshark CLI) and a real PCAP recorded on edns-host.
`frame.len` is captured frame length and includes link-level headers; it is NOT
DNS wire-message size. Any replayed/downstream/upstream traffic inside host
loopback is not part of this measurement.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import argparse
import csv
import io
import json
import subprocess


def parse_tshark_tsv(contents: str) -> dict:
    stats = defaultdict(lambda: {"frames": 0, "captured_frame_bytes": 0})
    for row in csv.reader(io.StringIO(contents), delimiter="\t"):
        if len(row) < 4:
            continue
        frame_len, protocol, tcp_ports, udp_ports = row[:4]
        try:
            length = int(frame_len)
        except ValueError:
            continue
        # Recognize historical same-port captures and the dedicated lab ports.
        tports = tcp_ports.split(",")
        uports = udp_ports.split(",")
        if protocol == "17" and {"1053", "11053"}.intersection(uports):
            label = "do53"
        elif protocol == "17" and {"8853", "18853"}.intersection(uports):
            label = "doq"
        elif protocol == "6" and {"8853", "18853"}.intersection(tports):
            label = "dot"
        elif protocol == "6" and {"8443", "18443"}.intersection(tports):
            label = "doh"
        else:
            label = "unclassified"
        stats[label]["frames"] += 1
        stats[label]["captured_frame_bytes"] += length
    return dict(stats)


def main():
    p = argparse.ArgumentParser(description="Summarize captured encrypted DNS traffic volume")
    p.add_argument("pcap", help="Path to an actual tcpdump PCAP")
    p.add_argument("--output", help="Write JSON to this path (otherwise print)")
    args = p.parse_args()
    if not Path(args.pcap).is_file():
        p.error("Packet capture not found")
    command = [
        "tshark", "-r", args.pcap, "-T", "fields",
        "-e", "frame.len", "-e", "ip.proto", "-e", "tcp.port", "-e", "udp.port",
        "-E", "separator=\t", "-E", "occurrence=a", "-E", "aggregator=,",
    ]
    try:
        completed = subprocess.run(command, capture_output=True, text=True, check=True)
    except FileNotFoundError:
        p.error("tshark is missing; install Wireshark CLI (sudo apt install tshark)")
    except subprocess.CalledProcessError as e:
        p.error(f"tshark failed: {e.stderr.strip()}")
    result = {
        "capture_file": str(Path(args.pcap).resolve()),
        "measurement": "link_frame_bytes_on_edns-host",
        "disclaimer": "Frame totals are not DNS payload lengths or packet-loss percentages.",
        "protocols": parse_tshark_tsv(completed.stdout),
    }
    output = json.dumps(result, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
    else:
        print(output)


if __name__ == "__main__":
    main()
