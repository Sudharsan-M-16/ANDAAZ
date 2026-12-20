"""Exercise the actual helper entry points using small local stand-ins."""

import sys
from pathlib import Path

import pytest

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts import ingest, library


def fake_node(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: str) -> None:
    node = tmp_path / "node"
    node.write_text(f"#!{sys.executable}\nimport sys\n{body}\n")
    node.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path))


@pytest.mark.parametrize(
    "body",
    [
        """print('{"code":"reader","css":"a","css":"b"}')""",
        """print('{"code":42,"css":"a"}')""",
        """print('{"code":"a","css":"b","temp":"outside"}')""",
        """print('{"code":"a","css":"</STYLE>"}')""",
        """print('{"code":"a","css":"b"}');print("x"*130000,file=sys.stderr)""",
        """print('{"code":"'+ 'a'*3_000_000 +'","css":"b"}')""",
    ],
)
def test_incomplete_or_oversize_build_stopped(
    body: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_node(tmp_path, monkeypatch, body)
    with pytest.raises(ValueError):
        library.reader()


def test_cards_bundle_switch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_node(
        tmp_path,
        monkeypatch,
        """assert sys.argv[2:]==['cards']; print('{"code":"reader","css":"a"}')""",
    )
    assert library.reader(cards=True) == ("reader", "a")


def test_oversize_assembled_copy_is_not_published(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(library, "MAX_READER_BYTES", 6)
    output = tmp_path / "output"
    with pytest.raises(ValueError):
        library.publish_local(output, iter([b"123", b"4567"]))
    assert not list(output.iterdir())
    assert library.publish_local(output, iter([b"123", b"456"])).read_bytes() == b"123456"


def test_failed_private_viewer_cleans_partial_output_and_diagnostics(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    jobs = tmp_path / "data/jobs"
    jobs.mkdir(parents=True)
    fake_node(
        tmp_path,
        monkeypatch,
        "from pathlib import Path\n(Path(sys.argv[4])/'partial').write_bytes(b'partial')\n"
        "sys.stdout.write('x'*130000)\nsys.stderr.write('private-marker')",
    )
    with pytest.raises(ValueError, match="excessive"):
        ingest.viewer(Path("data/jobs/private") / ("a" * 64), "--reviewed", b"{}")
    assert not list(jobs.iterdir())
    capture = capsys.readouterr()
    assert not capture.out and not capture.err


def test_review_input_cap_before_helper(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError, match="oversized"):
        ingest.viewer(Path("data/jobs/private") / ("a" * 64), "--reviewed", b"x" * 16385)


def test_reader_search_pipe_checks_exact_ids_and_never_echoes_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from test_related import related, shelf

    catalog = shelf()
    fake_node(
        tmp_path,
        monkeypatch,
        """import json,os
assert 'PRIVATE_SENTINEL' not in os.environ
args=json.load(sys.stdin)
assert 'பால்'==args["text"]
if args['book']==0: print('[true]')
elif args['book']==1: print(' '*100+'[]')
else: print('[1,3]')""",
    )
    monkeypatch.setenv("PRIVATE_SENTINEL", "test")
    assert related.concepts(catalog, "பால்", None) == [1, 3]
    for bad in (0, 1):
        with pytest.raises(ValueError):
            related.concepts(catalog, "பால்", bad)
    monkeypatch.setattr(related, "MAX_INDEX", 1)
    with pytest.raises(ValueError, match="oversized query"):
        related.concepts(catalog, "x" * 9000, None)
    captured = capsys.readouterr()
    assert not captured.out and not captured.err
