"""Concurrent bounded capture of binary media and diagnostics on Linux and WSL."""

import os
import selectors
import signal
import subprocess
from collections.abc import Mapping, Sequence
from contextlib import suppress
from time import monotonic


def bounded(
    args: Sequence[str],
    *,
    timeout: float,
    output_limit: int,
    error_limit: int = 128_000,
    input_data: bytes = b"",
    env: Mapping[str, str] | None = None,
) -> tuple[bytes, bytes]:
    """Reap on either stream exceeding its budget, timeout, cancellation or failure."""
    if (
        isinstance(args, str)
        or not args
        or not 0 < timeout <= 300
        or min(output_limit, error_limit) < 0
    ):
        raise ValueError("invalid subprocess budget")
    end = monotonic() + timeout
    out, err = bytearray(), bytearray()
    pending = memoryview(input_data)
    with (
        subprocess.Popen(
            args,
            stdin=subprocess.PIPE if input_data else subprocess.DEVNULL,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        ) as child,
        selectors.DefaultSelector() as watch,
    ):
        try:
            if child.stdout is None or child.stderr is None:
                raise RuntimeError("media capture unavailable")
            watch.register(child.stdout, selectors.EVENT_READ)
            watch.register(child.stderr, selectors.EVENT_READ)
            if child.stdin is not None:
                watch.register(child.stdin, selectors.EVENT_WRITE)
            while watch.get_map():
                ready = watch.select(end - monotonic())
                if not ready or monotonic() >= end:
                    raise subprocess.TimeoutExpired(args[0], timeout)
                for key, _ in ready:
                    if child.stdin is not None and key.fileobj is child.stdin:
                        # Keep draining both output pipes while sending a private request.
                        written = os.write(key.fd, pending[:4096])
                        pending = pending[written:]
                        if not pending:
                            watch.unregister(key.fd)
                            child.stdin.close()
                        continue
                    buf, limit = (
                        (out, output_limit) if key.fileobj is child.stdout else (err, error_limit)
                    )
                    raw = os.read(key.fd, min(65536, limit + 1 - len(buf)))
                    if not raw:
                        watch.unregister(key.fd)
                    elif len(buf) + len(raw) > limit:
                        raise ValueError("excessive media output")
                    else:
                        buf.extend(raw)
            code = child.wait(max(0, end - monotonic()))
            if code:
                raise subprocess.CalledProcessError(code, args[0])
        except BaseException:
            # A helper may keep the pipes open after its parent exits.
            # Send only to our own isolated process group before reaping.
            if child.returncode is None:
                with suppress(ProcessLookupError):
                    os.killpg(child.pid, signal.SIGKILL)
                child.wait()
            raise
    return bytes(out), bytes(err)
