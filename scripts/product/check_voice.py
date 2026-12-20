"""Run the new voice check on the prepared private controls. No new speech decoding."""

from andaaz.local import speech_with_clocks

from .controls import CONTROLS, ROOT, prepare


def main() -> None:
    for name in CONTROLS:
        source = prepare(name)
        try:
            speech_with_clocks(ROOT / name, source)
        except ValueError as e:
            if str(e) != "no speech detected":
                raise
            print(name, e, "before transcript assembly")
        else:
            raise ValueError("screened negative admitted")


if __name__ == "__main__":
    main()
