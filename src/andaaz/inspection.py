"""Bind a regenerated private candidate bundle to one local run and its validated results."""

import hashlib
import io
import zipfile
from dataclasses import dataclass
from uuid import UUID

from andaaz.allowance import identity
from andaaz.cache import fingerprint
from andaaz.card_file import assemble
from andaaz.claims import Answer, IntegrityError
from andaaz.contracts import Record
from andaaz.frame_bundle import MAX_PACK, Bundle
from andaaz.frame_grid import selected
from andaaz.local import Permit, check_partition
from andaaz.selection import Receipt, make_request, verify
from andaaz.v1 import Candidates, CueCandidate, Frame, Transcript, parse
from andaaz.v1_cards import CueCard, Provider, Unknown, Validation
from andaaz.v1_run import (
    Asset,
    Ingredient,
    Job,
    Manifest,
    Recipe,
    Result,
    Source,
    Stats,
    Trace,
    validate_run,
)

VERSION = "private-selection-v1"


@dataclass(frozen=True)
class Route:
    model: str
    revision: str
    prompt: str
    prompt_hash: str
    config: str


class Documents(Record):
    job: Job
    manifest: Manifest
    result: Result


@dataclass(frozen=True)
class Materials:
    evidence: Candidates
    assets: dict[str, bytes]

    @property
    def targets(self) -> tuple[CueCandidate, ...]:
        return tuple(c for c in self.evidence.cues if selected(c)[0] == "READY")

    def images(self, cue: CueCandidate) -> dict[str, bytes]:
        eligible = selected(cue)[1]
        return {
            f.frame_id: self.assets[f.storage_key]
            for f in cue.candidate_frames
            if f.frame_id in eligible
        }

    def inventory(self) -> tuple[Asset, ...]:
        prefix = f"private/{self.evidence.job_id}/{self.evidence.run_id}/"
        return tuple(
            Asset(
                asset_id=key.removeprefix(prefix).replace("/", "-"),
                key=key,
                sha256=hashlib.sha256(data).hexdigest(),
                bytes=len(data),
                content_type="image/jpeg" if key.endswith(".jpg") else "application/json",
            )
            for key, data in sorted(self.assets.items())
        )


def _member(archive: zipfile.ZipFile, name: str) -> bytes:
    item = archive.getinfo(name)
    if item.compress_type != zipfile.ZIP_STORED or not 0 < item.file_size <= MAX_PACK:
        raise IntegrityError("unrecognized generated format")
    return archive.read(item)


def _failed(card: CueCard, receipt: Receipt, provider: Provider) -> CueCard:
    errors = receipt.turns[-1].violations
    unknown = Unknown(
        reason="VALIDATION_FAILED" if errors else "ALIGNMENT_FAILED",
        detail="No verified image selection was returned.",
    )
    return card.model_copy(
        update={
            "provider": provider,
            "unknowns": (*card.unknowns, unknown),
            "validation": Validation(passed=not errors, failures=errors),
        }
    )


@dataclass(frozen=True)
class Scope:
    permit: Permit
    speech: Transcript
    bundle: Bundle
    route: Route

    @property
    def job(self) -> str:
        return identity(
            dict(
                pipeline=VERSION,
                permission=self.permit.model_dump(),
                speech=hashlib.sha256(self.speech.model_dump_json().encode()).hexdigest(),
                frames=hashlib.sha256(self.bundle.content).hexdigest(),
                model=self.route.model,
                model_revision=self.route.revision,
                config=self.route.config,
                prompt=self.route.prompt_hash,
            )
        )

    def prepare(self, run: UUID) -> Materials:
        """Read only a fresh, generated in-memory bundle already matched to the owner copy."""
        check_partition(self.permit.sha256)
        check_partition(self.speech.proxy_sha256)
        if len(self.permit.dish) > 120 or len(self.bundle.content) > MAX_PACK:
            raise IntegrityError("private input limits")
        original = self.bundle.evidence
        job = self.job
        old = f"private/{original.job_id}/{original.run_id}/"
        prefix = f"private/{job}/{run}/"
        files = {prefix + "transcript.json": self.speech.model_dump_json().encode()}
        cues: list[CueCandidate] = []
        with zipfile.ZipFile(io.BytesIO(self.bundle.content)) as archive:
            if len(set(archive.namelist())) != len(archive.namelist()) or (
                _member(archive, old + "candidates.json") != original.model_dump_json().encode()
            ):
                raise IntegrityError("wrong bundle index")
            for cue in original.cues:
                frames: list[Frame] = []
                for f in cue.candidate_frames:
                    path = f"model/{f.frame_id}.jpg"
                    if f.storage_key != old + path or f.display_asset_id != f.frame_id:
                        raise IntegrityError("foreign image")
                    for name, digest in (
                        (path, f.model_sha256),
                        (f"display/{f.frame_id}.jpg", f.sha256),
                    ):
                        data = _member(archive, old + name)
                        if hashlib.sha256(data).hexdigest() != digest:
                            raise IntegrityError("changed image")
                        files[prefix + name] = data
                    frames.append(f.model_copy(update={"storage_key": prefix + path}))
                cues.append(cue.model_copy(update={"candidate_frames": tuple(frames)}))
        scoped = original.model_copy(update={"job_id": job, "run_id": run, "cues": tuple(cues)})
        raw = scoped.model_dump_json().encode()
        if parse("candidates", raw) != scoped:
            raise IntegrityError("inconsistent run inventory")
        files[prefix + "candidates.json"] = raw
        materials = Materials(scoped, files)
        assemble(self.permit.sha256, self.speech, scoped)
        for c in materials.targets:
            make_request(c, materials.images(c), None)
        return materials

    def documents(
        self,
        materials: Materials,
        receipts: tuple[Receipt, ...],
        revision: int,
        git_sha: str,
        elapsed_ms: int,
    ) -> Documents:
        evidence = materials.evidence
        if self.job != evidence.job_id or len(receipts) != len(materials.targets):
            raise IntegrityError("unbound run")
        answers: dict[str, Answer] = {}
        failures: dict[str, tuple[Receipt, Provider]] = {}
        for cue, receipt in zip(materials.targets, receipts, strict=True):
            verify(cue, materials.images(cue), receipt)
            call = receipt.turns[-1].call
            provider = Provider(
                id="local-vlm",
                model_id=self.route.model,
                prompt_version=self.route.prompt,
                tokens_in=call.input_tokens,
                tokens_out=call.output_tokens,
                latency_ms=call.latency_ms,
            )
            if receipt.reply:
                answers[cue.cue_id] = Answer(receipt.reply.model_dump_json().encode(), provider)
            elif len(receipt.turns) == 2 and (
                receipt.turns[-1].violations or call.error_code == "THROTTLED"
            ):
                failures[cue.cue_id] = receipt, provider
            else:
                raise IntegrityError("unsettled local failure")
        rebuilt = assemble(self.permit.sha256, self.speech, evidence, answers)
        cards = tuple(
            _failed(c, *failures[c.cue_id]) if c.cue_id in failures else c
            for c in rebuilt.cue_cards
        )
        stats = Stats(
            cue_count=len(cards),
            unknown_count=sum(len(c.unknowns) for c in cards),
            abstentions=sum(c.visibility == "UNCLEAR" for c in cards),
            validation_failures=sum(not c.validation.passed for c in cards),
            truncated_cues=evidence.truncated_cues,
        )
        trace = Trace(
            schema_version="1.0",
            run_id=evidence.run_id,
            provider="local-vlm",
            route="C",
            model_id=self.route.model,
            model_revision=self.route.revision,
            region=None,
            config_hash=self.route.config,
            prompt_hash=self.route.prompt_hash,
            git_sha=git_sha,
            stage_times_ms={"selection": elapsed_ms},
            calls=tuple(t.call for r in receipts for t in r.turns),
            cost_estimate_microusd=0,
            cost_basis="Local processor only. No cloud requests.",
            cached=False,
            abstentions=stats.abstentions,
            validation_failures=stats.validation_failures,
        )
        source = Source(
            sha256=self.permit.sha256,
            proxy_sha256=self.speech.proxy_sha256,
            duration_ms=self.speech.duration_ms,
            language=self.speech.language,
            transcript_source=self.speech.source,
        )
        job = Job(
            schema_version="1.0",
            job_id=evidence.job_id,
            current_run_id=evidence.run_id,
            title=self.permit.dish,
            source_sha256=source.sha256,
            proxy_sha256=source.proxy_sha256,
            duration_ms=source.duration_ms,
            config_hash=trace.config_hash,
            pipeline_version=VERSION,
            status="READY",
            revision=revision,
            error_code=None,
            consent_ref=fingerprint("local", self.permit.model_dump()),
        )
        manifest = Manifest(
            schema_version="1.0",
            job_id=job.job_id,
            run_id=trace.run_id,
            source_sha256=source.sha256,
            proxy_sha256=source.proxy_sha256,
            duration_ms=source.duration_ms,
            pipeline_version=VERSION,
            assets=materials.inventory(),
            config_hash=trace.config_hash,
            prompt_hash=trace.prompt_hash,
            consent_ref=job.consent_ref,
            cue_ids=tuple(c.cue_id for c in cards),
        )
        recipe = Recipe(
            title=job.title,
            ingredients_mentioned=tuple(
                Ingredient(name=m.name, amounts=m.amounts, amount_status=m.amount_status)
                for m in rebuilt.ingredients_mentioned
            ),
            cue_cards=cards,
        )
        result = Result(
            schema_version="1.0",
            job_id=job.job_id,
            run_id=trace.run_id,
            pipeline_version=VERSION,
            source=source,
            recipe=recipe,
            rejections=(),
            stats=stats,
            trace=trace,
            assets=manifest.assets,
        )
        validate_run(job, manifest, result, materials.assets)
        for kind, item in (("job", job), ("manifest", manifest), ("result", result)):
            if parse(kind, item.model_dump_json().encode()) != item:
                raise IntegrityError("invalid selection documents")
        return Documents(job=job, manifest=manifest, result=result)
