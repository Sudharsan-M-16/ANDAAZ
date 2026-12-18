"""Explicit local-only live capture or strictly offline verification of the saved trace."""

import argparse
import asyncio
import subprocess
from pathlib import Path
from uuid import uuid4

from andaaz.alignment import TIMEOUT_SECONDS, parse_answer
from andaaz.contracts import Visual
from andaaz.evidence import Result
from andaaz.inputs import development_source, digest
from andaaz.media import frame_path, read_image
from andaaz.pipeline import LESSON, SNAPSHOT
from andaaz.proof import PROOF, Probe, Proof, verify_archive, verify_proof
from andaaz.strands_local import StrandsLocal


async def check() -> None:
    result = Result.model_validate_json(SNAPSHOT.read_bytes())
    if result.source != development_source() or digest(LESSON / "result.json") != digest(SNAPSHOT):
        raise ValueError("unexpected recording, run make replay")
    provider = StrandsLocal()
    if provider.info != result.provider:
        raise ValueError("provider differs from the recorded run")
    print(provider.info.model_dump_json(), flush=True)
    moment = next(m for m in result.moments if m.cue == "hydrate")
    line = result.transcript.utterances[moment.utterance_index]
    probes: list[Probe] = []
    folder = Path("artifacts/probes") / uuid4().hex
    folder.mkdir(parents=True)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, timeout=5).strip()
    for order in (moment.candidates, moment.candidates[::-1]):
        paths = [frame_path(LESSON, sample.at_ms) for sample in order]
        if any(digest(p) != s.sha256 for p, s in zip(paths, order, strict=True)):
            raise ValueError("changed image")
        print(
            f"FRESH · Strands Agent.invoke_async · 1 quote + 3 JPEGs · {[f.at_ms for f in order]} ms",
            flush=True,
        )
        try:
            async with asyncio.timeout(TIMEOUT_SECONDS):
                raw = await provider.choose(line, tuple(read_image(p) for p in paths))
        finally:
            (folder / "turns.jsonl").write_text(
                "".join(t.model_dump_json() + "\n" for t in provider.turns)
            )
        choice = parse_answer(raw)
        print(choice.model_dump_json(), flush=True)
        if not isinstance(choice, Visual):
            raise ValueError("No matching image. Keep this attempt as an abstention.")
        selected = order["ABC".index(choice.frame_id)].at_ms
        turn = provider.turns[-1]
        print(
            f"Selected source ms {selected} · {turn.elapsed_ms} ms · {turn.input_tokens} in / {turn.output_tokens} out · {turn.stop}",
            flush=True,
        )
        probes.append(Probe(turn=turn, response=raw, selected_ms=selected))
    proof = Proof(
        schema_version="1.0",
        execution="fresh",
        commit=commit,
        snapshot_sha256=digest(SNAPSHOT),
        provider=provider.info,
        forward=probes[0],
        reversed=probes[1],
    )
    path = folder / PROOF.name
    path.write_text(proof.model_dump_json(indent=2) + "\n")
    print(f"Trace {path} sha256={digest(path)}")
    verify_proof(proof, result, digest(SNAPSHOT))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    if parser.parse_args().offline:
        proof = verify_archive()
        print("Recorded Strands proof verified offline. No inference made by this check.")
        print(proof.provider.route, proof.provider.model, proof.provider.digest[:12])
        print(
            f"Forward {proof.forward.selected_ms} ms · reversed {proof.reversed.selected_ms} ms · trace {digest(PROOF)}"
        )
    else:
        asyncio.run(check())
