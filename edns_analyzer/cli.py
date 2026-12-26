"""Command-line entry point for reproducible experiments."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from dataclasses import replace
from .config import load_config
from .report import build_report
from .runner import run_suite
from .transport import SUPPORTED, perform_query


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="edns", description="Encrypted DNS Performance & Reliability Analyzer"
    )
    sub = p.add_subparsers(dest="command", required=True)
    for command in ("smoke", "network", "servers", "concurrency"):
        q = sub.add_parser(command)
        q.add_argument("--config", default="config/default.yaml")
        q.add_argument("--server", default="adguard")
        q.add_argument("--protocols", nargs="+", default=list(SUPPORTED), choices=SUPPORTED)
        if command != "smoke":
            q.add_argument(
                "--connection-mode",
                choices=["fresh", "reused"],
                default=None
            )
            q.add_argument("--count", type=int, help="Queries per server and protocol (per level)")
            q.add_argument("--workers", type=int, default=1)
            q.add_argument("--scenario", default="baseline")
            if command == "network":
                q.add_argument("--added-rtt-ms", type=float, default=None)
                q.add_argument("--loss-pct", type=float, default=None)
            q.add_argument("--output", default="results")
    rep = sub.add_parser("report", help="Create charts and offline HTML for a saved run")
    rep.add_argument("run_dir")
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.command == "report":
        report = build_report(args.run_dir)
        print(f"Report: {report}")
        return 0
    try:
        settings = load_config(args.config)
        if getattr(args, "connection_mode", None) is not None:
            settings = replace(
            settings,
            connection_mode=args.connection_mode
        )
        if args.command == "smoke":
            ep = settings.endpoint(args.server)
            all_passed = True
            for protocol in args.protocols:
                result = perform_query(
                    ep, protocol, settings.query_names[0], qtype=settings.query_type,
                    timeout=settings.timeout_seconds, expected_ipv4=settings.expected_ipv4
                )
                all_passed = all_passed and result.success
                label = "PASS" if result.success else "FAIL"
                print(
                    f"[{label}] {protocol:5s} {result.latency_ms:9.2f} ms "
                    f"rcode={result.rcode or '-':7s} answers={result.answer_count} {result.error}"
                )
            return 0 if all_passed else 2
        out = run_suite(
            settings,
            args.command,
            server=args.server,
            count=args.count,
            workers=args.workers,
            scenario=args.scenario,
            protocols=args.protocols,
            output_root=args.output,
            added_rtt_ms=getattr(args, "added_rtt_ms", None),
            loss_pct=getattr(args, "loss_pct", None),
        )
        print(f"\nRaw measurements: {out/'raw.csv'}")
        print(f"Summary: {out/'summary.csv'}")
        print(f"Offline report: {build_report(out)}")
        return 0
    except (ValueError, FileNotFoundError, PermissionError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
