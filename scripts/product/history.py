"""Review only the immutable RC1 Git objects locally. Never output identity values."""

import hashlib
import io
import os
import re
import subprocess
from collections import Counter
from pathlib import Path

TAG = b"7a49d091026db253177b08ebed5cc5d345441efc"
OBJECTS = "ff0b6f56dc631c1aa8cc124cb17c5398ebd378b1de5cc8b73948f5ed069f779b"
DISCLOSURE = "f2ed0a7fbd56f2430f5a0b2cd1ce2aeea5b35d21926f36750eaa079b8751647b"
HOME = re.compile(rb"[/\\]+(?:home|users)[/\\]+[a-z0-9_.-]+", re.I)
EMAIL = re.compile(rb"\b[a-z0-9_.+-]+@[a-z0-9.-]+\.[a-z]{2,}\b", re.I)
MASK = re.compile(rb"(?:[0-9]+\+)?[a-z0-9-]+@users\.noreply\.github\.com", re.I)
IDENTITY = re.compile(rb"^(author|committer|tagger) (.+?) <([^>]+)> -?\d+ [+-]\d{4}$", re.M)


def local(*args: str, data: bytes = b"") -> bytes:
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-c", "protocol.allow=never", *args],
        env={
            "PATH": os.defpath,
            "GIT_ALLOW_PROTOCOL": "",
            "GIT_NO_LAZY_FETCH": "1",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
        },
        input=data,
        stderr=subprocess.DEVNULL,
        timeout=15,
    )


def known() -> dict[str, int]:
    receipt = Path("evidence") / f"{DISCLOSURE}.txt"
    if (
        receipt.is_symlink()
        or hashlib.sha256(body := receipt.read_bytes()).hexdigest() != DISCLOSURE
    ):
        raise ValueError("unexpected prior review")
    pattern = rb"^evidence/([0-9a-f]{64})\.txt (\d+) local path occurrences$"
    return {key.decode(): int(n) for key, n in re.findall(pattern, body, re.M)}


def inspect(
    ids: list[bytes], payload: bytes, tip: set[bytes], expected: dict[str, int]
) -> Counter[str]:
    """Hash-match receipt bodies, including any no longer at the tip. Fail on new findings."""
    stream = io.BytesIO(payload)
    totals: Counter[str] = Counter()
    seen: dict[str, int] = {}
    for oid in ids:
        header = stream.readline(100).split()
        if len(header) != 3 or header[0] != oid or not header[2].isdigit():
            raise ValueError("incomplete object stream")
        _, kind, number = header
        if kind not in (b"blob", b"tree", b"commit", b"tag") or int(number) > 1_000_000:
            raise ValueError("unexpected object type or length")
        body = stream.read(int(number))
        if len(body) != int(number) or stream.read(1) != b"\n":
            raise ValueError("wrong object boundary")
        totals[kind.decode()] += 1
        if kind == b"blob":
            totals["at_tip" if oid in tip else "historical_only"] += 1
            if b"\x00" in body:
                raise ValueError("unreviewed binary")
            matches = len(HOME.findall(body))
            if matches:
                key = hashlib.sha256(body).hexdigest()
                if oid not in tip or expected.get(key) != matches or key in seen:
                    raise ValueError("unreviewed local path")
                seen[key] = matches
                totals["receipts"] += 1
                totals["paths"] += matches
        elif HOME.search(body):
            raise ValueError("unexpected path in metadata")
        if kind in (b"commit", b"tag"):
            headers, _, message = body.partition(b"\n\n")
            identities = IDENTITY.findall(headers)
            roles = [b"tagger"] if kind == b"tag" else [b"author", b"committer"]
            if [role for role, _, _ in identities] != roles:
                raise ValueError("missing identity header")
            for _, _, email in identities:
                if not MASK.fullmatch(email):
                    raise ValueError("review identity privately")
                totals["masked_headers"] += 1
            body = IDENTITY.sub(rb"\1 \2", headers) + b"\n" + message
        if EMAIL.search(body):
            raise ValueError("review address outside identity fields privately")
    if stream.read(1) or seen != expected:
        raise ValueError("object inventory or previous exposure list changed")
    return totals


def main() -> None:
    if local("rev-parse", "refs/tags/winter-hacks-2026-rc1^{tag}").strip() != TAG:
        raise ValueError("unexpected release tag")
    ids = sorted(local("rev-list", "--objects", "--no-object-names", TAG.decode()).splitlines())
    request = b"\n".join(ids) + b"\n"
    if hashlib.sha256(request).hexdigest() != OBJECTS:
        raise ValueError("requires complete pinned RC1 object history")
    tip = {
        line.split(b"\t", 1)[0].split()[2]
        for line in local("ls-tree", "-rz", TAG.decode()).split(b"\0")
        if line
    }
    totals = inspect(ids, local("cat-file", "--batch", data=request), tip, known())
    print("Immutable RC1 objects", len(ids), "inventory SHA-256", OBJECTS)
    print("Checked", dict(sorted(totals.items())))
    print("All known home paths reconciled. No additional matches to the two narrow patterns.")
    print("Historical paths remain visible to any reader. Owner privacy review still required.")


if __name__ == "__main__":
    main()
