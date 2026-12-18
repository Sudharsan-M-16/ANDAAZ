"""Build a local, revision-specific Winter Hacks kit using only reviewed artifacts."""

import argparse
import hashlib
import io
import json
import re
import stat
import subprocess
import tempfile
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import TypedDict

from harness import secrets
from submission import check as check_submission

OUT = Path("artifacts/submission")
LEDGER = "docs/execution-ledger.jsonl"
HOME = re.compile(rb"/(?:home|Users)/[A-Za-z0-9_.-]+(?=/)")
ROOT_FILES = {
    ".gitignore",
    ".pre-commit-config.yaml",
    ".python-version",
    "AGENTS.md",
    "LICENSE",
    "Makefile",
    "README.md",
    "RTK.md",
    "THIRD_PARTY_NOTICES.md",
    "play.mjs",
    "pyproject.toml",
    "uv.lock",
    "data/playback.json",
    "data/measure-patterns.json",
    "data/visual-observations.json",
    ".codex/hooks.json",
    ".github/workflows/ci.yml",
}
FOLDERS = (
    ".agents/skills/",
    ".codex/hooks/",
    "data/sources/",
    "docs/",
    "evals/results/",
    "evidence/",
    "frontend/src/",
    "frontend/e2e/",
    "schemas/",
    "scripts/",
    "src/andaaz/",
    "tests/",
)
EXTENSIONS = {
    ".css",
    ".csv",
    ".html",
    ".js",
    ".json",
    ".jsonl",
    ".md",
    ".mjs",
    ".py",
    ".sh",
    ".srt",
    ".svg",
    ".ts",
    ".tsx",
    ".txt",
}
TEXT_CONTROLS = {"LICENSE", "THIRD_PARTY_NOTICES.md"}


class Receipt(TypedDict):
    at: str
    command: list[str]
    exit_code: int
    evidence: str
    output_sha256: str
    previous_sha256: str


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def document(value: object) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()


def safe_name(name: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9._/-]+", name) or any(
        part in {"", ".", "..", ".git"} or part.endswith(".") for part in name.split("/")
    ):
        raise ValueError("Unsafe archive path")


def source_path(name: str) -> None:
    safe_name(name)
    path = Path(name)
    if name in ROOT_FILES:
        return
    if (
        not (name.startswith(FOLDERS) or path.parent == Path("frontend"))
        or path.suffix not in EXTENSIONS
    ):
        raise ValueError("Unapproved source path")
    if any(p.startswith(".") for p in path.parts[1:]) or path.name in {
        "auth.json",
        "credentials.json",
    }:
        raise ValueError("Unexpected local configuration")


def regular(path: Path) -> bytes:
    if path.is_symlink() or any(p.is_symlink() for p in path.parents) or not path.is_file():
        raise ValueError("Missing file, link or non-regular input")
    return path.read_bytes()


def checked_files(base: Path, manifest: dict[str, str]) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    for name, digest in manifest.items():
        safe_name(name)
        files[name] = regular(base / name)
        if sha(files[name]) != digest:
            raise ValueError("Changed input digest")
    return files


def check_ledger(files: dict[str, bytes]) -> None:
    previous = b""
    receipts: set[str] = set()
    for raw in files[LEDGER].splitlines():
        row: Receipt = json.loads(raw)
        if row["previous_sha256"] != sha(previous):
            raise ValueError("Broken ledger chain")
        path = row["evidence"]
        if (
            path not in files
            or path != f"evidence/{row['output_sha256']}.txt"
            or sha(files[path]) != row["output_sha256"]
        ):
            raise ValueError("Incorrect receipt identity")
        receipts.add(path)
        previous = raw
    if not receipts or receipts != {k for k in files if k.startswith("evidence/")}:
        raise ValueError("Unregistered receipt")


def sanitize(files: dict[str, bytes]) -> dict[str, bytes]:
    """Redact only historic log paths. The original Git objects must remain untouched."""
    check_ledger(files)
    copy = files.copy()
    mapping: dict[str, str] = {}
    for name, data in files.items():
        if not name.startswith("evidence/") or not HOME.search(data):
            continue
        clean = HOME.sub(b"/workspace", data)
        mapping[sha(data)] = sha(clean)
        del copy[name]
        copy[f"evidence/{sha(clean)}.txt"] = clean
    previous = b""
    lines: list[bytes] = []
    for raw in files[LEDGER].splitlines():
        row: Receipt = json.loads(raw)
        key = row["output_sha256"]
        if key in mapping:
            row["output_sha256"] = mapping[key]
            row["evidence"] = f"evidence/{mapping[key]}.txt"
        row["previous_sha256"] = sha(previous)
        previous = json.dumps(row, sort_keys=True).encode()
        lines.append(previous)
    copy[LEDGER] = b"\n".join(lines) + b"\n"
    for name in copy:
        if not (name.endswith(".md") or name == "docs/tasks.json"):
            continue
        for old, new in mapping.items():
            copy[name] = copy[name].replace(old.encode(), new.encode())
            copy[name] = re.sub(rb"\b" + old[:12].encode() + rb"\b", new[:12].encode(), copy[name])
    copy["REDACTIONS.json"] = document(
        {
            "note": "Derivative ledger. Replaced local home paths in test receipts and updated references. Git originals are unchanged.",
            "original_ledger_sha256": sha(files[LEDGER]),
            "derived_ledger_sha256": sha(copy[LEDGER]),
            "receipt_sha256": mapping,
        }
    )
    check_ledger(copy)
    for data in copy.values():
        if HOME.search(data) or b"\x00" in data or secrets(data.decode("utf-8")):
            raise ValueError("Unsafe text or binary in source snapshot")
    return copy


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True, timeout=20).strip()


def check_times(history: str) -> None:
    start = datetime(2026, 12, 17, 2, 30, tzinfo=UTC)
    end = datetime(2026, 12, 20, 18, 30, tzinfo=UTC)
    if not history or any(
        len(line.split()) != 2
        or any(not start <= datetime.fromisoformat(t) < end for t in line.split())
        for line in history.splitlines()
    ):
        raise ValueError("Git history outside the Winter Hacks window")


def source_snapshot(revision: str) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    for record in git("ls-tree", "-rz", revision).split("\0"):
        if not record:
            continue
        meta, name = record.split("\t")
        source_path(name)
        mode, kind, oid = meta.split()
        if mode not in ("100644", "100755") or kind != "blob":
            raise ValueError("Unexpected Git object")
        data = regular(Path(name))
        blob = f"blob {len(data)}\0".encode() + data
        if hashlib.sha1(blob, usedforsecurity=False).hexdigest() != oid:
            raise ValueError("File differs from committed source")
        files[name] = data
    return sanitize(files)


def bundle(files: dict[str, bytes], timestamp: datetime, prefix: str = "") -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, data in sorted(files.items()):
            safe_name(prefix + name)
            info = zipfile.ZipInfo(prefix + name, timestamp.timetuple()[:6])
            info.create_system = 3
            executable = name in {".codex/hooks/post-tool-use.sh", ".codex/hooks/quality-gate.sh"}
            info.external_attr = (stat.S_IFREG | (0o755 if executable else 0o644)) << 16
            if not name.endswith((".webm", ".jpg", ".mp4", ".png", ".zip")):
                info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    return stream.getvalue()


def materials(revision: str, history: str, timestamp: datetime) -> dict[str, bytes]:
    source = source_snapshot(revision)
    rc = json.loads(source["docs/release/candidate.json"])
    film = json.loads(source["docs/release/film.json"])
    for name, digest in (rc["sources"] | film["sources"]).items():
        if sha(source[name]) != digest:
            raise ValueError("Export changed a frozen source")
    common = {k: source[k] for k in TEXT_CONTROLS}
    player = common | {
        "play.mjs": source["play.mjs"],
        "START-HERE.txt": source["docs/submission/player.txt"],
    }
    for name, data in checked_files(Path("frontend/dist"), rc["assets"]).items():
        player["frontend/dist/" + name] = data
    recording = checked_files(Path("artifacts/film"), film["recordings"])
    capture_files = {"artifacts/film/" + name: data for name, data in recording.items()}
    captures = capture_files | {"artifacts/film/" + k: v for k, v in common.items()}
    deliverables = checked_files(OUT, film["media"])
    deliverables.update(common)
    for name in ("index.html", "writeup.md", "youtube.txt", "architecture.svg", "judging.json"):
        deliverables[name] = source[f"docs/submission/{name}"]
    for path in (
        "docs/release/film-proof.json",
        "evals/results/summary.json",
        "evals/results/per_case.csv",
    ):
        deliverables[Path(path).name] = source[path]
    deliverables["strands-output.txt"] = source[f"evidence/{film['command_sha256']}.txt"]
    deliverables["ANDAAZ-source.zip"] = bundle(source, timestamp, "ANDAAZ/")
    deliverables["ANDAAZ-player.zip"] = bundle(player, timestamp)
    deliverables["ANDAAZ-production.zip"] = bundle(captures, timestamp)
    deliverables["release.json"] = document(
        {
            "status": "Local release candidate. Publication, entrant verification and submission are separate.",
            "revision": revision,
            "product_commit": rc["product_commit"],
            "commit_time": timestamp.isoformat(),
            "commits_inside_event_window": len(history.splitlines()),
            "player_manifest_sha256": rc["manifest_sha256"],
            "player_files": len(rc["assets"]),
            "media": film["media"],
            "command_sha256": film["command_sha256"],
            "capture_files": len(recording),
            "source_receipts_redacted": len(
                json.loads(source["REDACTIONS.json"])["receipt_sha256"]
            ),
            "evaluation": "Single held-out recording. Provisional AI-assisted labels, no independent human review.",
            "cost": "Local execution. No additional service spend.",
        }
    )
    deliverables["SHA256SUMS"] = "".join(
        f"{sha(data)}  {name}\n" for name, data in sorted(deliverables.items())
    ).encode()
    return deliverables


def validate_folder(path: Path, files: dict[str, bytes]) -> None:
    if path.is_symlink() or not path.is_dir() or set(files) != {p.name for p in path.iterdir()}:
        raise ValueError("Unexpected kit contents")
    for name, content in files.items():
        if regular(path / name) != content:
            raise ValueError(f"Changed kit component {name}")


def export(folder: Path, files: dict[str, bytes], archive: bytes) -> None:
    """Stage new files outside of prior handoffs. Never overwrite an existing kit."""
    output = folder.with_suffix(".zip")
    if folder.is_symlink() or output.is_symlink():
        raise ValueError("Refusing linked kit")
    if folder.exists():
        validate_folder(folder, files)
    if output.exists() and regular(output) != archive:
        raise ValueError("Existing archive differs. Keep both for review.")
    with tempfile.TemporaryDirectory(dir=folder.parent) as temp:
        if not folder.exists():
            staged = Path(temp) / folder.name
            staged.mkdir()
            for name, data in files.items():
                (staged / name).write_bytes(data)
            staged.rename(folder)
        if not output.exists():
            staged_zip = Path(temp) / output.name
            staged_zip.write_bytes(archive)
            output.hardlink_to(staged_zip)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if git("status", "--porcelain") or git("rev-parse", "--is-shallow-repository") != "false":
        raise ValueError("A clean checkout with full event history is required")
    revision = git("rev-parse", "--verify", "HEAD")
    history = git("log", "--format=%aI %cI", revision)
    check_times(history)
    check_submission()
    timestamp = datetime.fromtimestamp(int(git("show", "-s", "--format=%ct", revision)), UTC)
    files = materials(revision, history, timestamp)
    name = "ANDAAZ-Winter-Hacks-" + revision[:12]
    archive = bundle(files, timestamp, name + "/")
    folder = OUT / name
    if revision != git("rev-parse", "HEAD") or git("status", "--porcelain"):
        raise ValueError("Source changed during packaging")
    if not args.check:
        export(folder, files, archive)
    validate_folder(folder, files)
    output = folder.with_suffix(".zip")
    if regular(output) != archive:
        raise ValueError("Archive differs from the locked sources")
    print(f"{len(history.splitlines())} commits inside the event window. Kit revision {revision}")
    print(f"{output} · {len(files)} files · SHA256 {sha(archive)}", flush=True)
    if args.check:
        # Only the exact reconstructed ZIP and its verified inner archives are extracted.
        with tempfile.TemporaryDirectory() as temp:
            with zipfile.ZipFile(output) as verified:
                verified.extractall(temp)
            check = Path(temp) / name
            validate_folder(check, files)
            for component, destination in (
                ("source", check),
                ("production", check / "ANDAAZ"),
                ("player", check / "player"),
            ):
                with zipfile.ZipFile(check / f"ANDAAZ-{component}.zip") as part:
                    part.extractall(destination)
            subprocess.run(["bash", "scripts/check-kit.sh", str(check)], check=True, timeout=360)
            print("PASS · Verified from the extracted, byte-matched submission ZIP.")


if __name__ == "__main__":
    main()
