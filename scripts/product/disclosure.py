"""Reconcile the specific local release review. Never suppress or edit scanner results."""

import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError
from scripts.build_kit import HOME, check_ledger, sha
from scripts.rc2.live import identifier
from scripts.rc2.media import BASE, DEV, DOCS
from scripts.rc2.observe import address, eligible
from scripts.rc2.trace import captured
from scripts.rc2.trial import trial_requests

from andaaz.cache import fingerprint
from andaaz.inputs import digest

from .adapter import REVIEWED
from .desk import KIT
from .language_assets import LARGE_FILES, LARGE_FOLDER, MODEL, SPECS, verify
from .vision import PRIVATE, PUBLIC, config, record_file

START = "7104b74c39ff40c3d0e0fee7037dde134d087e90"
RC1 = "2534408bcac706f5cac11abee1b6c70fe765fca6"
END = "140a0eab0c9f5d4c08df10014f8f3f4e34679475"
AUDIT = Path("artifacts/product/privacy-140a0ea")
RUNS = (
    "property-4b",
    "property-8b",
    "classic-8b",
    "order-turns",
    "window-results",
    "anchor-results",
    "inventory-4b",
    "inventory-8b",
)
TRACE = DOCS / "sdk-trace.json"
CAMERA = DOCS / "camera-results.json"


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], timeout=15)


def private_keys() -> dict[str, set[str]]:
    """Regenerate identifiers from the three locked development recordings only."""
    ids: dict[str, set[str]] = {"vision_key": set(), "text_key": set(), "key": set()}
    for name in DEV:
        batch = captured(name, "trial")
        for pair, request in zip(batch.pairs, trial_requests(name), strict=True):
            ids["vision_key"].add(
                identifier(batch.provider, batch.source, request.line, pair.samples)
            )
            ids["text_key"].add(identifier(batch.provider, batch.source, request.line, ()))
            sample = eligible(pair)
            if sample:
                ids["key"].add(address(BASE / name, pair, sample)[0])
    return ids


def classify(path: Path, line: str, dev: dict[str, set[str]]) -> str:
    match = re.fullmatch(
        r'\s*"(key|vision_key|text_key|tokenizer\.json)": "([a-f0-9]{64})",?\s*', line
    )
    if match is None:
        raise ValueError("unrecognized finding shape")
    field, value = match.groups()
    if (
        (path == TRACE and field in ("vision_key", "text_key"))
        or (path == CAMERA and field == "key")
    ) and value in dev[field]:
        return "development_request_digest"
    if field == "tokenizer.json" and path in (
        PUBLIC / "language-results.json",
        PUBLIC / "large-results.json",
    ):
        root, specs = (
            (MODEL, SPECS) if path.name == "language-results.json" else (LARGE_FOLDER, LARGE_FILES)
        )
        if verify(root / field, *specs[field]) == value:
            return "tokenizer_asset_digest"
    if field == "key" and path in (PUBLIC / f"{name}.json" for name in RUNS):
        saved = record_file(PRIVATE / f"{value}.json")
        turn = saved.turn
        expected = fingerprint(
            saved.model,
            REVIEWED[saved.model],
            config(saved.stage),
            turn.quote_sha256,
            list(turn.image_sha256),
        )
        if saved.key == expected == value:
            return "local_inference_digest"
    raise ValueError("unresolved finding")


class Location(BaseModel):
    """Consume location metadata only. Never include scanner matches in errors or reports."""

    model_config = ConfigDict(strict=True, hide_input_in_errors=True)
    Commit: str = Field(pattern=r"^[a-f0-9]{40}$")
    File: str = Field(pattern=r"^docs/evaluation/(product|rc2)/[a-z0-9-]+\.json$")
    StartLine: int = Field(gt=0)
    EndLine: int = Field(gt=0)
    RuleID: str


def locations(path: Path) -> list[Location]:
    if path.is_symlink() or path.stat().st_size > 2_000_000:
        raise ValueError("invalid report file")
    try:
        return TypeAdapter(list[Location]).validate_json(path.read_bytes())
    except ValidationError:
        raise ValueError("unexpected finding metadata") from None


def review(stem: str, base: str, end: str) -> None:
    revisions = git("rev-list", f"{base}..{end}").decode().splitlines()
    log = (AUDIT / f"{stem}.log").read_text()
    if not re.search(rf"\b{len(revisions)} commits scanned\.", log):
        raise ValueError("unexpected scan range")
    report = AUDIT / f"{stem}.json"
    flags = locations(report)
    if len(flags) != (221 if stem == "product" else 0):
        raise ValueError("unexpected finding count")
    dev = private_keys() if flags else {}
    seen: set[tuple[Path, int]] = set()
    counts: Counter[str] = Counter()
    files: dict[Path, list[str]] = {}
    for flag in flags:
        revision = flag.Commit
        path = Path(flag.File)
        number = flag.StartLine
        if (
            flag.RuleID != "generic-api-key"
            or revision not in revisions
            or path.parent not in (DOCS, PUBLIC)
            or number < 1
            or number != flag.EndLine
            or (path, number) in seen
        ):
            raise ValueError("unresolved finding location")
        if path not in files:
            original = git("show", f"{revision}:{path}")
            if sha(original) != digest(path):
                raise ValueError("different evidence file")
            files[path] = original.decode().splitlines()
        counts[classify(path, files[path][number - 1], dev)] += 1
        seen.add((path, number))
    print(stem, base, end, len(revisions), "commits", len(seen), "flags", dict(counts))
    print("Private report SHA-256", digest(report))


def paths() -> None:
    names = git("ls-tree", "-r", "--name-only", RC1, "evidence").decode().splitlines()
    files = {name: git("show", f"{RC1}:{name}") for name in names}
    files["docs/execution-ledger.jsonl"] = git("show", RC1 + ":docs/execution-ledger.jsonl")
    check_ledger(files)
    matches = {
        p: len(HOME.findall(contents)) for p, contents in files.items() if HOME.search(contents)
    }
    with ZipFile(KIT / "ANDAAZ-source.zip") as package:
        redactions = json.loads(package.read("ANDAAZ/REDACTIONS.json"))["receipt_sha256"]
        if {Path(p).stem for p in matches} != set(redactions):
            raise ValueError("redactions differ from original")
        for filename in package.namelist():
            if HOME.search(package.read(filename)):
                raise ValueError("path in derivative")
        for path in sorted(matches):
            new = redactions[Path(path).stem]
            content = package.read(f"ANDAAZ/evidence/{new}.txt")
            if sha(content) != new or content != HOME.sub(b"/workspace", files[path]):
                raise ValueError("receipt content changed beyond redaction")
            print(path, matches[path], "local path occurrences")
    print(
        len(matches),
        "of",
        len(names),
        "RC1 receipts contain",
        sum(matches.values()),
        "local path references.",
    )
    print("All mapped to redacted derivatives. Zero matching paths in the source ZIP.")


if __name__ == "__main__":
    review("rc1", START, RC1)
    review("product", RC1, END)
    paths()
