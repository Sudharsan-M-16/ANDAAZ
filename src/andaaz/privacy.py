"""Pin private directories and serialize withdrawal with local owner commands."""

import fcntl
import os
import re
import sys
from collections.abc import Callable, Generator
from contextlib import contextmanager, suppress
from pathlib import Path

JOBS = Path("data/jobs")
WITHDRAWN = JOBS / "withdrawn"


@contextmanager
def private_directory(folder: Path, *, create: bool = False) -> Generator[int]:
    """Walk from a pinned start. O_NOFOLLOW on the final file alone misses ancestors."""
    parts = folder.parts[1:] if folder.is_absolute() else folder.parts
    if ".." in parts:
        raise ValueError("unsafe private directory")
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
    current = os.open(folder.anchor or ".", flags)
    try:
        for component in parts:
            if create:
                with suppress(FileExistsError):
                    os.mkdir(component, mode=0o700, dir_fd=current)
            child = os.open(component, flags, dir_fd=current)
            os.close(current)
            current = child
        info = os.fstat(current)
        if info.st_uid != os.getuid() or info.st_mode & 0o022:
            raise ValueError("unsafe private directory")
        yield current
    finally:
        os.close(current)


def require_active(key: str) -> None:
    if not re.fullmatch("[0-9a-f]{64}", key):
        raise ValueError("invalid source identity")
    try:
        with private_directory(WITHDRAWN) as home:
            os.stat(key, dir_fd=home, follow_symlinks=False)
    except FileNotFoundError:
        return
    # Even an empty, linked or interrupted marker blocks reuse.
    raise ValueError("source withdrawn")


def owner_command(command: Callable[[], int], *, exclusive: bool = False) -> int:
    """Cooperate on one workspace. Directory locks create no file during preview."""
    if not JOBS.exists() and not JOBS.is_symlink() and not exclusive:
        # No intake, editions or snapshots to retire. The command checks its own inputs.
        return command()
    try:
        with private_directory(JOBS) as home:
            fcntl.flock(home, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
            return command()
    except (OSError, ValueError):
        print("Private workspace unavailable. Check permissions and active jobs.", file=sys.stderr)
        return 2
