"""Ephemeral per-batch counters shared with the namespace via the project filesystem."""
from contextlib import contextmanager
import os
from pathlib import Path
import re
import struct
import threading
import uuid

CACHE_NAME = re.compile(r"cb-([0-9a-f]{24})-([0-9]{3})\.lab\.test\.")
TTL = 600
DIRECTORY = Path(__file__).resolve().parents[1] / ".tmp" / "cache-counts"
LOCK = threading.Lock()


def record(match):
    """Only count exact, active names. A failed counter write cannot yield an A answer."""
    token, index = match.groups()
    try:
        fd = os.open(DIRECTORY / token, os.O_RDWR | os.O_NOFOLLOW)
    except FileNotFoundError:
        return False
    try:
        with LOCK:
            offset = int(index) * 4
            current = os.pread(fd, 4, offset)
            if len(current) != 4:
                return False
            value, = struct.unpack("<I", current)
            return os.pwrite(fd, struct.pack("<I", value + 1), offset) == 4
    finally:
        os.close(fd)


@contextmanager
def workload(count):
    DIRECTORY.mkdir(parents=True, exist_ok=True, mode=0o700)
    token = uuid.uuid4().hex[:24]
    path = DIRECTORY / token
    names = tuple(f"cb-{token}-{i:03}.lab.test" for i in range(count))
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
    try:
        os.ftruncate(fd, 4 * count)

        def snapshot():
            if not os.path.samestat(os.fstat(fd), path.stat()):
                raise ValueError("Fixture counter replaced during benchmark")
            data = os.pread(fd, 4 * count, 0)
            if len(data) != 4 * count:
                raise ValueError("Incomplete fixture counter")
            return dict(zip(names, struct.unpack(f"<{count}I", data)))

        yield names, snapshot
    finally:
        os.close(fd)
        path.unlink(missing_ok=True)
