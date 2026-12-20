"""Crash boundaries for private jobs, using synthetic inputs and no model calls."""

import json
import sys
import wave
from pathlib import Path
from typing import Never

import pytest

from andaaz.contracts import Asr, Sample, Transcript, Utterance
from andaaz.evidence import sample_times
from andaaz.inputs import digest
from andaaz.local import Clocks, LocalSource, Permit
from andaaz.media import AUDIO, VIDEO, frame_path
from andaaz.session import STATE, inventory, read_state

ROOT = Path(__file__).resolve().parents[1]
with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(ROOT), *sys.path])
    from scripts import ingest


def forbidden(*_: object) -> Never:
    pytest.fail("unexpected repeated work")


def waveform(folder: Path, data: bytes) -> None:
    with wave.open(str(folder / AUDIO), "wb") as file:
        file.setparams((1, 2, 16000, 0, "NONE", ""))
        file.writeframes(data)


def normalize(_path: Path, folder: Path, _source: LocalSource) -> frozenset[int]:
    (folder / VIDEO).write_bytes(b"synthetic proxy")
    waveform(folder, b"\x00\x10" * (_source.end_ms * 16))
    return frozenset({0, 125})


def transcript(
    folder: Path, source: LocalSource, words: str = "Hello."
) -> tuple[Transcript, Clocks]:
    return Transcript(
        source_sha256=source.sha256,
        utterances=(Utterance(start_ms=0, end_ms=3000, text=words),),
        provenance=Asr(
            kind="asr",
            engine="faster-whisper",
            version="fixture",
            model="Systran/faster-whisper-small.en",
            revision="a" * 40,
            audio_sha256=digest(folder / AUDIO),
            config_sha256="b" * 64,
        ),
    ), ((),)


@pytest.fixture
def job(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Permit]:
    monkeypatch.chdir(tmp_path)
    ingest.INBOX.mkdir(parents=True, mode=0o700)
    for key in ("docs", "data/sources"):
        Path(key).symlink_to(ROOT / key, target_is_directory=True)
    path = ingest.INBOX / "recording"
    path.write_bytes(b"synthetic input")
    permit = Permit(
        authority="owner",
        local_processing=True,
        public_use=False,
        sha256=digest(path),
        dish="Test",
        credit="Owner",
        permission_ref="unit test",
    )
    (ingest.INBOX / "permission.json").write_text(permit.model_dump_json())
    monkeypatch.setattr(ingest, "_pause_requested", False)
    monkeypatch.setattr(ingest, "speech_model", lambda: None)
    monkeypatch.setattr(ingest, "normalize", normalize)
    monkeypatch.setattr(ingest, "speech_with_clocks", transcript)

    def inspect(_path: Path) -> int:
        return 32000

    def times(_path: Path, _length: int) -> frozenset[int]:
        return frozenset({0, 125})

    monkeypatch.setattr(ingest, "inspect_input", inspect)
    monkeypatch.setattr(ingest, "decoded_times", times)
    monkeypatch.setattr(ingest, "StrandsLocal", forbidden)
    return path, permit


def pending(permit: Permit) -> Path:
    stage = ingest.pending(permit)
    assert stage is not None
    return stage


def test_stop_before_transcription(
    job: tuple[Path, Permit], monkeypatch: pytest.MonkeyPatch
) -> None:
    def pause(path: Path, folder: Path, source: LocalSource) -> frozenset[int]:
        grid = normalize(path, folder, source)
        monkeypatch.setattr(ingest, "_pause_requested", True)
        return grid

    monkeypatch.setattr(ingest, "normalize", pause)
    monkeypatch.setattr(ingest, "speech_with_clocks", forbidden)
    ingest.process(*job)
    stage = pending(job[1])
    assert (stage / STATE).is_file()
    assert not (stage / "transcript.json").exists()
    monkeypatch.setattr(ingest, "normalize", forbidden)
    monkeypatch.setattr(ingest, "_pause_requested", False)
    before = inventory(stage, completed=True)
    ingest.process(*job, "status")
    assert inventory(stage, completed=True) == before
    monkeypatch.setattr(ingest, "speech_with_clocks", transcript)
    ingest.process(*job, "resume")
    assert ingest.existing().name == job[1].sha256


def test_interrupted_asr_is_never_reissued(
    job: tuple[Path, Permit], monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object) -> Never:
        raise RuntimeError("lost process")

    monkeypatch.setattr(ingest, "speech_with_clocks", fail)
    with pytest.raises(RuntimeError, match="lost process"):
        ingest.process(*job)
    monkeypatch.setattr(ingest, "speech_with_clocks", forbidden)
    for command in ("process", "step", "resume", "status", "prepare"):
        with pytest.raises(ValueError, match=r"review|paused"):
            ingest.process(*job, command)


@pytest.mark.parametrize("unbound", [False, True])
def test_pause_after_frames_before_provider(
    job: tuple[Path, Permit], monkeypatch: pytest.MonkeyPatch, unbound: bool
) -> None:
    def pause(
        folder: Path, source: LocalSource, line: Utterance, _times: frozenset[int]
    ) -> tuple[Sample, ...]:
        frames: list[Sample] = []
        for name, at in sample_times(line, 0):
            path = frame_path(folder, at)
            path.write_bytes(b"fixture")
            frames.append(
                Sample(frame_id=name, at_ms=at, sha256=digest(path), source_sha256=source.sha256)
            )
        if unbound:
            (folder / "unrelated.jpg").write_bytes(b"extra")
        monkeypatch.setattr(ingest, "_pause_requested", True)
        return tuple(frames)

    monkeypatch.setattr(ingest, "frames", pause)

    def action(path: Path, source: LocalSource) -> tuple[Transcript, Clocks]:
        return transcript(path, source, "Stir in the spices.")

    monkeypatch.setattr(ingest, "speech_with_clocks", action)
    if unbound:
        with pytest.raises(ValueError, match="checkpoint content changed"):
            ingest.process(*job)
        return
    ingest.process(*job)
    stage = pending(job[1])
    state = read_state(stage, job[1])
    assert not state.pending and not state.moments
    assert len(list(stage.glob("frame-*.jpg"))) == 3 and not list(stage.glob("turns-*"))
    ingest.process(*job, "status")
    next(stage.glob("frame-*.jpg")).write_bytes(b"damaged")
    with pytest.raises(ValueError, match="checkpoint content changed"):
        ingest.process(*job, "resume")


@pytest.mark.parametrize("damage", ["none", "extra", "result", "seal", "authority"])
def test_power_loss_before_rename(
    job: tuple[Path, Permit], monkeypatch: pytest.MonkeyPatch, damage: str
) -> None:
    def crash(*_: object) -> Never:
        raise RuntimeError("rename interrupted")

    with monkeypatch.context() as m:
        m.setattr(Path, "rename", crash)
        with pytest.raises(RuntimeError, match="rename interrupted"):
            ingest.process(*job)
    stage = pending(job[1])
    seal = stage / "integrity.json"
    expected = seal.read_bytes()
    monkeypatch.setattr(ingest, "normalize", forbidden)
    monkeypatch.setattr(ingest, "speech_with_clocks", forbidden)
    if damage == "extra":
        (stage / "extra").write_bytes(b"surprise")
    elif damage == "result":
        result = stage / "result.json"
        result.write_bytes(result.read_bytes() + b"\n")
    elif damage == "seal":
        seal.write_bytes(b"{}")
    elif damage == "authority":
        p = job[1].model_copy(update={"permission_ref": "new"})
        (ingest.INBOX / "permission.json").write_text(p.model_dump_json())
    before = inventory(stage, completed=True)
    if damage != "none":
        for command in ("status", "resume"):
            with pytest.raises(ValueError):
                ingest.process(*ingest.request(), command)
        assert before == inventory(stage, completed=True)
        assert not (ingest.JOBS / job[1].sha256).exists()
        return
    ingest.process(*job, "status")
    assert inventory(stage, completed=True) == before
    assert not (ingest.JOBS / job[1].sha256).exists()
    ingest.process(*job, "resume")
    assert (ingest.existing() / seal.name).read_bytes() == expected


def test_permission_change_during_asr(
    job: tuple[Path, Permit], monkeypatch: pytest.MonkeyPatch
) -> None:
    def revoke(path: Path, source: LocalSource) -> tuple[Transcript, Clocks]:
        changed = job[1].model_copy(update={"permission_ref": "replacement"})
        (ingest.INBOX / "permission.json").write_text(changed.model_dump_json())
        return transcript(path, source)

    monkeypatch.setattr(ingest, "speech_with_clocks", revoke)
    with pytest.raises(ValueError, match="authorization has changed"):
        ingest.process(*job)
    assert not (pending(job[1]) / "transcript.json").exists()
    assert not (ingest.JOBS / job[1].sha256).exists()


def test_never_restart_unidentified_job(
    job: tuple[Path, Permit], monkeypatch: pytest.MonkeyPatch
) -> None:
    ingest.process(*job, "prepare")
    stage = pending(job[1])
    (stage / "permission.json").unlink()
    monkeypatch.setattr(ingest, "normalize", forbidden)
    with pytest.raises(ValueError, match="review"):
        ingest.process(*job)


def test_transcription_receipt_survives_reopen_and_rejects_changed_timing(
    job: tuple[Path, Permit],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ingest.process(*job)
    folder = ingest.existing()
    meta = folder / "asr-run.json"
    row = ingest.SpeechRun.model_validate_json(meta.read_bytes())
    assert row.runtime_ms >= 0 and row.provenance.revision == "a" * 40
    assert row.transcript_sha256 == digest(folder / "transcript.json")
    assert row.clocks_sha256 == digest(folder / "clocks.json")
    assert row.proxy_sha256 == digest(folder / VIDEO)
    assert (row.compute_type, row.beam_size, row.word_timestamps, row.language) == (
        "int8",
        5,
        True,
        "en",
    )
    assert not meta.stat().st_mode & 0o077
    monkeypatch.setattr(ingest, "speech_with_clocks", forbidden)
    assert ingest.existing() == folder
    meta.write_bytes(
        row.model_copy(update={"runtime_ms": row.runtime_ms + 1}).model_dump_json().encode()
    )
    with pytest.raises(ValueError):
        ingest.existing()


def test_new_english_job_exports_with_unknown_scores_and_no_measurements(
    job: tuple[Path, Permit],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from scripts import library, statements

    def clocks(_folder: Path, length: int) -> frozenset[int]:
        return frozenset(range(0, length, 125))

    monkeypatch.setattr(library, "decoded_times", clocks)

    def phrase(folder: Path, source: LocalSource) -> tuple[Transcript, Clocks]:
        return transcript(folder, source, "Two spoons ghee.")

    monkeypatch.setattr(ingest, "speech_with_clocks", phrase)
    ingest.process(*job)
    doc = statements.load("edition")
    assert doc.automated and doc.speech.model_revision == "a" * 40
    assert doc.speech.segments[0].uncertain()
    cues, created = statements.save(doc, lambda: statements.load("edition"))
    assert created and not any(c.explicit_amounts for c in cues.cues)


@pytest.mark.parametrize("reason", ["BELOW_GATE", "NO_VOICE", "EMPTY_ASR", "ALL_SILENT"])
def test_irrelevant_audio_never_retries_asr_and_leaves_auditable_stop(
    job: tuple[Path, Permit],
    monkeypatch: pytest.MonkeyPatch,
    reason: str,
) -> None:
    from scripts import retire

    from andaaz.local import NoSpeech

    def media(path: Path, folder: Path, src: LocalSource) -> frozenset[int]:
        grid = normalize(path, folder, src)
        if reason == "BELOW_GATE":
            waveform(folder, bytes(src.end_ms * 32))
        if reason == "ALL_SILENT":
            waveform(folder, bytes(4 * 32000) + b"\x00\x10" * (28 * 16000))
        return grid

    def missing(folder: Path, src: LocalSource) -> tuple[Transcript, Clocks]:
        if reason == "ALL_SILENT":
            return transcript(folder, src, "Two teaspoons of sugar.")
        raise NoSpeech(
            "no timed speech recognized" if reason == "EMPTY_ASR" else "no speech detected"
        )

    monkeypatch.setattr(ingest, "normalize", media)
    if reason == "BELOW_GATE":
        monkeypatch.setattr(ingest, "speech_model", forbidden)
    monkeypatch.setattr(
        ingest, "speech_with_clocks", forbidden if reason == "BELOW_GATE" else missing
    )
    with pytest.raises(NoSpeech, match=reason):
        ingest.process(*job)
    stage = pending(job[1])
    proof = stage / "speech-screen.json"
    assert proof.exists() and not (stage / "transcript.json").exists()
    assert (b"teaspoons" in proof.read_bytes()) == (reason == "ALL_SILENT")
    before = inventory(stage, completed=True)
    monkeypatch.setattr(ingest, "speech_with_clocks", forbidden)
    monkeypatch.setattr(ingest, "speech_model", forbidden)
    for mode in ("process", "resume", "status", "step"):
        with pytest.raises(NoSpeech, match=reason):
            ingest.process(*job, mode)
    assert inventory(stage, completed=True) == before
    plan = retire.preview()
    assert proof in {item.path for item in plan.files}
    assert retire.apply(plan.confirmation) == len(plan.files)
    assert not proof.exists()


def test_only_zero_lines_are_removed_before_detection_and_captioning(
    job: tuple[Path, Permit],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def media(path: Path, folder: Path, src: LocalSource) -> frozenset[int]:
        grid = normalize(path, folder, src)
        waveform(folder, bytes(4 * 32000) + b"\x01\x00" * (4 * 16000) + b"\x00\x10" * (24 * 16000))
        return grid

    def decode(folder: Path, src: LocalSource) -> tuple[Transcript, Clocks]:
        raw, _ = transcript(folder, src, "Dangerous invented phrase")
        return raw.model_copy(
            update={
                "utterances": (
                    *raw.utterances,
                    Utterance(start_ms=4500, end_ms=5000, text="Quiet comment."),
                    Utterance(start_ms=12000, end_ms=12500, text="Goodbye."),
                )
            }
        ), ((), (), ())

    monkeypatch.setattr(ingest, "normalize", media)
    monkeypatch.setattr(ingest, "speech_with_clocks", decode)
    ingest.process(*job)
    folder = ingest.existing()
    for name in ("transcript.json", "captions.vtt", "result.json"):
        payload = (folder / name).read_bytes()
        assert (
            b"invented" not in payload and b"Quiet comment." in payload and b"Goodbye." in payload
        )
    source = read_state(folder, job[1], completed=True).source
    screen = ingest.verified_screen(folder, source)
    assert [item.reason for item in screen.lines] == ["DIGITAL_SILENCE", "QUIET", "KEEP"]
    assert screen.original and "invented" in screen.original.utterances[0].text
    target = folder / "speech-screen.json"
    target.write_bytes(target.read_bytes().replace(b"DIGITAL_SILENCE", b"KEEP"))
    with pytest.raises(ValueError, match="acoustic record"):
        ingest.verified_screen(folder, source)
    with pytest.raises(ValueError):
        ingest.existing()


def test_local_process_stops_before_speech_and_normalization_on_quota(
    job: tuple[Path, Permit], monkeypatch: pytest.MonkeyPatch
) -> None:
    from uuid import uuid4

    from andaaz.allowance import Allowance, BudgetError, identity

    ledger = Allowance()
    for i in range(5):
        ledger.finish(ledger.begin(identity({"test": i}), uuid4()), "FAILED")
    monkeypatch.setattr(ingest, "normalize", forbidden)
    monkeypatch.setattr(ingest, "speech_with_clocks", forbidden)
    with pytest.raises(BudgetError, match="QUOTA_EXHAUSTED"):
        ingest.process(*job)
    assert ingest.pending(job[1]) is None and len(ledger.entries()) == 5


def test_resumed_owner_process_uses_one_run_and_repeat_does_no_accounting(
    job: tuple[Path, Permit],
) -> None:
    from andaaz.allowance import Allowance

    ledger = Allowance()
    ingest.process(*job, "prepare")
    (paused,) = ledger.entries()
    assert paused.status == "PAUSED" and not paused.calls
    ingest.process(*job, "status")
    assert ledger.entries() == (paused,)
    ingest.process(*job, "resume")
    (ready,) = ledger.entries()
    assert ready.status == "READY" and ready.key == paused.key
    ingest.process(*job)
    assert ledger.entries() == (ready,)


def test_stage_cost_and_timing_receipt_survives_resume(
    job: tuple[Path, Permit], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    ingest.process(*job, "prepare")
    stage = pending(job[1])
    before = json.loads((stage / "checkpoint.json").read_text())
    assert before["times"]["assembly"] is None
    assert before["times"]["media"] >= 0
    asr = json.loads((stage / "asr-run.json").read_text())
    assert before["times"]["speech"] >= asr["runtime_ms"]
    capsys.readouterr()
    ingest.process(*job, "status")
    interim = capsys.readouterr().out
    assert "assembly pending" in interim and "0 cloud requests" in interim
    assert f"media {before['times']['media']} ms" in interim and "Hello" not in interim
    assert json.loads((stage / "checkpoint.json").read_bytes()) == before
    monkeypatch.setattr(ingest, "normalize", forbidden)
    monkeypatch.setattr(ingest, "speech_with_clocks", forbidden)
    ingest.process(*job, "resume")
    folder = ingest.existing()
    saved = (folder / "checkpoint.json").read_bytes()
    new = json.loads(saved)["times"]
    assert new["speech"] == before["times"]["speech"]
    assert new["media"] == before["times"]["media"]
    assert new["assembly"] >= 0
    capsys.readouterr()
    ingest.process(*job, "status")
    shown = capsys.readouterr().out
    for label in ("media", "speech", "detection", "frames", "alignment", "validation", "assembly"):
        assert f"{label} {new[label]} ms" in shown
    assert "0 input tokens" in shown and "0 output tokens" in shown
    assert "0 cloud requests" in shown and "0 invalid" in shown
    assert "Hello" not in shown and "unit test" not in shown
    assert (folder / "checkpoint.json").read_bytes() == saved
    altered = json.loads(saved)
    altered["times"]["speech"] += 1
    (folder / "checkpoint.json").write_bytes(json.dumps(altered).encode())
    with pytest.raises(ValueError):
        ingest.process(*job, "status")
    assert "Original stages" not in capsys.readouterr().out


def test_pre_timing_job_reports_missing_stages_without_backfill(
    job: tuple[Path, Permit], capsys: pytest.CaptureFixture[str]
) -> None:
    ingest.process(*job, "prepare")
    stage = pending(job[1])
    checkpoint = stage / STATE
    old = json.loads(checkpoint.read_bytes())
    old.pop("times", None)
    checkpoint.write_text(json.dumps(old))
    ingest.process(*job, "resume")
    folder = ingest.existing()
    assert "times" not in json.loads((folder / STATE).read_bytes())
    assert "Original stages unavailable" in capsys.readouterr().out
    assert ingest.tokens([1, None, 3]) == "unknown" and ingest.tokens([2, 3]) == "5"
