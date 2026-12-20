"""Explicit anonymous GET checks for the owner's public RC1. Never called by CI."""

import json
from datetime import UTC, datetime
from typing import Any

import httpx

from andaaz.alignment import unique_fields

from .history import TAG, local

REPO = "Sudharsan-M-16/ANDAAZ"
BASE = "https://api.github.com/repos/" + REPO
SITE = "https://github.com/" + REPO
REVISION = "2534408bcac706f5cac11abee1b6c70fe765fca6"
LABEL = "winter-hacks-2026-rc1"
RUN = 50310212995
Tree = set[tuple[str, str, str]]
Row = dict[str, Any]


def get(url: str) -> bytes:
    # No session shared across calls. No environment proxies, local identity or redirects.
    with httpx.stream(
        "GET",
        url,
        headers={"accept-encoding": "identity"},
        timeout=10,
        trust_env=False,
        follow_redirects=False,
    ) as response:
        if response.status_code != 200:
            raise ValueError(f"anonymous access unverified, status {response.status_code}")
        body = bytearray()
        for chunk in response.iter_bytes(16384):
            body.extend(chunk)
            if len(body) > 1_500_000:
                raise ValueError("oversized public record")
        return bytes(body)


def api(tail: str) -> Row:
    return json.loads(get(BASE + tail), object_pairs_hook=unique_fields)


def check_tree(tree: str, expected: Tree, public: Row) -> None:
    if public["truncated"] is not False or public["sha"] != tree or not expected:
        raise ValueError("incomplete public tree")
    entries: list[Row] = public["tree"]
    if any(r["type"] not in ("blob", "tree") for r in entries) or len(
        {r["path"] for r in entries}
    ) != len(entries):
        raise ValueError("unexpected type or repeated path")
    objects = {(r["path"], r["mode"], r["sha"]) for r in entries if r["type"] == "blob"}
    if objects != expected:
        raise ValueError("public file identity mismatch")


def snapshot() -> Tree:
    entries: Tree = set()
    for line in local("ls-tree", "-r", "-z", REVISION).decode().split("\0"):
        if line:
            info, path = line.split("\t", 1)
            mode, kind, sha = info.split()
            if kind != "blob":
                raise ValueError("unexpected release entry")
            entries.add((path, mode, sha))
    return entries


def main() -> None:
    tree = local("rev-parse", REVISION + "^{tree}").decode().strip()
    files = snapshot()
    print("Anonymous GitHub GET checks at", datetime.now(UTC).isoformat(timespec="seconds"))
    metadata = api("")
    main = api("/git/ref/heads/main")
    ref = api("/git/ref/tags/" + LABEL)
    tag = api("/git/tags/" + TAG.decode())
    if (
        metadata["full_name"] != REPO
        or metadata["default_branch"] != "main"
        or metadata["private"] is not False
        or metadata["visibility"] != "public"
        or main["object"]["sha"] != REVISION
        or main["object"]["type"] != "commit"
        or ref["object"]["sha"] != TAG.decode()
        or ref["object"]["type"] != "tag"
        or tag["object"]["sha"] != REVISION
        or tag["object"]["type"] != "commit"
        or tag["tag"] != LABEL
    ):
        raise ValueError("repository, visibility or revision changed")
    print(SITE, "public main", REVISION)
    print(LABEL, "annotated tag", TAG.decode(), "points to main")
    commit = api("/git/commits/" + REVISION)
    if commit["sha"] != REVISION or commit["tree"]["sha"] != tree:
        raise ValueError("unexpected commit tree")
    check_tree(tree, files, api("/git/trees/" + tree + "?recursive=1"))
    print("Tree", tree, "matched", len(files), "paths, modes and blob IDs")
    run = api(f"/actions/runs/{RUN}")
    if (
        run["id"] != RUN
        or run["head_sha"] != REVISION
        or run["event"] != "push"
        or run["head_branch"] != "main"
        or run["repository"]["full_name"] != REPO
        or run["status"] != "completed"
        or run["conclusion"] != "success"
    ):
        raise ValueError("hosted run unverified")
    print("Hosted push run", RUN, "completed successfully at", REVISION)
    for endpoint, token in (
        ("", REPO),
        ("/commit/" + REVISION, REVISION[:7]),
        ("/releases/tag/" + LABEL, LABEL),
    ):
        page = get(SITE + endpoint)
        if b"<title>" not in page or token.encode() not in page:
            raise ValueError("cannot confirm public page")
        print("Anonymous 200", SITE + endpoint)
    print("No write or account operation. YouTube, eligibility and submission outside this check.")


if __name__ == "__main__":
    main()
