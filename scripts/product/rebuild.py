"""Hash the two private readers, Python distributions and clean static build."""

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path


def branch_floor(covered: int, total: int) -> None:
    """Use exact counts. The rounded combined figure can mask a shortfall."""
    if (
        type(covered) is not int
        or type(total) is not int
        or not 0 < covered <= total
        or 100 * covered < 95 * total
    ):
        raise ValueError("Python package branch target missed or unavailable")


def artifacts(root: Path) -> dict[str, str]:
    paths: dict[str, str] = {}
    for folder in ("dist", "frontend/dist"):
        base = root / folder
        if not base.is_dir() or base.is_symlink():
            raise ValueError("missing build directory")
        for p in sorted(base.rglob("*")):
            if p.is_symlink() or not (p.is_file() or p.is_dir()):
                raise ValueError("unexpected build entry")
            if p.is_file():
                data = p.read_bytes()
                if not data:
                    raise ValueError("empty product artifact")
                paths[p.relative_to(root).as_posix()] = hashlib.sha256(data).hexdigest()
    marker = "dist/.gitignore"
    if marker in paths and paths[marker] != hashlib.sha256(b"*").hexdigest():
        raise ValueError("unexpected package metadata")
    packages = [name for name in paths if name.startswith("dist/") and name != marker]
    if (
        len(packages) != 2
        or sum(name.endswith(".whl") for name in packages) != 1
        or sum(name.endswith(".tar.gz") for name in packages) != 1
        or "frontend/dist/index.html" not in paths
        or not any(name.startswith("frontend/dist/") and name.endswith(".js") for name in paths)
    ):
        raise ValueError("incomplete product build")
    return paths


def main() -> None:
    from scripts.library import reader

    paths = artifacts(Path.cwd())
    for mode in ("library", "cards"):
        code, style = reader(cards=mode == "cards")
        for suffix, payload in (("js", code), ("css", style)):
            paths[f"{mode}.{suffix}"] = hashlib.sha256(payload.encode()).hexdigest()
    print(json.dumps(paths, sort_keys=True, indent=2))


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        with tempfile.TemporaryDirectory(prefix="andaaz-build-") as work:
            run = subprocess.run(["bash", "scripts/product/rebuild.sh", work], timeout=1000)
            raise SystemExit(run.returncode)
    elif len(sys.argv) == 1:
        main()
    else:
        raise SystemExit("Expected check or no argument")
