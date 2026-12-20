"""Private intake invariants. No private data, model calls or remote service required."""

import json
from pathlib import Path

import pytest

from andaaz.inputs import digest
from andaaz.local import Permit, authorize
from andaaz.pipeline import SNAPSHOT


def authorized(path: Path) -> Permit:
    return Permit(
        authority="owner",
        local_processing=True,
        public_use=False,
        sha256=digest(path),
        dish="Test",
        credit="Owner",
        permission_ref="unit test",
    )


def test_exclude_both_reserved_recordings_and_proxies() -> None:
    plan = json.loads(Path("docs/evaluation/rc2/blind.json").read_bytes())
    study = json.loads(Path("evals/results/result.json").read_bytes())
    for locked in (plan["video"], plan["source"], study["video_sha256"], study["source"]["sha256"]):
        with pytest.raises(ValueError, match="held-out"):
            authorize(SNAPSHOT, authorized(SNAPSHOT).model_copy(update={"sha256": locked}))


def test_clip_to_actual_shared_stream_time() -> None:
    from andaaz.local import shared_ms

    streams = [
        dict(codec_type=k, duration=d, start_time="0.000000")
        for k, d in (("video", "59.125792"), ("audio", "59.178685"))
    ]
    assert shared_ms("59.178685", streams) == 59125
    assert shared_ms("59.178685", streams[::-1]) == 59125
    # Exactly 721 complete frames, despite the millisecond floor.
    assert shared_ms("30.042", [{**s, "duration": "30.041667"} for s in streams]) == 30041
    assert shared_ms("30.041666", streams) == 30000
    assert (
        shared_ms("59.178685", [{**s, "tags": {"DURATION": "00:00:59.100000000"}} for s in streams])
        == 59083
    )
    for bad in ("0", "29.9999", "NaN", "3e2", "1/0", "", "inf"):
        with pytest.raises(ValueError):
            shared_ms("59.178685", [{**streams[0], "duration": bad}, streams[1]])
    for bad in ("29.99", "180.00001", "-30", "N/A"):
        with pytest.raises(ValueError):
            shared_ms(bad, streams)
    with pytest.raises(ValueError):
        shared_ms("30.05", [{**streams[0], "start_time": "3.000000"}, streams[1]])
    with pytest.raises(ValueError):
        shared_ms("59.178685", streams[:1])


def test_private_ownership_and_durable_resume(tmp_path: Path) -> None:
    import os

    from andaaz.evidence import Result
    from andaaz.local import LocalSource
    from andaaz.session import Progress, inventory, lock_job, read_state, write_state

    home = tmp_path / "private"
    home.mkdir(mode=0o700)
    symlink = home / ".lock"
    link = tmp_path / "outside"
    link.write_bytes(b"private")
    symlink.symlink_to(link)
    with pytest.raises((OSError, ValueError)), lock_job(home):
        pytest.fail("followed a link")
    symlink.unlink()
    with lock_job(home), pytest.raises(BlockingIOError), lock_job(home):
        pytest.fail("concurrent run")
    assert link.read_bytes() == b"private"
    folder = home / "work-test"
    folder.mkdir(mode=0o700)
    source = LocalSource(sha256=digest(link), dish="Dish", credit="Cook", end_ms=45000)
    permission = authorized(link).model_copy(update={"dish": "Dish", "credit": "Cook"})
    (folder / "permission.json").write_text(permission.model_dump_json())
    provider = Result.model_validate_json(SNAPSHOT.read_bytes()).provider
    state = Progress(
        source=source, provider=provider, moments=(), pending=False, hashes=inventory(folder)
    )
    write_state(folder, state)
    assert read_state(folder, permission) == state
    with pytest.raises(ValueError):
        read_state(folder, permission.model_copy(update={"credit": "other"}))
    (folder / "extra").write_bytes(b"unexpected")
    with pytest.raises(ValueError):
        read_state(folder, permission)
    (folder / "extra").unlink()
    pending = state.model_copy(update={"pending": True})
    write_state(folder, pending)
    with pytest.raises(ValueError, match="review"):
        read_state(folder, permission)
    os.link(link, folder / "hardlink")
    with pytest.raises(ValueError):
        inventory(folder)
    (folder / "hardlink").unlink()
    os.mkfifo(folder / "pipe")
    with pytest.raises(ValueError):
        inventory(folder)


def test_clock_drift_and_private_speech_index() -> None:
    from andaaz.contracts import Utterance
    from andaaz.evidence import Result
    from andaaz.local import WordIndex
    from andaaz.locate import Word

    transcript = Result.model_validate_json(SNAPSHOT.read_bytes()).transcript
    t = transcript.model_copy(
        update={"utterances": (Utterance(start_ms=5, end_ms=705, text="Fold in."),)}
    )
    clocks = (
        (Word(text=" Fold", start_ms=5, end_ms=305), Word(text=" in.", start_ms=305, end_ms=705)),
    )
    index = WordIndex.build(t, clocks)
    assert index.hits[0].term == "Fold" and index.hits[0].at_ms == 5
    with pytest.raises(ValueError):
        index.verify(transcript, clocks)
    with pytest.raises(ValueError):
        index.verify(t, ((),))
    with pytest.raises(ValueError):
        index.model_copy(update={"hits": ()}).verify(t, clocks)


def test_untagged_webm_clips_to_last_shared_packet_instead_of_container() -> None:
    from andaaz.local import packet_end_ms

    # Physical order can differ from presentation order. Floor the shorter end once.
    packets = "0,0.000000,0.033000\n1,0.000000,0.020000\n0,30.300000,0.033000\n1,30.022000,0.020000\n0,30.266000,0.033000\n"
    assert packet_end_ms(packets) == 30041
    for bad in (
        "",
        "0,50.0,0.04\n",
        "0,49.9,0.1\n1,29.8,0.09\n",
        packets + "2,31.0,0.2\n",
        packets + "1,30.1,NaN\n",
        packets + "1,30.1,0\n",
        packets + "1,30.1,0.1,0.1\n",
        packets * 10001,
    ):
        with pytest.raises(ValueError):
            packet_end_ms(bad)


def test_reject_redirected_private_metadata_and_oversized_inputs(tmp_path: Path) -> None:
    import os

    from andaaz.session import checked_file, inventory, lock_job

    home = tmp_path / "jobs"
    home.mkdir(mode=0o700)
    real = home / "data.json"
    real.write_text("{}")
    link = tmp_path / "trap"
    link.symlink_to(home, target_is_directory=True)
    with pytest.raises((ValueError, OSError)):
        checked_file(link / "data.json")
    with pytest.raises((ValueError, OSError)), lock_job(link / "."):
        pytest.fail("reached redirected lock")
    with pytest.raises((ValueError, OSError)):
        checked_file(home / ".." / "jobs" / "data.json")
    with pytest.raises(ValueError):
        checked_file(real, 1)
    with pytest.raises(ValueError):
        checked_file(real, -1)
    assert checked_file(real, 2) == b"{}"
    real.write_text('{"a":1,"a":2}')
    with pytest.raises(ValueError):
        checked_file(real)
    os.mkfifo(home / "pipe")
    with pytest.raises(ValueError):
        checked_file(home / "pipe")
    with pytest.raises(ValueError):
        inventory(home)


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("valid", None),
        ("oversize", "INPUT_SIZE"),
        ("corrupt", "INPUT_INVALID"),
        ("picture", "NO_SPEECH"),
        ("silent", "NO_SPEECH"),
        ("multiple", "INPUT_INVALID"),
    ],
)
def test_intake_error_codes_no_calls(
    kind: str,
    expected: str | None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import os
    import signal
    import subprocess
    import sys
    from typing import Never

    root = Path(__file__).resolve().parents[1]
    monkeypatch.setattr(sys, "path", [str(root), *sys.path])
    from scripts import editions, ingest

    def forbidden(*_: object) -> Never:
        pytest.fail("invalid or inspection-only input attempted model execution")

    monkeypatch.chdir(tmp_path)
    for key in ("docs", "data/sources"):
        (tmp_path / key).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / key).symlink_to(root / key, target_is_directory=True)
    ingest.INBOX.mkdir(parents=True)
    src = ingest.INBOX / "recording"
    if kind == "oversize":
        with src.open("xb") as f:
            f.truncate(100000001)
    elif kind == "corrupt":
        src.write_bytes(b"invalid private content")
    else:
        args = [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=blue:size=320x180:rate=24:d=31",
        ]
        if kind != "picture":
            args += [
                "-f",
                "lavfi",
                "-i",
                "anullsrc=r=16000:cl=mono:d=31"
                if kind == "silent"
                else "sine=frequency=300:duration=31:sample_rate=16000",
                "-map",
                "0:v",
                "-map",
                "1:a",
            ]
        if kind == "multiple":
            args += ["-map", "1:a"]
        subprocess.run(
            [*args, "-threads", "1", "-c:v", "libx264", "-c:a", "pcm_s16le", "-f", "mov", str(src)],
            check=True,
            timeout=15,
        )
    permit = authorized(src)
    (ingest.INBOX / "permission.json").write_text(permit.model_dump_json())
    monkeypatch.setattr(ingest, "speech_model", forbidden)
    monkeypatch.setattr(ingest, "speech_with_clocks", forbidden)
    monkeypatch.setattr(ingest, "StrandsLocal", forbidden)
    monkeypatch.setattr(sys, "argv", ["ingest", "check" if kind == "valid" else "process"])
    # The CLI owns these process settings only for the duration of this test.
    sigs = {sig: signal.getsignal(sig) for sig in (signal.SIGINT, signal.SIGTERM)}
    old = os.umask(0o077)
    try:
        result = ingest.main()
    finally:
        os.umask(old)
        for sig, action in sigs.items():
            if action is not None:
                signal.signal(sig, action)
    out = capsys.readouterr()
    if expected:
        assert result == 2 and out.err.startswith(expected)
        assert str(src) not in out.err and "private content" not in out.err
        assert not (ingest.JOBS / permit.sha256).exists()
        if kind in {"picture", "silent"}:
            manual = editions.prepare(src, permit)
            assert not manual.audible and (manual.audio is None) == (kind == "picture")
            assert not editions.project(permit, manual=True).binding.audio
    else:
        assert result == 0 and "Authorized for local processing" in out.out


def test_size_limit_includes_the_exact_last_byte(tmp_path: Path) -> None:
    path = tmp_path / "source"
    with path.open("xb") as stream:
        stream.truncate(100_000_000)
    permit = authorized(path)
    authorize(path, permit)
    with path.open("ab") as stream:
        stream.write(b"x")
    with pytest.raises(ValueError, match="100 MB"):
        authorize(path, permit)


@pytest.mark.parametrize(
    ("length", "observed"), [("30", 30000), ("180", 180000), ("29.999", None), ("180.001", None)]
)
def test_duration_limit_at_input(length: str, observed: int | None) -> None:
    from andaaz.local import shared_ms

    streams = [{"codec_type": "audio"}, {"codec_type": "video"}]
    if observed is None:
        with pytest.raises(ValueError, match="30 to 180"):
            shared_ms(length, streams)
    else:
        assert shared_ms(length, streams) == observed
