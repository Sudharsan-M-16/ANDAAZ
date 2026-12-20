"""External observations cannot substitute a different public tree for the saved fallback."""

import sys
from pathlib import Path

import pytest

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product import public_rc1 as check


def test_require_complete_public_tree() -> None:
    blob = dict(type="blob", path="lesson.py", mode="100644", sha="1" * 40)
    tree = "a" * 40
    expected = {(blob["path"], blob["mode"], blob["sha"])}
    folder = dict(type="tree", path="folder", mode="040000", sha="2" * 40)
    valid: check.Row = dict(sha=tree, truncated=False, tree=[folder, blob])
    check.check_tree(tree, expected, valid)
    for row in [
        dict(truncated=True),
        dict(sha="b" * 40),
        dict(tree=[]),
        dict(tree=[blob, blob]),
        dict(tree=[blob | dict(type="commit")]),
        dict(tree=[blob | dict(mode="100755")]),
        dict(tree=[blob | dict(path="alternate.py")]),
        dict(tree=[blob | dict(sha="c" * 40)]),
        dict(tree=[blob, blob | dict(path="extra.py")]),
    ]:
        with pytest.raises(ValueError):
            check.check_tree(tree, expected, valid | row)


def test_reject_wrong_release_or_failed_hosted_run(monkeypatch: pytest.MonkeyPatch) -> None:
    tree = "f" * 40
    entry = dict(path="file", mode="100644", sha="1" * 40, type="blob")
    ref = dict(type="commit", sha=check.REVISION)
    metadata: check.Row = dict(
        full_name=check.REPO, default_branch="main", private=False, visibility="public"
    )
    run: check.Row = dict(
        id=check.RUN,
        head_sha=check.REVISION,
        event="push",
        head_branch="main",
        repository=metadata,
        status="completed",
        conclusion="success",
    )
    records: dict[str, check.Row] = {
        "": metadata,
        "/git/ref/heads/main": dict(object=ref),
        "/git/ref/tags/" + check.LABEL: dict(object=dict(type="tag", sha=check.TAG.decode())),
        "/git/tags/" + check.TAG.decode(): dict(object=ref, tag=check.LABEL),
        "/git/commits/" + check.REVISION: dict(sha=check.REVISION, tree=dict(sha=tree)),
        "/git/trees/" + tree + "?recursive=1": dict(truncated=False, sha=tree, tree=[entry]),
        f"/actions/runs/{check.RUN}": run,
    }
    monkeypatch.setattr(check, "snapshot", lambda: {(entry["path"], entry["mode"], entry["sha"])})

    def local_tree(*args: str) -> bytes:
        return tree.encode()

    monkeypatch.setattr(check, "local", local_tree)
    monkeypatch.setattr(check, "api", records.__getitem__)

    def no_network(url: str) -> bytes:
        raise AssertionError("should fail before checking pages")

    monkeypatch.setattr(check, "get", no_network)
    for item, key, value in (
        (metadata, "visibility", "private"),
        (ref, "sha", "b" * 40),
        (run, "head_sha", "b" * 40),
        (run, "event", "pull_request"),
        (run, "conclusion", "failure"),
    ):
        with monkeypatch.context() as trial:
            trial.setitem(item, key, value)
            with pytest.raises(ValueError):
                check.main()
