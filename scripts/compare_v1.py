"""Compare stdin-only development documents without reading media, writing files or making calls."""

import json
import os
import sys
from hashlib import sha256
from typing import Never

from andaaz.alignment import unique_fields
from andaaz.comparison import Comparison, Design, assess, cases_csv
from andaaz.v1 import LIMIT


def reject(_: str) -> Never:
    raise ValueError("nonfinite input")


def main() -> int:
    try:
        raw = sys.stdin.buffer.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError("oversized")
        json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields, parse_constant=reject)
        match sys.argv[1:]:
            case ["freeze"]:
                print(Design.model_validate_json(raw).digest())
            case ["seal", *arg] if len(arg) <= 1:
                key = arg[0] if arg else os.environ.get("FREEZE", "")
                Comparison.model_validate_json(raw).verify(key)
                print(sha256(raw).hexdigest())
            case ["summary" | "cases" as action, *arg] if len(arg) in (0, 2):
                key = arg[0] if arg else os.environ.get("FREEZE", "")
                receipt = arg[1] if arg else os.environ.get("COMPARISON_SHA256", "")
                if sha256(raw).hexdigest() != receipt:
                    raise ValueError("comparison bytes changed")
                summary, cases = assess(Comparison.model_validate_json(raw), key)
                if action == "summary":
                    print(summary.model_dump_json())
                else:
                    sys.stdout.write(cases_csv(cases))
            case _:
                raise ValueError("unknown action")
    except (ValueError, OSError, RecursionError, OverflowError):
        print("Invalid or unpaired development comparison.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
