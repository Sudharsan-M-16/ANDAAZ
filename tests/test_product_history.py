"""The local history inventory cannot authorize release or print observed identities."""

import hashlib
import sys
from pathlib import Path

import pytest

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product.history import inspect


def packet(kind: bytes, body: bytes) -> bytes:
    return b"a " + kind + b" " + str(len(body)).encode() + b"\n" + body + b"\n"


@pytest.mark.parametrize("prefix", [b"/home/", b"C:\\Users\\", b"/USERS/"])
def test_cannot_dismiss_a_previous_file_even_with_known_digest(prefix: bytes) -> None:
    original = prefix + b"sample" + b"/file"
    frame = packet(b"blob", original)
    known = {hashlib.sha256(original).hexdigest(): 1}
    counts = inspect([b"a"], frame, {b"a"}, known)
    assert counts["receipts"] == counts["paths"] == 1
    for tip, permitted in [(set[bytes](), known), ({b"a"}, {}), ({b"a"}, {next(iter(known)): 2})]:
        with pytest.raises(ValueError, match="unreviewed local path") as caught:
            inspect([b"a"], frame, tip, permitted)
        assert "sample" not in str(caught.value)


def test_identity_headers_and_messages_have_separate_checks() -> None:
    masked = b"1212+sample" + b"@users.noreply.github.com"
    external = b"sample" + b"@example.invalid"
    tag = b"tagger Public <" + masked + b"> 0 +0530\n\nPublic release"
    assert inspect([b"a"], packet(b"tag", tag), set(), {})["masked_headers"] == 1
    for bad in (tag.replace(masked, external), tag + external, tag.replace(b"tagger", b"other")):
        with pytest.raises(ValueError) as caught:
            inspect([b"a"], packet(b"tag", bad), set(), {})
        assert "sample" not in str(caught.value)


@pytest.mark.parametrize(
    "broken",
    [
        b"b blob 1\n1\n",
        b"a blob 5\n1\n",
        b"a blob 1\n1\nx",
        b"a blob 1\n\x00\n",
        b"a blob 1\n1",
        b"a commit 1\n1\n",
        b"a unexpected 0\n\n",
    ],
)
def test_broken_inventory_is_never_an_empty_report(broken: bytes) -> None:
    with pytest.raises(ValueError):
        inspect([b"a"], broken, set(), {})
