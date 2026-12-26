"""The three experiment families use one controlled transport execution engine."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
import itertools
import os
import json
import platform
import random
import subprocess
import uuid

import pandas as pd
import dns
import socket
import ssl
import httpx2
import dns.query
import dns.quic

from aioquic.quic.configuration import QuicConfiguration
from contextlib import contextmanager
from . import doh_tcp
from .config import Settings
from .netem_check import verify_path
from .metrics import summarize
from .transport import SUPPORTED, QueryResult, perform_query
from .network_scenarios import PRESETS, create_custom

def _run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid.uuid4().hex[:5]

@contextmanager
def _open_connection(endpoint, protocol, timeout):

    if protocol == "do53":
        yield None

    elif protocol == "dot":
        context = ssl.create_default_context(
            cafile=str(endpoint.cert_path)
        )

        with socket.create_connection(
            (endpoint.address, endpoint.dot_port),
            timeout=timeout,
        ) as raw_socket:

            with context.wrap_socket(
                raw_socket,
                server_hostname=endpoint.tls_hostname,
            ) as tls_socket:

                tls_socket.setblocking(False)
                yield tls_socket

    elif protocol == "doh":
        context = ssl.create_default_context(
            cafile=str(endpoint.cert_path)
        )

        transport = dns.query._HTTPTransport(
            local_address=None,
            http1=False,
            http2=True,
            verify=context,
            local_port=0,
            bootstrap_address=endpoint.doh_bootstrap or endpoint.address,
            resolver=None,
            family=socket.AF_UNSPEC,
        )

        with httpx2.Client(
            http2=True,
            http1=False,
            verify=context,
            transport=transport,
            timeout=timeout,
            trust_env=False,
        ) as client:
            yield client

    elif protocol == "doq":
        configuration = QuicConfiguration(
            is_client=True,
            alpn_protocols=["doq"],
            server_name=endpoint.tls_hostname,
            verify_mode=ssl.CERT_REQUIRED,
        )

        configuration.load_verify_locations(
            cafile=str(endpoint.cert_path)
        )

        with dns.quic.SyncQuicManager(
            conf=configuration,
            verify_mode=ssl.CERT_REQUIRED,
            server_name=endpoint.tls_hostname,
        ) as manager:

            connection = manager.connect(
                endpoint.address,
                port=endpoint.doq_port,
        )

            yield connection

    else:
        raise ValueError(f"Unsupported protocol: {protocol}")

def _once(args: tuple) -> QueryResult:
    return perform_query(*args[:3], **args[3])

def _fresh_row(job, tcp):
    if job[1] == "doh" and tcp != "default":
        return doh_tcp.fresh(job, perform_query, tcp)
    return _once(job).to_dict()


def _run_reused_jobs(jobs, tcp="default"):
    if jobs[0][1] == "doh" and tcp != "default":
        return doh_tcp.reused(jobs, perform_query, tcp)

    endpoint, protocol, _, kwargs = jobs[0]

    results = []

    with _open_connection(
        endpoint,
        protocol,
        kwargs["timeout"],
    ) as connection:

        for endpoint, protocol, domain, kwargs in jobs:

            result = perform_query(
                endpoint,
                protocol,
                domain,
                **kwargs,
                connection=connection,
                connection_mode="reused",
            )

            results.append(result.to_dict())

    return results

def batch(
    settings: Settings,
    *,
    experiment: str,
    scenario: str,
    servers: list[str],
    protocols: list[str],
    count: int,
    workers: int,
    doh_tcp_mode: str | None = None,
) -> list[dict]:
    """Run exactly count queries PER server and transport, randomized but reproducible."""
    tcp = doh_tcp.policy(doh_tcp_mode) if "doh" in protocols else "default"
    rng = random.Random(settings.shuffle_seed)
    jobs = []
    for label, protocol in itertools.product(servers, protocols):
        endpoint = settings.endpoint(label)
        for i in range(count):
            domain = settings.query_names[i % len(settings.query_names)]
            kwargs = dict(
                qtype=settings.query_type,
                timeout=settings.timeout_seconds,
                expected_ipv4=settings.expected_ipv4,
                experiment=experiment,
                scenario=scenario,
                iteration=i + 1,
                workers=workers,
            )
            jobs.append((endpoint, protocol, domain, kwargs))
    rng.shuffle(jobs)
    started = perf_counter()
    results = []
    with ThreadPoolExecutor(max_workers=workers) as pool:

        if settings.connection_mode == "fresh":

            futures = [
                pool.submit(_fresh_row, job, tcp)
                for job in jobs
            ]

            for f in as_completed(futures):
                results.append(f.result())

        else:

            grouped = {}

            for job in jobs:
                key = (job[0].label, job[1])
                grouped.setdefault(key, []).append(job)

            futures = []

            for group in grouped.values():

                active_workers = min(workers, len(group))

                chunks = [
                    group[i::active_workers]
                    for i in range(active_workers)
                ]

                for chunk in chunks:
                    futures.append(
                        pool.submit(_run_reused_jobs, chunk, tcp)
                    )

            for f in as_completed(futures):
                results.extend(f.result())

    wall = perf_counter() - started
    # A group-specific QPS needs its own wall window. The randomized mixed-protocol
    # run has one shared wall interval; QPS per protocol cannot be inferred from it.
    # Do not pretend each protocol achieved successes / this common denominator.
    for r in results:
        if r["protocol"] == "doh":
            r["doh_tcp_policy"] = tcp
        r["scenario_elapsed_seconds"] = round(wall, 6)
    return sorted(results, key=lambda r: (r["server"], r["protocol"], r["iteration"]))


def _env_metadata() -> dict:
    def cmd(*args: str) -> str:
        try:
            return subprocess.run(args, text=True, capture_output=True, timeout=3, check=False).stdout.strip()[:5000]
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return "unavailable"
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "dnspython": dns.__version__,
        "uname": cmd("uname", "-a"),
        "netem_client": cmd("tc", "qdisc", "show", "dev", "edns-ns"),
        "netem_host": cmd("tc", "qdisc", "show", "dev", "edns-host"),
    }


def run_suite(
    settings: Settings,
    kind: str,
    *,
    server: str = "adguard",
    count: int | None = None,
    workers: int = 1,
    scenario: str = "baseline",
    protocols: list[str] | None = None,
    output_root: str | Path = "results",
    added_rtt_ms: float | None = None,
    loss_pct: float | None = None,
) -> Path:

    if kind not in {"network", "servers", "concurrency"}:
        raise ValueError("kind must be network, servers, or concurrency")
    # Research integrity: never allow a delay/loss scenario label unless the
    # dedicated client network interface actually has a NetEm qdisc applied.

    network_impairment = None

    if kind == "network":

        if scenario == "custom":

            if type(added_rtt_ms) not in (int, float):
                raise ValueError("Custom scenario requires numeric RTT")

            if type(loss_pct) not in (int, float):
                raise ValueError("Custom scenario requires numeric loss")

            selected_scenario = create_custom(
                added_rtt_ms,
                loss_pct,
            )

            network_impairment = selected_scenario.to_metadata()

        elif scenario in PRESETS:

            selected_scenario = PRESETS[scenario]

            if (
                added_rtt_ms is not None
                and added_rtt_ms != selected_scenario.added_rtt_ms
            ):
                raise ValueError("RTT does not match selected preset")

            if (
                loss_pct is not None
                and loss_pct != selected_scenario.loss_pct
            ):
                raise ValueError("Loss does not match selected preset")

            network_impairment = selected_scenario.to_metadata()

        elif scenario == "baseline":

            if added_rtt_ms is not None or loss_pct is not None:
                raise ValueError("Use custom mode for explicit RTT and loss")

        else:
            raise ValueError(f"Unknown network scenario: {scenario}")

    elif added_rtt_ms is not None or loss_pct is not None:
        raise ValueError("Network settings require a network experiment")

    selected = protocols or list(SUPPORTED)
    invalid = set(selected).difference(SUPPORTED)
    if invalid:
        raise ValueError(f"Unknown protocol(s): {invalid}")
    if workers <= 0 or (count is not None and count <= 0):
        raise ValueError("count/workers must be positive")
    if kind == "servers" and len(settings.endpoints) < 2:
        raise ValueError(
            "Server comparison requires 2 enabled, functioning servers. "
            "Start dnsproxy and enable its profile in config/controlled.yaml."
        )
    server_labels = list(settings.endpoints) if kind == "servers" else [server]
    if kind != "servers":
        settings.endpoint(server)

    n = count if count is not None else settings.repetitions

    levels = (
        settings.concurrency_levels
        if kind == "concurrency"
        else (workers,)
    )

    if kind == "concurrency" and n < max(levels):

        raise ValueError(
            f"Need at least {max(levels)} queries "
            f"per protocol per level, got {n}."
        )

    verified = None
    if network_impairment is not None:
        endpoint = settings.endpoint(server)
        if endpoint.address != "10.77.0.1" or endpoint.doh_bootstrap not in (None, "10.77.0.1"):
            raise ValueError("Network scenarios require the dedicated lab relay at 10.77.0.1")
        verified = verify_path(network_impairment)

    tcp = doh_tcp.policy() if "doh" in selected else None
    root = Path(output_root) / f"{kind}_{_run_id()}"

    root.mkdir(parents=True, exist_ok=False)

    results: list[dict] = []


    for w in levels:
        for label in server_labels:
            for transport in selected:
                # Individual timed batches prevent a shared wall-clock denominator
                # from being mislabeled as each protocol's QPS.
                batch_started = datetime.now(
                    timezone.utc
                ).isoformat(timespec="milliseconds")

                batch_rows = batch(
                    settings,
                    experiment=kind,
                    scenario=scenario if kind != "concurrency" else f"concurrency_{w}",
                    servers=[label],
                    protocols=[transport],
                    count=n,
                    workers=w,
                )
                batch_finished = datetime.now(
                    timezone.utc
                ).isoformat(timespec="milliseconds")

                for row in batch_rows:

                    row["batch_started_utc"] = batch_started

                    row["batch_finished_utc"] = batch_finished

                results.extend(batch_rows)
                passed = sum(bool(r["success"]) for r in batch_rows)
                print(f"  {kind:11s} {label:9s} {transport:4s} workers={w:<3d} {passed}/{n} successful")
    df = pd.DataFrame(results)
    df.to_csv(root / "raw.csv.tmp", index=False)
    summary = summarize(df)
    if tcp is not None:
        summary.loc[summary["protocol"] == "doh", "doh_tcp_policy"] = tcp
    summary.to_csv(root / "summary.csv", index=False)
    metadata = {
        "project": "Encrypted DNS Performance & Reliability Analyzer",
        "suite_id": os.environ.get("EDNS_SUITE_ID", ""),
        "run_id": root.name,
        "kind": kind,
        "scenario": scenario,
        "network_impairment": network_impairment,
        "source_configuration": str(settings.source),
        "query_names": list(settings.query_names),
        "query_type": settings.query_type,
        "expected_ipv4": settings.expected_ipv4,
        "timeout_seconds": settings.timeout_seconds,
        "attempts_per_protocol_per_level": n,
        "concurrency_levels": list(levels),
        "protocols": selected,
        "servers": server_labels,
        "connection_policy": (
            "fresh client transport connection for every query"
            if settings.connection_mode == "fresh"
            else "reused connection per worker"
        ),
        "tls_validation": "on; supplied local certificate used as trust anchor",
        "data_kind": "MEASURED (never synthetic)",
        "methodological_limits": [
            (
                "Client-included handshake time; not a persistent connection benchmark"
                if settings.connection_mode == "fresh"
                else "Connection setup may be excluded from individual query latency but is included in batch elapsed time"
            ),
            "Observed QPS includes client computation and cannot establish absolute server capacity",
            "DNS payload bytes do not measure link-layer or encrypted wire overhead",
            "Cache and upstream must be held constant for causal interpretation",
            "WSL scheduling and local relay may affect latency distributions",
        ],
        "doh_tcp_policy": tcp,
        "environment": _env_metadata(),
    }
    if verified is not None:
        metadata["network_mode"] = os.environ.get("EDNS_NETWORK_MODE", "")
        metadata["network_job_id"] = os.environ.get("EDNS_JOB_ID", "")
        metadata["network_verification"] = {
            side: verified[side] for side in ("host", "client")
        }
        for field in ("netem_host", "netem_client"):
            metadata["environment"][field] = verified[field]
    (root / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    (root / "raw.csv.tmp").replace(root / "raw.csv")
    return root
