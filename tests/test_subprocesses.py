"""Small local binaries exercise real subprocess boundaries. No cloud calls."""

import fcntl
import subprocess
import sys
import time
from pathlib import Path

import pytest

from andaaz.subprocesses import bounded


def test_concurrent_large_streams_and_boundary() -> None:
    cmd = [
        sys.executable,
        "-c",
        "import os\nfor _ in range(32):\n os.write(2,b'e'*4096)\n os.write(1,b'x'*4096)",
    ]
    n = 32 * 4096
    assert bounded(cmd, output_limit=n, error_limit=n, timeout=5) == (b"x" * n, b"e" * n)
    for a, b in ((n, n - 1), (n - 1, n)):
        with pytest.raises(ValueError, match="excessive"):
            bounded(cmd, output_limit=a, error_limit=b, timeout=5)


def test_timeout_nonzero_and_invalid_input() -> None:
    with pytest.raises(subprocess.TimeoutExpired):
        bounded([sys.executable, "-c", "import time; time.sleep(10)"], output_limit=5, timeout=0.1)
    with pytest.raises(subprocess.CalledProcessError):
        bounded([sys.executable, "-c", "exit(1)"], output_limit=5, timeout=5)
    with pytest.raises(ValueError):
        bounded("not a command", output_limit=5, timeout=1)


def test_timeout_stops_descendant_holding_open_streams(tmp_path: Path) -> None:
    # The direct child can exit first. Its helper still has the capture pipes
    # open. A lock on a disposable file is released when the helper exits.
    lock = tmp_path / "control"
    code = """import os,sys,fcntl,time
if os.fork():
    os._exit(0)
with open(sys.argv[1], 'xb') as stream:
    fcntl.flock(stream,fcntl.LOCK_EX)
    stream.write(b'ready')
    stream.flush()
    time.sleep(3)
"""
    with pytest.raises(subprocess.TimeoutExpired):
        bounded([sys.executable, "-c", code, str(lock)], output_limit=9, timeout=0.5)
    assert lock.read_bytes() == b"ready"
    with lock.open("rb") as check:
        until = time.monotonic() + 0.5
        while True:
            try:
                fcntl.flock(check, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= until:
                    pytest.fail("helper escaped timeout")
                time.sleep(0.01)


def test_send_and_read_in_parallel_without_putting_input_in_arguments() -> None:
    # A child that fills both pipes before reading used to deadlock sequential writes.
    payload = b"hello" * 100_000
    cmd = [
        sys.executable,
        "-c",
        "import os,sys; sys.stderr.buffer.write(b'a' * 90000); sys.stderr.flush(); "
        "sys.stdout.buffer.write(os.environ['LABEL'].encode() + b'b' * 90000); "
        "sys.stdout.flush(); sys.stdout.buffer.write(sys.stdin.buffer.read())",
    ]
    assert bounded(
        cmd, output_limit=len(payload) + 90001, timeout=3, input_data=payload, env={"LABEL": "@"}
    ) == (b"@" + b"b" * 90000 + payload, b"a" * 90000)
    with pytest.raises(subprocess.TimeoutExpired):
        bounded(
            [sys.executable, "-c", "import time; time.sleep(5)"],
            input_data=payload,
            timeout=0.2,
            output_limit=8,
        )
    with pytest.raises(BrokenPipeError):
        bounded([sys.executable, "-c", "pass"], input_data=payload, timeout=3, output_limit=8)
