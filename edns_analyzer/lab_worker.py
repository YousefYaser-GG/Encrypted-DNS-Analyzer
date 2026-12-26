"""Local-only GUI job bridge for privileged network experiments.

Launch in an interactive Ubuntu terminal, not as root. sudo authentication is
requested in that terminal only. The GUI cannot run arbitrary shell commands.
Network inputs are restricted to a fixed script and a fixed controlled fixture
configuration. It never edits host DNS, lo, eth0, certificates or credentials.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import time
from threading import Event, Thread
from datetime import datetime, timezone

from .network_scenarios import (
    get_preset,
    create_custom,
)

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "results" / ".lab_jobs"
HEARTBEAT = STATE / "worker.json"
REQUEST = STATE / "request.json"
STATUS = STATE / "status.json"
LOG = STATE / "latest.log"
ALLOWED_COUNTS = (5, 10, 20, 30)

ALLOWED_MODES = (
    "full",
    "preset",
    "custom",
)

def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def atomic_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def normalize_request(payload: dict) -> dict:
    """Validate bounded network experiment requests."""

    if not isinstance(payload, dict):
        raise ValueError("Invalid request")

    if payload.get("experiment") != "network":
        raise ValueError("Only network experiments are supported")

    count = payload.get("count")

    if type(count) is not int or count not in ALLOWED_COUNTS:
        raise ValueError(f"Query count must be one of {ALLOWED_COUNTS}")

    job_id = payload.get("id")

    if (
        not isinstance(job_id, str)
        or not job_id.isalnum()
        or len(job_id) > 40
    ):
        raise ValueError("Invalid job id")

    normalized = {
        "experiment": "network",
        "count": count,
        "id": job_id,
    }

    mode = payload.get("mode", "full")

    if mode not in ALLOWED_MODES:
        raise ValueError("Invalid network mode")

    if "mode" in payload:
        normalized["mode"] = mode

    if mode == "preset":

        name = payload.get("scenario")

        if not isinstance(name, str):
            raise ValueError("Invalid preset name")

        scenario = get_preset(name)

        normalized["scenario"] = scenario.name

    elif mode == "custom":

        rtt = payload.get("added_rtt_ms")
        loss = payload.get("loss_pct")

        if type(rtt) not in (int, float):
            raise ValueError("RTT must be numeric")

        if type(loss) not in (int, float):
            raise ValueError("Packet loss must be numeric")

        scenario = create_custom(rtt, loss)

        normalized["added_rtt_ms"] = scenario.added_rtt_ms
        normalized["loss_pct"] = scenario.loss_pct

    return normalized

def enqueue_network(
    count: int, *, mode: str = "full", scenario: str | None = None,
    added_rtt_ms: float | None = None, loss_pct: float | None = None,
    cache_mode: str = "existing", connection_mode: str = "fresh",
) -> str:
    """Serialize submission across dashboard sessions. Keep the worker's validation."""
    from uuid import uuid4
    import fcntl

    request = {"experiment": "network", "count": count, "id": uuid4().hex[:12], "mode": mode}
    request.update(cache_mode=cache_mode, connection_mode=connection_mode)
    if scenario is not None:
        request["scenario"] = scenario
    if added_rtt_ms is not None:
        request["added_rtt_ms"] = added_rtt_ms
    if loss_pct is not None:
        request["loss_pct"] = loss_pct
    job = normalize_job(request)
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / "submit.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        hb = read_json(HEARTBEAT)
        if not hb or time.time() - float(hb.get("timestamp", 0)) > 7:
            raise RuntimeError("Network lab worker is not running")
        if read_json(STATUS).get("state") in {"queued", "running"} or REQUEST.exists():
            raise RuntimeError("A network experiment is already queued or running")
        atomic_json(STATUS, {**job, "state": "queued", "updated": utc_now()})
        try:
            atomic_json(REQUEST, job)
        except OSError:
            atomic_json(STATUS, {**job, "state": "failed", "updated": utc_now()})
            raise
    return job["id"]


def normalize_job(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("Invalid job")
    fields = dict(payload)
    cache = fields.pop("cache_mode", "existing")
    connection = fields.pop("connection_mode", "fresh")
    if cache not in ("existing", "cold", "warm", "both"):
        raise ValueError("Invalid cache policy")
    if connection not in ("fresh", "reused", "both"):
        raise ValueError("Invalid connection policy")
    if connection == "both" and cache == "existing":
        raise ValueError("Compare connections with a controlled cache setting")
    job = normalize_request(fields)
    if cache != "existing" or connection != "fresh":
        job.update(cache_mode=cache, connection_mode=connection)
    return job


def network_environment(job: dict) -> dict[str, str]:
    """Pass only normalized selections. Explicitly reset inherited plan settings."""
    from .doh_tcp import policy

    job = normalize_job(job)
    env = {key: val for key, val in os.environ.items() if not key.startswith("EDNS_")}
    mode = job.get("mode", "full")
    env.update({
        "EDNS_DOH_TCP": policy(),
        "EDNS_CACHE_MODE": job.get("cache_mode", "existing"),
        "EDNS_CONNECTION_MODE": job.get("connection_mode", "fresh"),
        "EDNS_LAB_CONFIG": "config/lab-controlled.yaml",
        "EDNS_COUNT": str(job["count"]), "EDNS_JOB_ID": job["id"],
        "EDNS_MODE": mode, "EDNS_PLAN_ONLY": "0", "PYTHONUNBUFFERED": "1",
    })
    if mode == "preset":
        env["EDNS_SCENARIO"] = job["scenario"]
    elif mode == "custom":
        env["EDNS_RTT_MS"] = str(job["added_rtt_ms"])
        env["EDNS_LOSS_PCT"] = str(job["loss_pct"])
    return env


def run_one(job: dict) -> int:
    job = normalize_job(job)
    args = ["bash", "scripts/run_network_suite.sh"]
    env = network_environment(job)
    # Must run from a user-owned interactive terminal with sudo prompts available.
    # Never elevate the Python UI server or run shell commands from form inputs.
    atomic_json(STATUS, {**job, "state": "running", "updated": utc_now()})
    stop_heartbeat = Event()
    def keep_alive():
        while not stop_heartbeat.wait(2):
            atomic_json(HEARTBEAT, {"timestamp": time.time(), "updated": utc_now()})
    thread = Thread(target=keep_alive, daemon=True)
    thread.start()
    try:
      with LOG.open("w", encoding="utf-8") as stream:
        stream.write(f"NETWORK JOB {job['id']} · count={job['count']}\n")
        stream.flush()
        proc = subprocess.Popen(args, cwd=ROOT, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, bufsize=1)
        assert proc.stdout is not None
        for line in proc.stdout:
            print(line, end="", flush=True)
            stream.write(line)
            stream.flush()
        code = proc.wait()
    finally:
        stop_heartbeat.set()
        thread.join(timeout=2)
    atomic_json(STATUS, {**job, "state": "complete" if code == 0 else "failed",
                         "exit_code": code, "updated": utc_now(),
                         "log": str(LOG.relative_to(ROOT))})
    return code


def main() -> int:
    if os.geteuid() == 0:
        print("Run the worker as your NORMAL Ubuntu user, not with sudo.", file=sys.stderr)
        return 2
    STATE.mkdir(parents=True, exist_ok=True)
    print("Network lab worker ready. Keep this TERMINAL open while using Experiment 01.")
    print("If Linux asks for sudo, enter your password HERE (never in the browser).")
    print("Press Ctrl+C in this worker terminal to stop accepting new jobs.\n")
    try:
        while True:
            atomic_json(HEARTBEAT, {"timestamp": time.time(), "updated": utc_now()})
            if REQUEST.exists():
                # Claim the job atomically; no arbitrary shell payload is allowed.
                claim = STATE / "running.json"
                try:
                    REQUEST.rename(claim)
                    payload = read_json(claim)
                    try:
                        run_one(payload)
                    except Exception as exc:
                        print("LAB ERROR:", exc, flush=True)
                        atomic_json(STATUS, {"state": "failed", "error": str(exc),
                                             "updated": utc_now()})
                    finally:
                        claim.unlink(missing_ok=True)
                except OSError as exc:
                    print("Queue handling error:", exc, flush=True)
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nLab worker stopped.")
    finally:
        HEARTBEAT.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
