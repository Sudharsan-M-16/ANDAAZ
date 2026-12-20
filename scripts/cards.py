"""Persist a redacted rejection record alongside independently verified private cue cards."""

import hashlib
import os
import re

from scripts.statements import Input

from andaaz.card_file import CardFile, assemble, quarantine
from andaaz.local import check_partition
from andaaz.privacy import JOBS, private_directory
from andaaz.retirement import names
from andaaz.session import checked_bytes, lock_job, save_new
from andaaz.v1 import LIMIT, Candidates

HOME = JOBS / "cards"
FILES = r"(?:\.lock|j[0-9a-f]{32}-[0-9a-f]{32}\.(?:cards|quarantine-[0-9a-f]{64})\.json)"


def save(source: Input, verified: Candidates) -> tuple[CardFile, bool]:
    """Called after the full statement and frame replay under the exclusive owner lock."""
    check_partition(source.permit.sha256)
    check_partition(source.speech.proxy_sha256)
    expected = assemble(source.permit.sha256, source.speech, verified)
    content = expected.model_dump_json().encode()
    if len(content) > LIMIT:
        raise ValueError("private view too large")
    home = HOME / source.permit.sha256
    stem = f"{verified.job_id}-{verified.run_id.hex}."
    filename = stem + "cards.json"
    with private_directory(home, create=True) as parent, lock_job(home):
        known = names(home)
        if os.fstat(parent).st_mode & 0o077 or any(not re.fullmatch(FILES, k) for k in known):
            raise ValueError("unsafe card inventory")
        fresh = filename not in known
        if fresh:
            if len(known) >= 512 or any(k.startswith(stem) for k in known):
                raise ValueError("incomplete or full card inventory")
            save_new(home, filename, content)
        original = checked_bytes(home / filename, LIMIT)
        checked = quarantine(source.speech, expected, original)
        if checked.rejections:
            key = stem + "quarantine-" + hashlib.sha256(original).hexdigest() + ".json"
            report = checked.model_dump_json().encode()
            if key not in known:
                if len(known) >= 512 or len(report) > LIMIT:
                    raise ValueError("rejection inventory full")
                save_new(home, key, report)
            if checked_bytes(home / key, LIMIT) != report:
                raise ValueError("changed rejection record")
        check_partition(source.permit.sha256)
        return checked, fresh
