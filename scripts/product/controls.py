"""Prepare approved non-public control recordings on their shared media clocks."""

import os
from pathlib import Path

from scripts.rc2.media import once

from andaaz.cache import fingerprint
from andaaz.inputs import digest
from andaaz.local import LocalSource, Permit, authorize, inspect_input, normalize
from andaaz.media import AUDIO, VIDEO, decoded_times, probe
from andaaz.speech import pcm

ROOT = Path("artifacts/product/transfer")
CONTROLS = {
    "curry": (
        "Curry Chicken",
        "Aocarrington",
        "9caa56391d4b208d1052c8ac7f47744ca276dbe18d823623c119d3b04885826f",
    ),
    "quesadilla": (
        "Quesadilla",
        "rosatrieu",
        "d69854a9e3f4d23a73b5218d17b2f9885545fc88f8dd4f11ab00d3356417330d",
    ),
}


def prepare(name: str, *, build: bool = False) -> LocalSource:
    dish, author, identity = CONTROLS[name]
    path = ROOT / (name + ".webm")
    folder = ROOT / name
    permit = Permit(
        dish=dish,
        authority="licensed",
        credit=author + " · Wikimedia Commons · CC BY-SA 3.0",
        sha256=identity,
        local_processing=True,
        public_use=False,
        permission_ref="docs/evaluation/product/quiet.md",
    )
    return prepare_control(path, folder, permit, build=build)


def prepare_control(path: Path, folder: Path, permit: Permit, *, build: bool) -> LocalSource:
    if path.parent != folder.parent or any(p.is_symlink() for p in (folder, *folder.parents)):
        raise ValueError("linked controls")
    authorize(path, permit)
    source = LocalSource(
        dish=permit.dish,
        credit=permit.credit,
        sha256=permit.sha256,
        end_ms=inspect_input(path),
    )
    if build and not folder.exists():
        folder.mkdir(mode=0o700)
        once(folder / "permit.json", permit.model_dump_json())
        times = normalize(path, folder, source)
        once(folder / "identity", binding(source, folder))
    else:
        if any((folder / k).is_symlink() for k in ("permit.json", "identity", VIDEO, AUDIO)):
            raise ValueError("linked control media")
        if (folder / "permit.json").read_text() != permit.model_dump_json() or (
            folder / "identity"
        ).read_text() != binding(source, folder):
            raise ValueError("control identity mismatch")
        probe(folder / VIDEO, source.end_ms)
        times = decoded_times(folder / VIDEO, source.end_ms)
    audio = pcm(folder / AUDIO, source.end_ms)
    print(
        folder.name,
        source.end_ms,
        "ms",
        len(times),
        "timestamps",
        len(audio),
        "samples",
        digest(folder / AUDIO),
        flush=True,
    )
    return source


def binding(source: LocalSource, folder: Path) -> str:
    return fingerprint(source.model_dump(), digest(folder / VIDEO), digest(folder / AUDIO))


if __name__ == "__main__":
    os.umask(0o077)
    for name in CONTROLS:
        prepare(name, build=True)
