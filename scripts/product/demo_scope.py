"""Review, export and withdraw one approved offline copy of the pinned lesson."""

import fcntl
import hashlib
import json
import os
import stat
import sys
from collections.abc import Callable, Generator
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile, ZipInfo

from scripts.candidate import expected_files
from scripts.check_film import COMMAND, TRACE, check_command
from scripts.product.demo_page import page

from andaaz.alignment import unique_fields
from andaaz.clearance import Asset, Destination, Review, authorize
from andaaz.contracts import Digest, Record
from andaaz.evidence import Result
from andaaz.inputs import digest
from andaaz.pipeline import SNAPSHOT, captions
from andaaz.privacy import owner_command, private_directory, require_active
from andaaz.proof import Proof
from andaaz.v1 import Category
from andaaz.v1_public import Card, Clip, Frame, PublicIndex, PublicRecipe
from andaaz.v1_run import Consent

REFERENCE = "licensed-lesson-review-v1"
INDEX = "gallery/index.json"
RECIPE = "recipes/lesson.json"
PAGE = "gallery/watch.html"
OUT = Path("artifacts/product/reviewed-lessons")
LENGTHS = Path("docs/evaluation/product/demo-lengths.json")
CAPTURE = "9395029549355d24042cabe55d7b032fa8c1b916caac710938fe2b37ca99845d"
SIZES = "0f09603df77fd5992233d10761958114bce269bfa0d9aa6b67c255c8afadb31d"
type Catalog = dict[str, tuple[str, Asset]]
# Editorial categories are tied to the checked utterances, never to new input.
GROUPS: tuple[Category, ...] = (
    "STATE",
    "EXPLICIT_QUANTITY",
    "STATE",
    "STATE",
    "TIMING",
    "STATE",
    "STATE",
)


def load(raw: bytes) -> Review:
    try:
        if len(raw) > 65536:
            raise ValueError
        json.loads(raw.decode(), object_pairs_hook=unique_fields)
        return Review.model_validate_json(raw)
    except (ValueError, RecursionError):
        raise ValueError("invalid approval") from None


def inventory() -> tuple[dict[str, bytes], Catalog, Destination]:
    if digest(TRACE) != CAPTURE or digest(LENGTHS) != SIZES:
        raise ValueError("unrecognized release")
    proof = Proof.model_validate_json(TRACE.read_bytes())
    check_command(proof, Path(f"evidence/{COMMAND}.txt"))
    result = Result.model_validate_json(SNAPSHOT.read_bytes())
    require_active(result.source.sha256)
    expected = expected_files("lesson", SNAPSHOT)
    lengths: dict[str, int] = json.loads(LENGTHS.read_bytes())
    catalog: Catalog = {}

    def register(src: str, name: str) -> str:
        catalog[src] = (name, Asset(name=name, digest=expected["lesson/" + src], size=lengths[src]))
        return name

    register("CREDITS.txt", "media/CREDITS.txt")
    video = register("clip.webm", "media/clip.webm")
    track = register("captions.vtt", "media/captions.vtt")
    cards: list[Card] = []
    for order, (moment, category) in enumerate(zip(result.moments, GROUPS, strict=True), 1):
        cid = f"c{order:02d}"
        q = result.transcript.utterances[moment.utterance_index]
        views: list[Frame] = []
        for n, frame in enumerate(moment.candidates, 1):
            fid = f"{cid}-f{n:02d}"
            path = register(f"frame-{frame.at_ms}.jpg", f"images/{fid}.jpg")
            views.append(Frame(frame_id=fid, timestamp_ms=frame.at_ms, asset=path))
        cards.append(
            Card(
                cue_id=cid,
                order=order,
                category=category,
                original_quote=q.text,
                transcript_source="ASR",
                language="en",
                start_ms=q.start_ms,
                end_ms=q.end_ms,
                instruction_text=q.text,
                translation=None,
                support="STATED",
                selected_frame_id=None,
                observable_state=None,
                visibility=None,
                gesture_shown=None,
                unknowns=(),
                review_state="NONE",
                selected_timestamp_ms=None,
                selection_reason=None,
                amounts=(),
                frames=tuple(views),
            )
        )
    if set(catalog) != set(lengths) or set(expected) != {
        "lesson/result.json",
        *("lesson/" + k for k in catalog),
    }:
        raise ValueError("unexpected media list")
    recipe = PublicRecipe(
        schema_version="1.0",
        public_id="d1",
        title=result.source.dish,
        language="en",
        duration_ms=result.source.end_ms,
        video_asset=video,
        captions_asset=track,
        transcript_source="ASR",
        cards=tuple(cards),
        ingredients_mentioned=(),
        provider=result.provider.route,
        model_id=result.provider.model,
        limitations=(
            "Recorded excerpt. Automatic English transcript. Check the source before using a quote.",
            "Candidate views only. Earlier visual judgments, measurements and private reviews are omitted.",
            "See media/CREDITS.txt for creators, source links and license.",
        ),
    )
    clip = Clip(
        public_id=recipe.public_id,
        title=recipe.title,
        language=recipe.language,
        duration_ms=recipe.duration_ms,
        video_asset=video,
        cue_count=len(cards),
        unknown_count=0,
        thumbnail_asset=None,
        result_asset=RECIPE,
    )
    index = PublicIndex(schema_version="1.0", clips=(clip,))
    index.verify({RECIPE: recipe})
    documents = {INDEX: index.model_dump_json().encode(), RECIPE: recipe.model_dump_json().encode()}
    subtitle = captions(result.transcript, result.source.start_ms).encode()
    if hashlib.sha256(subtitle).hexdigest() != catalog["captions.vtt"][1].digest:
        raise ValueError("caption mismatch")
    documents[PAGE] = page(recipe, subtitle)
    assets = [item for _, item in catalog.values()]
    assets.extend(
        Asset(name=k, size=len(v), digest=hashlib.sha256(v).hexdigest())
        for k, v in documents.items()
    )
    target = Destination(
        version="demo-v2",
        purpose="site",
        source=result.source.sha256,
        proof=CAPTURE,
        face=True,
        voice=True,
        region=None,
        provider=None,
        assets=tuple(sorted(assets, key=lambda a: a.name.casefold())),
    )
    return documents, catalog, target


def plan() -> Destination:
    return inventory()[2]


def media() -> dict[str, bytes]:
    _, catalog, _ = inventory()
    files: dict[str, bytes] = {}
    for src, (name, item) in catalog.items():
        f = Path("frontend/public/lesson") / src
        if f.resolve() != Path.cwd() / f or not f.is_file() or f.stat().st_size != item.size:
            raise ValueError("expected reviewed media")
        with f.open("rb") as stream:
            files[name] = stream.read(item.size + 1)
    return files


def verify(files: dict[str, bytes], destination: Destination) -> None:
    if set(files) != {a.name for a in destination.assets} or any(
        len(files[a.name]) != a.size or hashlib.sha256(files[a.name]).hexdigest() != a.digest
        for a in destination.assets
    ):
        raise ValueError("changed or unapproved files")


def _approved(target: Destination, review: Review | None) -> Review:
    if review is None:
        raise ValueError("missing approval")
    authorize(target, review, REFERENCE)
    require_active(target.source)
    try:
        with private_directory(OUT) as home:
            _not_recalled(home, review.review_key)
    except FileNotFoundError:
        pass
    return review


@contextmanager
def rehearse(current: Callable[[], Review | None]) -> Generator[Path]:
    documents, _, target = inventory()
    first = _approved(target, current())
    files = media()
    if files.keys() & documents.keys():
        raise ValueError("overlapping outputs")
    files.update(documents)
    if _approved(target, current()) != first:
        raise ValueError("review changed")
    verify(files, target)
    with TemporaryDirectory(prefix="andaaz-rehearsal-") as work:
        root = Path(work)
        for key, raw in files.items():
            path = root / key
            path.parent.mkdir(exist_ok=True, mode=0o700)
            with path.open("xb") as stream:
                stream.write(raw)
        if _approved(target, current()) != first or any(
            digest(root / item.name) != item.digest for item in target.assets
        ):
            raise ValueError("review or staged file changed")
        yield root
    if root.exists():
        raise ValueError("rehearsal cleanup incomplete")


class Copy(Record):
    review_key: Digest
    sha256: Digest
    confirmed: bool = False


def removal(raw: bytes) -> Copy:
    if len(raw) > 1024:
        raise ValueError("oversized withdrawal")
    json.loads(raw.decode(), object_pairs_hook=unique_fields)
    return Copy.model_validate_json(raw)


def _not_recalled(home: int, key: str) -> None:
    try:
        os.stat(key + ".withdrawn", dir_fd=home, follow_symlinks=False)
    except FileNotFoundError:
        return
    raise ValueError("this approval has been withdrawn")


def _pack(root: Path, target: Destination) -> bytes:
    data = BytesIO()
    with ZipFile(data, "w") as archive:
        for item in target.assets:
            file = root / item.name
            if file.resolve() != file or file.stat().st_size != item.size:
                raise ValueError("invalid staging file")
            contents = file.read_bytes()
            if len(contents) != item.size or hashlib.sha256(contents).hexdigest() != item.digest:
                raise ValueError("staging changed")
            # A fixed timestamp and relative names keep the operator and local paths out.
            archive.writestr(ZipInfo(item.name), contents)
    return data.getvalue()


def export(current: Callable[[], Review | None]) -> Copy:
    target = plan()
    review = _approved(target, current())
    key = review.review_key
    with rehearse(current) as root:
        bundle = _pack(root, target)
    receipt = Copy(review_key=key, sha256=hashlib.sha256(bundle).hexdigest())
    with private_directory(OUT, create=True) as home:
        fcntl.flock(home, fcntl.LOCK_EX | fcntl.LOCK_NB)
        _not_recalled(home, key)
        stage = ".staging-" + uuid4().hex
        fd = os.open(stage, os.O_EXCL | os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600, dir_fd=home)
        try:
            with os.fdopen(fd, "w+b") as stream:
                stream.write(bundle)
                stream.flush()
                os.fsync(stream.fileno())
                stream.seek(0)
                if hashlib.file_digest(stream, "sha256").hexdigest() != receipt.sha256:
                    raise ValueError("failed write")
                if current() != review or plan() != target:
                    raise ValueError("stale review")
                require_active(target.source)
                os.link(
                    stage, key + ".zip", src_dir_fd=home, dst_dir_fd=home, follow_symlinks=False
                )
        finally:
            os.unlink(stage, dir_fd=home)
        os.fsync(home)
    return receipt


def withdraw(copy: Copy) -> None:
    """Revoke only the named approval and remove its exact, verified local output."""
    if not copy.confirmed:
        raise ValueError("explicit confirmation required")
    key = copy.review_key
    leaf = key + ".zip"
    with private_directory(OUT) as home:
        fcntl.flock(home, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fd = os.open(leaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=home)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(fd)
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1
                or info.st_uid != os.getuid()
                or info.st_size > 40_000_000
                or hashlib.file_digest(stream, "sha256").hexdigest() != copy.sha256
            ):
                raise ValueError("wrong copy")
            try:
                marker = os.open(
                    key + ".withdrawn",
                    os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW,
                    0o600,
                    dir_fd=home,
                )
            except FileExistsError:
                # A previous interrupted removal already revoked this approval.
                pass
            else:
                os.close(marker)
            os.fsync(home)
            if not os.path.samestat(info, os.stat(leaf, dir_fd=home, follow_symlinks=False)):
                raise ValueError("replaced file")
            os.unlink(leaf, dir_fd=home)
            os.fsync(home)
            try:
                os.stat(leaf, dir_fd=home, follow_symlinks=False)
            except FileNotFoundError:
                return
            raise ValueError("removal incomplete")


def main(mode: str) -> int:
    try:
        if mode == "plan":
            print(plan().model_dump_json(indent=2))
        elif mode == "key":
            raw = sys.stdin.buffer.read(65537)
            if len(raw) > 65536:
                raise ValueError("oversized consent")
            json.loads(raw.decode(), object_pairs_hook=unique_fields)
            print(plan().review_key(Consent.model_validate_json(raw)))
        elif mode == "export":
            approval = load(sys.stdin.buffer.read(65537))
            print(export(lambda: approval).model_dump_json())
        elif mode == "withdraw":
            withdraw(removal(sys.stdin.buffer.read(1025)))
            print("Local ZIP absent. This approval is withdrawn. Check any copies separately.")
        elif mode == "rehearse":
            approval = load(sys.stdin.buffer.read(65537))
            with rehearse(lambda: approval) as folder:
                count = sum(p.is_file() for p in folder.rglob("*"))
            print(count, "files checked and temporary copy removed. No upload.")
        else:
            raise ValueError("unknown mode")
    except (OSError, ValueError, RecursionError, KeyError):
        if mode == "withdraw":
            print("Withdrawal incomplete. Check the receipt and the local ZIP.", file=sys.stderr)
            return 8
        print("Check current approval, original proof and local media. No upload.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(owner_command(lambda: main(sys.argv[1] if len(sys.argv) == 2 else "")))
