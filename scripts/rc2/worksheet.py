"""Private, data-only intake. Validation never confers approval or starts inference."""

import json
from typing import Literal, Self

from pydantic import Field, model_validator

from andaaz.alignment import unique_fields
from andaaz.contracts import Record
from andaaz.inputs import digest
from andaaz.media import VIDEO
from andaaz.scoring import Annotation, Identity, Sheet

from .media import BASE, BLIND, DOCS, clip

LIMIT = 256_000


class Row(Annotation):
    seen: str = Field(max_length=300)

    @model_validator(mode="after")
    def detailed(self) -> Self:
        if (
            bool(self.seen.strip()) != bool(self.targets)
            or len(self.targets) > 1
            or any(not x.strip() for x in self.measures)
        ):
            raise ValueError("missing or conflicting visible evidence")
        return self


class Worksheet(Record):
    manifest: Identity
    origin: Literal["human"]
    independent: bool
    rows: tuple[Row, ...] = Field(min_length=1, max_length=100)


def check(data: bytes, spec: Identity) -> Worksheet:
    if not 0 < len(data) <= LIMIT:
        raise ValueError("worksheet size outside limit")
    json.loads(data, object_pairs_hook=unique_fields)
    sheet = Worksheet.model_validate_json(data)
    if not sheet.independent or sheet.manifest != spec:
        raise ValueError("source or review not confirmed")
    Sheet(manifest=spec, origin=sheet.origin, rows=sheet.rows)
    return sheet


def status() -> int:
    folder = BASE / "blind"
    path = folder / "pumpkin-labels.json"
    try:
        if any(p.is_symlink() for p in (BASE, folder, path, folder / VIDEO)):
            raise ValueError("linked worksheet")
        if not path.exists():
            print("BLOCKED · No independent worksheet received. Holdout remains sealed.")
            return 2
        file = clip(BLIND, blind=True)
        spec = Identity.model_validate_json((DOCS / "blind.json").read_bytes())
        if (
            not path.is_file()
            or path.stat().st_size > LIMIT
            or spec.source != file.sha256
            or (spec.start, spec.end) != (file.start, file.end)
            or spec.video != digest(folder / VIDEO)
        ):
            raise ValueError("wrong clip or worksheet")
        sheet = check(path.read_bytes(), spec)
    except (OSError, ValueError, RecursionError):
        print("BLOCKED · Private worksheet or clip identity did not validate. No model calls.")
        return 2
    print(
        f"Validated {len(sheet.rows)} source rows. This does not establish authorship, dataset approval, semantic review or release readiness."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(status())
