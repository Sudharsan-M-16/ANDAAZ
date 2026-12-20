"""Read or append a private owner review using a local terminal."""

import argparse
import sys
from pathlib import Path
from uuid import uuid4

from ingest import existing
from pydantic import ValidationError

from andaaz.evidence import Result
from andaaz.local import LocalLesson
from andaaz.pipeline import SNAPSHOT
from andaaz.review import Edit, Journal, Measurement

SOURCES = {"mugu": SNAPSHOT, "jollof": Path("evals/results/result.json")}


def collect(revision: int) -> Edit:
    cue = int(input("Cue number > "))
    choice = input("Confirm an ingredient amount or leave unknown? [confirm/unknown] > ")
    if choice not in ("confirm", "unknown"):
        raise ValueError("unknown operation")
    amount = None
    if choice == "confirm":
        amount = Measurement.model_validate(
            {
                "ingredient": input("Ingredient exactly as quoted > "),
                "value": input("Positive decimal > "),
                "unit": input("Unit, e.g. gram, cup, teaspoon > "),
            }
        )
    return Edit(
        cue=cue,
        expected_revision=revision,
        request_id=str(uuid4()),
        reviewer=input("Reviewer label > "),
        reason=input("Basis for this decision > "),
        amount=amount,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lesson", choices=(*SOURCES, "private"), default="mugu")
    parser.add_argument("--edit", action="store_true", help="prompt locally, then ask to append")
    args = parser.parse_args()
    try:
        result = (
            LocalLesson.model_validate_json((existing() / "result.json").read_bytes())
            if args.lesson == "private"
            else Result.model_validate_json(SOURCES[args.lesson].read_bytes())
        )
        journal = Journal(result, Path("data/jobs/reviews"))
        revision = len(journal.history())
        print(journal.describe())
        if args.edit:
            edit = collect(revision)
            print(edit.model_dump_json(indent=2))
            if input("Append this private review? [yes/no] > ") == "yes":
                journal.apply(edit)
                print(journal.describe())
            else:
                print("Cancelled.")
    except ValidationError as error:
        print(
            "Invalid review or evidence:",
            error.error_count(),
            "validation errors.",
            file=sys.stderr,
        )
        return 2
    except (ValueError, EOFError, OSError) as error:
        print(
            "Review could not be saved or verified. Check target, revision, permissions and history.",
            type(error).__name__,
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    from andaaz.privacy import owner_command

    raise SystemExit(owner_command(main))
