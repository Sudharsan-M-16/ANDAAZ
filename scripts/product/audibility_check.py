"""Reuse only previously decoded development controls. No VAD or ASR calls."""

from collections import Counter
from hashlib import sha256

from scripts.product import controls, ctc_trial
from scripts.product.navigation import check
from scripts.product.screen_audio import earlier
from scripts.rc2.media import BASE, DEV
from scripts.rc2.profile import recording

from andaaz.audibility import Signal, gate, interval
from andaaz.media import AUDIO
from andaaz.speech import pcm


def main() -> None:
    check(ctc_trial.LOCK, "7f83fe0a7daccf2c3d11901d1192d4598539e89d7c2deeb7d74663c8146ed17f")
    rows, _ = earlier()
    signals: dict[str, Signal] = {}
    results: Counter[str] = Counter()
    for name, row in zip(controls.CONTROLS, rows[:2], strict=True):
        signals[name] = pcm(controls.ROOT / name / AUDIO, round(row["samples"] / 16))
    for name in DEV:
        item = recording(name)
        audio = pcm(BASE / name / AUDIO, item.length_ms)
        signals[name] = audio
        for segment in item.segments:
            decision = interval(audio, round(1000 * segment.start), round(1000 * segment.end))
            results[decision.reason] += 1
    for name, row in zip(signals, rows[:5], strict=True):
        samples = signals[name]
        if row["name"] != name or row["source_pcm_sha256"] != sha256(samples.tobytes()).hexdigest():
            raise ValueError("unpaired development recording")
        print(name, "below volume gate", gate(samples), "previous voice admission", row["admitted"])
    print("English development ASR intervals", sum(results.values()), dict(results))
    speech = ctc_trial.inputs(freeze=False)
    for lang, (cases, _) in speech.items():
        print(
            lang,
            "read sentences below volume gate",
            sum(gate(x) for _, _, x in cases),
            "of",
            len(cases),
        )


if __name__ == "__main__":
    main()
