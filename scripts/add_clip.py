"""Import an explicitly authorized local recording into a private offline draft."""

import argparse
import hashlib
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import dictate, editions, ingest

from andaaz.dictation import Choice
from andaaz.local import NoSpeech, Permit, check_partition, inspect_input
from andaaz.privacy import JOBS, owner_command, private_directory
from andaaz.session import checked_bytes, checked_file, save_new


@dataclass(frozen=True)
class Import:
    recording: Path
    permission: Path
    choice: Choice

    def permit(self) -> Permit:
        record = Permit.model_validate_json(checked_file(self.permission, 16384))
        check_partition(record.sha256)
        return record

    def read(self, permit: Permit) -> bytes:
        raw = checked_bytes(self.recording, 100_000_000)
        if not raw or hashlib.sha256(raw).hexdigest() != permit.sha256:
            raise ValueError("input identity mismatch")
        return raw

    def stage(self, permit: Permit, data: bytes) -> Path:
        """No existing intake or private edits are replaced, even on an exact retry."""
        if ingest.INBOX.is_symlink():
            raise ValueError("unsafe inbox")
        if not ingest.INBOX.exists():
            with TemporaryDirectory(dir=JOBS, prefix=".incoming-") as tmp:
                stage = Path(tmp)
                save_new(stage, "permission.json", permit.model_dump_json().encode())
                save_new(stage, "recording", data)
                if self.permit() != permit or ingest.INBOX.exists() or ingest.INBOX.is_symlink():
                    raise ValueError("authorization or intake changed")
                stage.rename(ingest.INBOX)
                with private_directory(JOBS) as parent:
                    os.fsync(parent)
        path, current = ingest.request()
        if current != permit:
            raise ValueError("different active intake")
        return path

    def execute(self, *, check_only: bool, cached_only: bool) -> Path | None:
        permit = self.permit()
        raw = self.read(permit)
        if ingest.INBOX.exists() and ingest.request()[1] != permit:
            raise ValueError("different active intake")
        if ingest.INBOX.is_symlink():
            raise ValueError("unsafe inbox")
        end = inspect_input(self.recording)
        if self.permit() != permit:
            raise ValueError("authorization changed")
        print(
            f"Verified input · {end} ms · local {self.choice.variant} · language hint {self.choice.hint}",
            flush=True,
        )
        if check_only:
            return None
        path = self.stage(permit, raw)
        del raw
        if self.permit() != permit or ingest.request() != (path, permit):
            raise ValueError("authorization changed")
        if not cached_only:
            dictate.execute(self.choice)
        project = editions.project(permit, draft=self.choice)

        def recheck() -> None:
            if self.permit() != permit or editions.project(permit, draft=self.choice) != project:
                raise ValueError("draft or permission changed")

        return editions.render(path, project, recheck=recheck)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recording", type=Path)
    parser.add_argument("--permission", type=Path)
    parser.add_argument("--language", choices=("en", "ta", "hi", "auto"))
    parser.add_argument("--model", choices=("small", "large-v3", "indic"), default="small")
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--check-only", action="store_true", help="validate without copying or transcribing"
    )
    group.add_argument(
        "--cached-only", action="store_true", help="only open a matching verified draft"
    )
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.recording is args.permission is args.language is None and sys.stdin.isatty():
            print(
                "Private draft. Keep the original and a separate permission JSON under your account."
            )
            args.recording = Path(input("Recording file > "))
            args.permission = Path(input("Permission file > "))
            args.language = input("Language hint (auto, ta, hi, en) > ").strip()
        if not (args.recording and args.permission and args.language):
            print("Specify --recording, --permission and --language.", file=sys.stderr)
            return 2
        job = Import(
            args.recording,
            args.permission,
            Choice.model_validate({"variant": args.model, "hint": args.language}),
        )

        def run() -> int:
            try:
                result = job.execute(check_only=args.check_only, cached_only=args.cached_only)
            except NoSpeech:
                print(
                    "NO_SPEECH · Check the source or use manual entry. See docs/editions.md.",
                    file=sys.stderr,
                )
                return 2
            except (ValueError, OSError) as exc:
                if isinstance(exc, ValueError) and str(exc) == "different active intake":
                    print(
                        "A different recording is active. Preserve its whole intake folder before switching.",
                        file=sys.stderr,
                    )
                else:
                    print(
                        "Import refused. Check local permissions, media, prior attempts and language. See docs/dictation.md.",
                        file=sys.stderr,
                    )
                return 2
            if result:
                print("Private library", result)
            return 0

        if not args.check_only:
            with private_directory(JOBS, create=True):
                pass
        return owner_command(run, exclusive=not args.check_only)
    except (ValueError, OSError, EOFError, RuntimeError, subprocess.SubprocessError, KeyError):
        print(
            "Import stopped. Check the two files, active intake, permission and language. See docs/dictation.md.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
