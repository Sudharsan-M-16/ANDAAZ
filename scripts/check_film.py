"""Require actual Strands execution and verify the edited offline competition film."""

import argparse
import json
import re
import subprocess
from pathlib import Path

import numpy as np

from andaaz.alignment import parse_answer
from andaaz.evidence import Result
from andaaz.inputs import digest
from andaaz.pipeline import SNAPSHOT
from andaaz.proof import Proof, verify_archive, verify_proof

BASE = Path("artifacts/film")
KIT = Path("artifacts/submission")
RECORD = Path("docs/release/film.json")
TRACE = RECORD.with_name("film-proof.json")
CAPTIONS = Path("docs/submission/ANDAAZ.en.srt")
EDIT = Path("scripts/film/edit.json")
FREEZE = RECORD.with_name("candidate.json")
VIDEO = KIT / "ANDAAZ.mp4"
COVER = KIT / "thumbnail.jpg"
STAGES = {"start": 99.4, "first": 107.8, "reverse": 111.1, "exit": 115.3}
COMMAND = "52676bc575f23df3e340cff4a941af677b4b68287d78ec15341e479f03bb1625"


def check_command(proof: Proof, log: Path) -> None:
    verify_archive()
    result = Result.model_validate_json(SNAPSHOT.read_bytes())
    verify_proof(proof, result, digest(SNAPSHOT))
    if digest(log) != COMMAND:
        raise ValueError("changed filmed stdout")
    lines = log.read_text().splitlines()
    if len(lines) != 9 or lines[1] != proof.provider.model_dump_json():
        raise ValueError("unverified model in filmed output")
    for probe, order, offset in (
        (proof.forward, [26625, 29375, 30750], 2),
        (proof.reversed, [30750, 29375, 26625], 5),
    ):
        t = probe.turn
        observed = [
            f"FRESH · Strands Agent.invoke_async · 1 quote + 3 JPEGs · {order} ms",
            parse_answer(probe.response).model_dump_json(),
            f"Selected source ms {probe.selected_ms} · {t.elapsed_ms} ms · "
            f"{t.input_tokens} in / {t.output_tokens} out · {t.stop}",
        ]
        if lines[offset : offset + 3] != observed or probe.selected_ms != 30750:
            raise ValueError("filmed turn does not match command output")
    if not lines[-1].endswith(f" sha256={digest(TRACE)}") or proof != Proof.model_validate_json(
        TRACE.read_bytes()
    ):
        raise ValueError("incorrect filmed proof")


def stamp(seconds: float) -> str:
    millis = round(seconds * 1000)
    return f"00:{millis // 60000:02d}:{millis // 1000 % 60:02d},{millis % 1000:03d}"


def verify_captions(text: str) -> None:
    plan = json.loads(EDIT.read_bytes())
    cues: list[tuple[float, str, str]] = plan["captions"]
    expected: list[str] = []
    if not cues or cues[0][0] != 0:
        raise ValueError("missing opening caption")
    for i, (start, label, line) in enumerate(cues):
        end = cues[i + 1][0] if i + 1 < len(cues) else float(plan["end"])
        if not start < end or not line.strip() or len(line) / (end - start) > 18:
            raise ValueError("timing or caption density")
        prefix = "[Cook] " if label == "Source audio" else ""
        expected.append(f"{i + 1}\n{stamp(start)} --> {stamp(end)}\n{prefix}{line}\n")
    if text != "\n".join(expected):
        raise ValueError("captions differ from cut")


def source_manifest() -> dict[str, str]:
    tracked = [TRACE, CAPTIONS, FREEZE, *sorted(Path("scripts/film").glob("*.*"))]
    return {str(path): digest(path) for path in tracked}


def receipts() -> None:
    check_command(Proof.model_validate_json(TRACE.read_bytes()), Path(f"evidence/{COMMAND}.txt"))
    verify_captions(CAPTIONS.read_text())
    if json.loads(EDIT.read_bytes())["recordings"]["probe/command.txt"] != COMMAND:
        raise ValueError("wrong recording selected")
    print("Filmed Strands command verified against both SDK turns, JPEG order and source times.")


def probe(path: Path) -> list[dict[str, str]]:
    data = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)], timeout=12
    )
    return json.loads(data)["streams"]


def video_info(streams: list[dict[str, str]]) -> None:
    if len(streams) != 2:
        raise ValueError("expected one picture and one audio stream")
    video, audio = streams
    seconds = float(json.loads(EDIT.read_bytes())["end"])
    if not (
        165 <= seconds <= 175
        and video["codec_name"] == "h264"
        and int(video["width"]) == 1920
        and int(video["height"]) == 1080
        and video["pix_fmt"] == "yuv420p"
        and video["r_frame_rate"] == "25/1"
        and int(video["nb_frames"]) == round(25 * seconds)
        and audio["codec_name"] == "aac"
        and int(audio["channels"]) == 2
        and int(audio["sample_rate"]) == 48_000
        and all(float(stream["duration"]) == seconds for stream in streams)
    ):
        raise ValueError("unexpected film format or length")
    print(f"1920x1080 · 25 fps · H.264 + AAC stereo · {seconds} s · {video['nb_frames']} frames")


def pixels(file: Path, seconds: float) -> bytes:
    # Only the upper 900 rows carry the original recording. The bottom strip is narration.
    return subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-ss",
            str(seconds),
            "-i",
            str(file),
            "-vf",
            "crop=1920:900:0:0,scale=960:450:flags=area,format=gray",
            "-frames:v",
            "1",
            "-f",
            "rawvideo",
            "-",
        ],
        timeout=15,
    )


def compare(reference: bytes, output: bytes) -> float:
    if len(reference) != 960 * 450 or len(output) != len(reference):
        raise ValueError("missing command frame")
    delta = np.abs(
        np.frombuffer(reference, np.uint8).astype(np.int16) - np.frombuffer(output, np.uint8)
    )
    # Allow codec rounding. Reject a different screen or even an absent exit banner.
    if delta.mean() > 4 or np.count_nonzero(delta > 36) > delta.size * 0.001:
        raise ValueError("visible Strands command does not match recorded screen")
    return round(float(delta.mean()), 3)


def media() -> dict[str, str]:
    video_info(probe(VIDEO))
    (cover,) = probe(COVER)
    if (int(cover["width"]), int(cover["height"])) != (
        1280,
        720,
    ) or COVER.stat().st_size > 2_000_000:
        raise ValueError("unexpected thumbnail")
    verify_captions((KIT / CAPTIONS.name).read_text())
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-xerror",
            "-v",
            "error",
            "-i",
            str(VIDEO),
            "-map",
            "0",
            "-f",
            "null",
            "-",
        ],
        check=True,
        timeout=120,
    )
    level = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostdin",
            "-i",
            str(VIDEO),
            "-vn",
            "-af",
            "ebur128=peak=true:framelog=verbose",
            "-f",
            "null",
            "-",
        ],
        check=True,
        timeout=120,
        stderr=subprocess.PIPE,
        text=True,
    ).stderr
    volume = float(re.findall(r"I:\s+([-\d.]+) LUFS", level)[-1])
    peak = float(re.findall(r"Peak:\s+([-\d.]+) dBFS", level)[-1])
    if not (-23 <= volume <= -13 and peak <= -1.0):
        raise ValueError("audio needs review")
    print(
        f"Full decode passed · {volume} LUFS · {peak} dB true peak · 1280x720 cover and SRT verified"
    )
    return {path.name: digest(path) for path in (VIDEO, COVER, KIT / CAPTIONS.name)}


def inspect_capture() -> dict[str, str]:
    plan = json.loads(EDIT.read_bytes())
    record = json.loads((BASE / "capture.json").read_bytes())
    rc = json.loads(FREEZE.read_bytes())
    if record["product"] != rc["product_commit"] or record["manifest"] != rc["manifest_sha256"]:
        raise ValueError("wrong app in capture")
    controls = {event["label"]: event["media_ms"] for event in record["events"]}
    for label, time in (
        ("Pause before water", 28750),
        ("Pause at chosen frame", 30750),
        ("Pause at sugar", 42125),
        ("Play mixing utterance", 44300),
    ):
        if controls.get(label) != time:
            raise ValueError("unexpected player position")
    names = ["interaction.webm", "probe/command.webm", "probe/command.txt"]
    inputs = {p: digest(BASE / p) for p in names}
    if inputs != plan["recordings"] or record["movie_sha256"] != inputs["interaction.webm"]:
        raise ValueError("command or playback recording changed")
    for name in ("capture.json", "probe/timestamps.json", "probe/proof.json"):
        inputs[name] = digest(BASE / name)
    probe_doc = json.loads((BASE / "probe/timestamps.json").read_bytes())
    if probe_doc["proof_sha256"] != digest(TRACE) or inputs["probe/proof.json"] != digest(TRACE):
        raise ValueError("another probe supplied")
    for root, photos in (("screen", record["photos"]), ("probe", probe_doc["photos"])):
        for key, entry in photos.items():
            if not re.fullmatch("[a-z]+", key):
                raise ValueError("invalid screen key")
            name = f"{root}/{key}.png"
            expected = entry if root == "probe" else entry["sha256"]
            if digest(BASE / name) != expected:
                raise ValueError("changed capture")
            inputs[name] = expected
    for stage, at in STAGES.items():
        name = f"probe/{stage}.png"
        if name not in inputs:
            raise ValueError("no corresponding capture")
        score = compare(pixels(BASE / name, 0), pixels(VIDEO, at))
        print(f"Recorded command · {stage} at {at}s · mean absolute luma difference {score}/255")
    return inputs


def main() -> None:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--receipts", action="store_true")
    mode.add_argument("--seal", action="store_true")
    mode.add_argument("--with-captures", action="store_true")
    args = parser.parse_args()
    receipts()
    record: dict[str, object] = {
        "command_sha256": COMMAND,
        "sources": source_manifest(),
        "checkpoints_seconds": STAGES,
    }
    if not args.receipts:
        record["media"] = media()
    if args.with_captures or args.seal:
        record["recordings"] = inspect_capture()
    if args.seal:
        with RECORD.open("x") as file:
            file.write(json.dumps(record, indent=2, sort_keys=True) + "\n")
    locked = json.loads(RECORD.read_bytes())
    if any(locked[k] != v for k, v in record.items()):
        raise ValueError("film or evidence changed after review")
    if args.receipts:
        print("Checked the film record and captions. Media checks run separately.")
    else:
        print(f"Verified reviewed cut {locked['media'][VIDEO.name]}")


if __name__ == "__main__":
    main()
