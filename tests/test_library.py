"""Local playback link invariants and owner-only portable writes."""

import base64
import hashlib
import json
import sys
from pathlib import Path

import pytest

from andaaz.contracts import Utterance
from andaaz.library import Chapter, Origin, Shelf, assemble, quote
from andaaz.locate import Word

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.library import Book, Collection, encoded, publish_local, selected


def test_codepoints_and_bad_clocks() -> None:
    line = Utterance(text="🥄 உப்பு சேர்க்கவும்", start_ms=130, end_ms=800)
    words = (
        Word(text="  🥄 ", start_ms=120, end_ms=180),
        Word(text="உப்பு", start_ms=200, end_ms=370),
        Word(text=" சேர்க்கவும்  ", start_ms=370, end_ms=710),
    )
    links = quote(line, words).words
    assert [line.text[w.begin : w.finish] for w in links] == ["உப்பு", "சேர்க்கவும்"]
    assert links[0].begin == 2
    assert not quote(line, words[1:]).words
    assert not quote(line, (words[0], words[1].model_copy(update={"end_ms": 710}), words[2])).words


@pytest.fixture
def volume(tmp_path: Path) -> Book:
    movie = tmp_path / "clip.webm"
    movie.write_bytes(b"test-only")
    origin = Origin(
        title="</script><script>x()</script>",
        credit="private",
        source="e" * 64,
        proxy=hashlib.sha256(movie.read_bytes()).hexdigest(),
        length_ms=30000,
        offset_ms=0,
        language="en",
        kind="HUMAN",
        revision="a" * 64,
        engine=None,
    )
    words = (
        Word(text="Add", start_ms=1250, end_ms=1500),
        Word(text=" salt.", start_ms=1500, end_ms=2000),
    )
    lines = (Utterance(text="Add salt.", start_ms=1100, end_ms=2400),)
    chapter = assemble(origin, lines, (words,), tuple(range(0, 30000, 125)))
    assert len(chapter.navigation.items) == 1
    return Book(chapter, movie)


@pytest.mark.parametrize("change", ["time", "term", "line", "span", "proxy", "speech", "outside"])
def test_stale_playback_denied(volume: Book, change: str) -> None:
    row = json.loads(volume.chapter.model_dump_json())
    op = row["navigation"]["items"][0]
    if change == "time":
        op["window"]["times"][0] += 1
    if change == "term":
        op["event"]["term"] = "Mix"
    if change == "line":
        op["event"]["line"] = 1
    if change == "span":
        row["quotes"][0]["words"][0]["begin"] = 4
    if change == "proxy":
        row["origin"]["proxy"] = "f" * 64
    if change == "speech":
        row["quotes"][0]["line"]["text"] = "Add oil."
    if change == "outside":
        op["window"]["outside_line"] = []
    with pytest.raises(ValueError):
        Chapter.model_validate_json(json.dumps(row))


def test_duplicate_and_missing_authority(volume: Book) -> None:
    with pytest.raises(ValueError, match="duplicate"):
        Shelf(chapters=(volume.chapter, volume.chapter))
    with pytest.raises(ValueError):
        Collection.model_validate_json(
            '{"version":"private-collection-1","include":[{"source":"a"}]}'
        )
    with pytest.raises(ValueError):
        list(selected("../../etc"))


def test_closed_reader_and_failed_write(tmp_path: Path, volume: Book) -> None:
    dest = tmp_path / "library"

    def write() -> Path:
        return publish_local(dest, encoded((volume,), "boot()", "p{}"))

    path = write()
    page = path.read_bytes()
    assert path.stem == "library-" + hashlib.sha256(page).hexdigest()
    assert not path.stat().st_mode & 0o077
    assert b"x()" not in page and b"default-src 'none'" in page
    assert base64.b64encode(volume.video.read_bytes()) in page
    assert path == write()
    path.write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="damaged"):
        write()
    assert path.read_bytes() == b"corrupt"
    volume.video.write_bytes(b"wrong")
    with pytest.raises(ValueError, match="digest"):
        write()
    assert list(dest.iterdir()) == [path]


def test_private_destination_and_media_links_refused(tmp_path: Path, volume: Book) -> None:
    link = tmp_path / "link"
    link.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(OSError):
        publish_local(link, iter([b"text"]))
    movie = tmp_path / "other"
    movie.symlink_to(volume.video)
    with pytest.raises(OSError):
        list(encoded((Book(volume.chapter, movie),), "boot()", "p{}"))


def test_activity_writes_versioned_reconstructable_navigation(volume: Book) -> None:
    from andaaz.activity import Activity
    from andaaz.motion import HEIGHT, WIDTH, measure

    base = volume.chapter
    original = Shelf(chapters=(base,)).model_dump_json()
    assert '"activity":' not in original
    assert Shelf.model_validate_json(original).model_dump_json() == original
    img = bytes([80]) * (WIDTH * HEIGHT)
    first = measure(img, 0, None)
    views = tuple(first.model_copy(update={"at": t}) for t in range(0, base.origin.length_ms, 125))
    data = Activity.create(
        views,
        base.navigation,
        tuple(q.line for q in base.quotes),
        base.speech,
        base.origin.length_ms,
    )
    assert data.positions == (base.navigation.items[0].window.times,)
    current = base.model_copy(update={"activity": data})
    new = Shelf(version="private-books-2", chapters=(current,))
    assert Shelf.model_validate_json(new.model_dump_json()) == new
    with pytest.raises(ValueError):
        Shelf(chapters=(current,))
    with pytest.raises(ValueError):
        Shelf(version="private-books-2", chapters=(base,))
    for key in ("pixel", "clock", "duplicate", "version", "unbound", "proxy", "count"):
        row = json.loads(new.model_dump_json())
        chapter = row["chapters"][0]
        activity = chapter["activity"]
        if key == "pixel":
            activity["pixels"][1][2] = 99999
        elif key == "clock":
            activity["positions"][0][0] += 125
        elif key == "duplicate":
            activity["positions"][0][1] = activity["positions"][0][0]
        elif key == "version":
            row["version"] = "private-books-1"
        elif key == "unbound":
            chapter["navigation"]["binding"] = "c" * 64
        elif key == "proxy":
            chapter["navigation"]["proxy_sha256"] = "d" * 64
        else:
            activity["pixels"].pop()
        with pytest.raises(ValueError):
            Shelf.model_validate_json(json.dumps(row))


def pair(volume: Book, kind: str = "HUMAN") -> Chapter:
    origin = volume.chapter.origin.model_copy(
        update={"kind": kind, "engine": "synthetic" if kind == "ASR" else None}
    )
    lines = (
        Utterance(text="You don't have to", start_ms=0, end_ms=1000),
        Utterance(text="use any water.", start_ms=1100, end_ms=1850),
    )
    groups = tuple(
        tuple(
            Word(
                text=" " + part,
                start_ms=line.start_ms + 250 * i,
                end_ms=line.start_ms + 250 * (i + 1),
            )
            for i, part in enumerate(line.text.split())
        )
        for line in lines
    )
    chapter = assemble(origin, lines, groups, tuple(range(0, 30000, 125)))
    assert chapter.navigation.items[-1].context_line == 0
    return chapter


@pytest.mark.parametrize(
    "bad",
    ["repeated revision", "repeated checksum", "same line", "missing line", "beyond", "clock"],
)
def test_each_playback_edit_identifies_one_entry(volume: Book, bad: str) -> None:
    doc = json.loads(pair(volume).model_dump_json())
    points = [dict(line=i, at_ms=125 * i, revision=i + 1, checksum=str(i) * 64) for i in range(2)]
    doc["replays"] = points
    assert len(Chapter.model_validate_json(json.dumps(doc)).replays) == 2
    changes = {
        "repeated revision": {"revision": 1},
        "repeated checksum": {"checksum": "0" * 64},
        "same line": {"line": 0},
        "missing line": {"line": 2},
        "beyond": {"at_ms": 30000},
        "clock": {"at_ms": 124},
    }
    points[1].update(changes[bad])
    with pytest.raises(ValueError):
        Chapter.model_validate_json(json.dumps(doc))


@pytest.mark.parametrize(
    "bad", ["cue", "revision", "checksum", "utterance_index", "outside", "HUMAN"]
)
def test_each_amount_review_has_its_own_record(volume: Book, bad: str) -> None:
    doc = json.loads(pair(volume, "ASR").model_dump_json())
    edits = [
        dict(utterance_index=i, cue=i + 1, revision=i + 1, checksum=str(i) * 64, amount=None)
        for i in range(2)
    ]
    doc["decisions"] = edits
    assert len(Chapter.model_validate_json(json.dumps(doc)).decisions) == 2
    if bad == "HUMAN":
        doc = json.loads(pair(volume).model_dump_json())
        doc["decisions"] = edits
    elif bad == "outside":
        edits[1]["utterance_index"] = 2
    else:
        edits[1][bad] = edits[0][bad]
    with pytest.raises(ValueError):
        Chapter.model_validate_json(json.dumps(doc))


@pytest.mark.parametrize("bad", ["word", "scope", "context", "engine", "reference"])
def test_cross_line_playback_requires_the_exact_link(volume: Book, bad: str) -> None:
    from andaaz.cache import fingerprint

    doc = json.loads(pair(volume).model_dump_json())
    op = doc["navigation"]["items"][-1]
    if bad == "word":
        op["window"]["word"] += 1
    elif bad == "scope":
        op["scope"] = "completed"
    elif bad == "context":
        op["context_line"] = 2
    elif bad == "engine":
        doc["origin"]["engine"] = "synthetic"
    elif bad == "reference":
        doc["quotes"][0]["line"]["text"] += "."
        doc["speech"] = fingerprint(doc["origin"], doc["quotes"])
    with pytest.raises(ValueError):
        Chapter.model_validate_json(json.dumps(doc))
