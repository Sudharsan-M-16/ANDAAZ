"""ANDAAZ local command line. No processing or network calls on import."""

import argparse
import asyncio
from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="andaaz", description="Build a local cooking lesson.")
    parser.add_argument("command", nargs="?", choices=("source", "acquire", "process", "replay"))
    command = parser.parse_args(argv).command
    if command is None:
        parser.print_help()
        return

    from andaaz.inputs import development_source, recording, speech_model

    source = development_source()
    if command in ("source", "acquire"):
        print(f"Verified {recording(source, download=True)}")
        if command == "acquire":
            print(f"Verified {speech_model(download=True)}")
        return

    from andaaz.pipeline import process, replay

    if command == "replay":
        replay(source)
        return

    from andaaz.contracts import Unavailable
    from andaaz.strands_local import StrandsLocal

    result = asyncio.run(process(source, StrandsLocal()))
    if any(isinstance(m.alignment, Unavailable) for m in result.moments):
        raise SystemExit("Incomplete lesson exported. Check local provider failures above.")
