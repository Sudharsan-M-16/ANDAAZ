"""Read one v1 document on stdin. Do not save or echo any contents."""

import os
import sys

from andaaz.v1 import LIMIT, parse


def main() -> int:
    kind = os.environ.get("CONTRACT", "")
    if len(sys.argv) > 1:
        kind = sys.argv[1] if len(sys.argv) == 2 else ""
    try:
        parse(kind, sys.stdin.buffer.read(LIMIT + 1))
    except (ValueError, OSError):
        print("Invalid v1 document or unsupported contract.", file=sys.stderr)
        return 2
    print("Valid v1 structure. Source authority and accuracy remain unverified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
