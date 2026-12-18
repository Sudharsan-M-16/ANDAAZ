"""Single-use held-out inference. No invocation on verification, scoring or replay."""

import argparse
import asyncio
import csv
import io
import json
import os
import resource
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter_ns, process_time_ns

from andaaz.alignment import parse_answer, select
from andaaz.cache import load
from andaaz.contracts import Moment, Record, Unavailable
from andaaz.evidence import Result, detect, truncated
from andaaz.inputs import digest, held_out_source, recording, speech_model
from andaaz.media import VIDEO, candidates, decoded_times, prepare
from andaaz.pipeline import export
from andaaz.proof import check_turn, verify_archive
from andaaz.scoring import Sheet, error_ms, match, predictions, score
from andaaz.speech import transcribe
from andaaz.strands_local import StrandsLocal
from andaaz.study import Freeze, Run, Trial, freeze, text_control, verify_run

LABELS = Path("evals/annotations/jollof-labels.json")
FIXED = Path("docs/evaluation/freeze.json")
PUBLIC = Path("evals/results")
DESTINATION = Path("frontend/public/held-out")


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def elapsed(start: int) -> int:
    return (perf_counter_ns() - start) // 1_000_000


def write_once(path: Path, obj: Record) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = obj.model_dump_json(indent=2) + "\n"
    if path.is_file() and path.read_text() == encoded:
        return
    with path.open("x") as handle:
        handle.write(encoded)
    print(f"{path} sha256={digest(path)}", flush=True)


def clean_commit() -> str:
    if subprocess.check_output(["git", "status", "--porcelain"], timeout=10):
        raise ValueError("commit the frozen code and protocol before proceeding")
    return subprocess.check_output(["git", "rev-parse", "HEAD"], timeout=5, text=True).strip()


def freeze_inputs() -> None:
    commit = clean_commit()
    source = held_out_source()
    folder, media = prepare(source, evaluation=True)
    if any(folder.glob("asr-*")) or any(folder.glob("vision-*")):
        raise ValueError("existing predictions in this excerpt prevent a blind freeze")
    speech_model()
    fixed = freeze(source, media, StrandsLocal().info, LABELS, commit, now())
    write_once(FIXED, fixed)
    print(f"{fixed.references} references, origin={fixed.origin}. No inference made.")


async def run_once() -> None:
    commit = clean_commit()
    verify_archive()
    fixed = Freeze.model_validate_json(FIXED.read_bytes())
    source = held_out_source()
    provider = StrandsLocal()
    speech_model()
    begin = now()
    t = perf_counter_ns()
    cpu = process_time_ns()
    folder, media = prepare(source, evaluation=True)
    if (
        fixed != freeze(source, media, provider.info, LABELS, fixed.code_commit, fixed.recorded_at)
        or any(folder.glob("asr-*"))
        or any(folder.glob("vision-*"))
    ):
        raise ValueError("frozen inputs changed or prior predictions present")
    # One exclusive, durable reservation before any ASR or agent work.
    job = Path("data/jobs") / digest(FIXED)
    job.mkdir(mode=0o700, parents=True)
    (job / "start.json").write_text(json.dumps({"commit": commit, "began": begin}))
    print(f"Holdout frozen at {commit}, lock {digest(FIXED)}", flush=True)
    stages = {"verified_media_and_config": elapsed(t)}
    tic = perf_counter_ns()
    pts = decoded_times(folder / VIDEO, source.length_ms)
    stages["decode_audit"] = elapsed(tic)
    tic = perf_counter_ns()
    transcript = transcribe(folder, source)
    stages["asr"] = elapsed(tic)
    tic = perf_counter_ns()
    steps = detect(transcript)
    stages["detector"] = elapsed(tic)
    print(
        f"ASR fresh · {len(transcript.utterances)} utterances · {len(steps)} cues · {truncated(transcript)} truncated",
        flush=True,
    )
    stages.update(frames=0, vision=0, text_only=0)
    trials: list[Trial] = []
    moments: list[Moment] = []
    for index, step in enumerate(steps):
        line = transcript.utterances[step.utterance_index]
        tic = perf_counter_ns()
        samples = candidates(folder, source, line)
        if not all(s.at_ms - source.start_ms in pts for s in samples):
            raise ValueError("candidate lacks an exact decoded presentation time")
        stages["frames"] += elapsed(tic)
        start_pos = len(provider.turns)
        tic = perf_counter_ns()
        answer, key, calls = await select(provider, folder, line, samples)
        stages["vision"] += elapsed(tic)
        vision = tuple(provider.turns[start_pos:])
        if not calls or calls != len(vision):
            raise ValueError("live call and SDK turn count disagree")
        if not isinstance(answer, Unavailable):
            raw = load(folder / f"vision-{key}.json")
            if raw is None or parse_answer(raw) != answer:
                raise ValueError("no raw decision for this selection")
            check_turn(vision[-1], line, samples, raw)
        moment = Moment(**step.model_dump(), candidates=samples, alignment=answer)
        moments.append(moment)
        tic = perf_counter_ns()
        control = text_control(provider, line, job / f"text-{index}.json")
        outcome = await control
        stages["text_only"] += elapsed(tic)
        if len(provider.turns) != start_pos + calls + 1:
            raise ValueError("text control turn count disagrees")
        trial = Trial(
            utterance_index=step.utterance_index,
            key=key,
            vision=vision,
            text=provider.turns[-1],
            control=outcome,
        )
        write_once(job / f"cue-{index}.json", trial)
        trials.append(trial)
        print(
            f"Cue {index + 1} · {calls} Strands vision turn(s) · {answer.kind} · text {outcome.status}",
            flush=True,
        )

    tic = perf_counter_ns()
    result = Result(
        schema_version=1,
        source=source,
        video_sha256=media.video_sha256,
        transcript=transcript,
        provider=provider.info,
        moments=tuple(moments),
    )
    path = export(result, folder, media, DESTINATION)
    stages["assemble_export"] = elapsed(tic)
    stages["comparison_total"] = elapsed(t)
    run = Run(
        schema_version="1.0",
        freeze_sha256=digest(FIXED),
        commit=commit,
        started=begin,
        snapshot_sha256=digest(path),
        media="verified-cache",
        asr="fresh",
        stages_ms=stages,
        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        process_cpu_ms=(process_time_ns() - cpu) // 1_000_000,
        calls=tuple(trials),
        metered_cost_usd=0,
    )
    write_once(job / "run.json", run)
    verify_run(run, result, fixed, digest(FIXED), digest(path))
    if result.source != source or provider.info != StrandsLocal().info:
        raise ValueError("source or model changed during the comparison")
    write_once(PUBLIC / "result.json", result)
    write_once(PUBLIC / "run.json", run)
    print(
        f"wall={stages['comparison_total']} ms · {len(provider.turns)} actual SDK turns · {run.peak_rss_kib} KiB max RSS (Python only)"
    )


def recorded() -> tuple[Run, Result]:
    fixed = Freeze.model_validate_json(FIXED.read_bytes())
    run = Run.model_validate_json((PUBLIC / "run.json").read_bytes())
    result = Result.model_validate_json((PUBLIC / "result.json").read_bytes())
    if result.source != held_out_source():
        raise ValueError("unapproved recording")
    verify_run(run, result, fixed, digest(FIXED), digest(PUBLIC / "result.json"))
    return run, result


def calculate() -> None:
    run, result = recorded()
    fixed = Freeze.model_validate_json(FIXED.read_bytes())
    if digest(LABELS) != fixed.labels_sha256:
        raise ValueError("reference file changed")
    sheet = Sheet.model_validate_json(LABELS.read_bytes())
    outputs = predictions(result, tuple(trial.control.measures for trial in run.calls))
    scores = score(sheet.rows, outputs)
    write_once(PUBLIC / "summary.json", scores)
    pairs = match(sheet.rows, outputs)
    table = io.StringIO()
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(
        (
            "reference",
            "cue",
            "matched",
            "visible_target",
            "missing_amount",
            "outcome",
            "candidate_error_ms",
            "nearest_ms",
            "nearest_error_ms",
            "selected_ms",
            "selected_error_ms",
            "amount_left_unknown",
            "text_left_unknown",
            "text_failures",
            "text_outside_grammar",
            "text_unquoted",
        )
    )
    for i, r in enumerate(sheet.rows):
        if i not in pairs:
            writer.writerow(
                (i + 1, None, 0, int(bool(r.targets)), int(r.unknown), "miss", *([None] * 10))
            )
    for j, p in enumerate(outputs):
        k = next((i for i in pairs if pairs[i] == j), None)
        row = sheet.rows[k] if k is not None else None
        visible = row is not None and bool(row.targets)
        writer.writerow(
            (
                k + 1 if k is not None else None,
                j + 1,
                int(row is not None),
                int(visible) if row else None,
                int(row.unknown) if row else None,
                p.outcome,
                min(error_ms(t, row) for t in p.candidates) if row and visible else None,
                p.nearest,
                error_ms(p.nearest, row) if row and visible else None,
                p.selected,
                error_ms(p.selected, row) if row and visible and p.selected is not None else None,
                int(p.measured.missing_amount),
                int(p.text.missing_amount) if p.text else None,
                int(p.text is None),
                p.text.unsupported if p.text else None,
                p.text.not_quoted if p.text else None,
            )
        )
    cases = PUBLIC / "per_case.csv"
    if not cases.exists() or cases.read_text() != table.getvalue():
        with cases.open("x") as out:
            out.write(table.getvalue())
    print(f"Cases {digest(cases)}")
    print(
        f"One held-out recording · {fixed.origin} · coverage {scores.cue_recall.count}/{scores.cue_recall.total}"
    )
    print(f"Result {digest(PUBLIC / 'summary.json')}. No inference made.")


def replay() -> None:
    _, result = recorded()
    folder, media = prepare(result.source, evaluation=True)
    for moment in result.moments:
        line = result.transcript.utterances[moment.utterance_index]
        if candidates(folder, result.source, line) != moment.candidates:
            raise ValueError("replayed frames differ from recorded evidence")
    export(result, folder, media, DESTINATION)
    print("Reassembled from recorded output. Zero model calls.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("source", "freeze", "run", "score", "replay", "check"))
    mode = parser.parse_args().mode
    if mode == "source":
        recording(held_out_source(), download=True, evaluation=True)
        print("Verified licensed Jollof recording")
    elif mode == "freeze":
        freeze_inputs()
    elif mode == "run":
        os.umask(0o077)
        asyncio.run(run_once())
    elif mode == "score":
        calculate()
    elif mode == "replay":
        replay()
    else:
        record, lesson = recorded()
        print(
            f"Verified {len(record.calls)} multimodal + text comparisons against frozen source and recorded result."
        )
