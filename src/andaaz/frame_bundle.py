"""Immutable private candidate export. Only generated ZIPs are ever opened here."""

import hashlib
import io
import json
import zipfile
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from andaaz.cache import fingerprint
from andaaz.frame_grid import Quality, Visibility, extended_bounds, grid, pick, selected
from andaaz.statements import verify
from andaaz.stills import DISPLAY, MODEL, Proxy
from andaaz.v1 import Candidates, CueCandidate, Frame, Transcript, parse

VERSION = "two-renditions-v1"
MAX_PACK = 95_000_000
type Bounds = tuple[int, int]
type Views = tuple[tuple[Quality, Visibility], ...]


def job_for(speech: Candidates, extend: bool) -> str:
    return "j" + fingerprint(VERSION, speech.model_dump(mode="json"), extend)[:32]


@dataclass(frozen=True)
class Bundle:
    evidence: Candidates
    content: bytes


def propose(
    proxy: Proxy, speech: Candidates, duration: int, extend: bool
) -> dict[str, tuple[Bounds, Views]]:
    """Measure each qualifying PTS once, even when cue windows overlap."""
    windows: dict[str, dict[Bounds, tuple[int, ...]]] = {}
    centers: dict[str, int] = {}
    for c in speech.cues:
        if not c.needs_visual:
            continue
        base = (c.window_start_ms, c.window_end_ms)
        center = centers[c.cue_id] = (c.start_ms + c.end_ms) // 2
        bounds = [base]
        if extend:
            bounds.append(extended_bounds(*base, duration))
        windows[c.cue_id] = {b: grid(proxy.times, *b, center) for b in bounds}
    metrics = proxy.qualities(
        tuple(sorted({v for w in windows.values() for ticks in w.values() for v in ticks}))
    )
    chosen: dict[str, tuple[Bounds, Views]] = {}
    for key, schedules in windows.items():
        best = -1
        for b, ticks in schedules.items():
            views = pick(tuple(metrics[t] for t in ticks), *b, centers[key])
            usable = sum(h == "OK" for _, h in views)
            if usable > best:
                chosen[key] = b, views
                best = usable
            if usable >= 2:
                break
    return chosen


def _add(output: zipfile.ZipFile, key: str, data: bytes) -> None:
    info = zipfile.ZipInfo(key)
    info.external_attr = 0o600 << 16
    output.writestr(info, data)


def _attach(
    output: zipfile.ZipFile,
    prefix: str,
    proxy: Proxy,
    cue: CueCandidate,
    bounds: Bounds,
    views: Views,
    display: dict[int, bytes],
    model: dict[int, bytes],
) -> CueCandidate:
    frames: list[Frame] = []
    for n, (q, hint) in enumerate(views, 1):
        label = f"{cue.cue_id}-f{n:02d}"
        small = model[q.at]
        full = display[q.at]
        key = f"{prefix}/model/{label}.jpg"
        if full == small:
            raise ValueError("renditions must be distinct")
        _add(output, key, small)
        _add(output, f"{prefix}/display/{label}.jpg", full)
        frames.append(
            Frame(
                frame_id=label,
                timestamp_ms=q.at,
                width=DISPLAY[0],
                height=DISPLAY[1],
                blur_score=q.variance,
                luminance=q.mean,
                visibility_hint=hint,
                sha256=hashlib.sha256(full).hexdigest(),
                model_sha256=hashlib.sha256(small).hexdigest(),
                proxy_sha256=proxy.sha256,
                storage_key=key,
                display_asset_id=label,
            )
        )
    enriched = cue.model_copy(
        update={
            "candidate_frames": tuple(frames),
            "window_start_ms": bounds[0],
            "window_end_ms": bounds[1],
        }
    )
    if parse("cue_candidate", enriched.model_dump_json().encode()) != enriched:
        raise ValueError("unbound cue")
    return enriched


def build(
    path: Path,
    source: Transcript,
    speech: Candidates,
    expected_job: str,
    run: UUID,
    *,
    extend: bool = False,
) -> Bundle:
    """Recompute from the attributed transcript and original normalized media, never a submitted path."""
    verify(source, speech, expected_job, speech.run_id, draft=source.source == "ASR")
    proxy = Proxy.open(path, source.proxy_sha256, source.duration_ms)
    proposal = propose(proxy, speech, source.duration_ms, extend)
    wanted = tuple(sorted({q.at for _, views in proposal.values() for q, _ in views}))
    display = proxy.jpegs(wanted, DISPLAY)
    model = proxy.jpegs(wanted, MODEL)
    job = job_for(speech, extend)
    prefix = f"private/{job}/{run}"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", allowZip64=False) as output:
        cues = tuple(
            _attach(output, prefix, proxy, c, *proposal[c.cue_id], display, model)
            if c.needs_visual
            else c
            for c in speech.cues
        )
        evidence = Candidates(
            schema_version="1.0",
            job_id=job,
            run_id=run,
            proxy_sha256=proxy.sha256,
            truncated_cues=speech.truncated_cues,
            cues=cues,
        )
        data = evidence.model_dump_json().encode()
        if parse("candidates", data) != evidence:
            raise ValueError("inconsistent frame evidence")
        # Private index carries only the eligibility decision, never inferred meaning.
        index = {
            "version": VERSION,
            "speech_job": expected_job,
            "speech_run": str(speech.run_id),
            "extend_sparse_windows": extend,
            "display_size": DISPLAY,
            "model_size": MODEL,
            "cues": {
                c.cue_id: {"status": status, "eligible": eligible}
                for c in cues
                for status, eligible in (selected(c),)
            },
        }
        _add(output, f"{prefix}/candidates.json", data)
        _add(
            output,
            f"{prefix}/inspection.json",
            json.dumps(index, sort_keys=True, separators=(",", ":")).encode(),
        )
    proxy.check()
    if buffer.tell() > MAX_PACK:
        raise ValueError("private bundle too large")
    return Bundle(evidence, buffer.getvalue())
