"""Vision-free development evidence, timestamps, position budgets and paired losses."""

import subprocess
import sys
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from andaaz.inputs import digest
from andaaz.motion import ARMS, HEIGHT, WIDTH, View, bracket, decode, measure, reframe, scan
from andaaz.windows import Window

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product.motion_score import OUTPUT, expand, score
    from scripts.product.ordering import read


def window(*times: int) -> Window:
    return Window(start_ms=0, stop_ms=2000, times=times, word=9, outside_line=())


def test_unambiguous_pixel_properties_and_refusal() -> None:
    size = WIDTH * HEIGHT
    a = bytes(size)
    b = bytes([255]) * size
    c = bytes(range(WIDTH)) * HEIGHT
    first, second = decode(a + b, b"pts_time:0\npts_time:0.125 ", 250)
    assert not first.abrupt and first.detail == first.difference == first.changed == 0
    assert second.abrupt and second.difference == 255000 and second.changed == 1000
    assert first.signature == 0 and measure(c, 125, a).signature == 2**64 - 1
    assert measure(a, 250, b).abrupt
    with pytest.raises(ValueError):
        measure(a, 125, None)
    for raw, times, length in (
        (b, b"pts_time:0", 0),
        (b, b"pts_time:0.125", 125),
        (a + b, b"pts_time:0", 125),
    ):
        with pytest.raises(ValueError):
            decode(raw, times, length)


def test_subsecond_ffmpeg_scan_and_proxy_mismatch(tmp_path: Path) -> None:
    path = tmp_path / "clip.webm"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=160x90:rate=24:duration=1",
            "-c:v",
            "libvpx-vp9",
            "-threads",
            "1",
            str(path),
        ],
        check=True,
        timeout=10,
    )
    views = scan(path, digest(path), 1000)
    assert [v.at for v in views] == list(range(0, 1000, 125))
    assert len({v.checksum for v in views}) == 8 and max(v.changed for v in views) > 0
    for bad, length in (("f" * 64, 1000), (digest(path), 1250)):
        with pytest.raises(ValueError):
            scan(path, bad, length)


def test_changes_prefer_quality_and_reject_unbound_ticks() -> None:
    data = bytes([90]) * (WIDTH * HEIGHT)
    base = measure(data, 0, None)
    ticks = tuple(
        base.model_copy(update={"at": t, "detail": 600, "difference": 5000})
        for t in range(0, 2000, 125)
    )

    def proposal(at: int, **kw: int) -> tuple[View, ...]:
        return tuple(x.model_copy(update=kw) if x.at == at else x for x in ticks)

    w = window(125, 500, 875, 1125, 1375, 1750)
    local = window(500, 875, 1125)
    assert reframe(w, local, ticks, "detail") == w.times
    assert 250 in reframe(w, local, proposal(250, detail=650), "detail")
    assert 250 not in reframe(w, local, proposal(250, detail=700, luma=11), "detail")
    assert 125 not in reframe(w, local, proposal(125, difference=71000, changed=900), "activity")
    assert reframe(w, local, proposal(125, difference=71000, changed=900), "activity") != w.times
    for missing in (ticks[1:], ticks[::-1], (*ticks, ticks[-1])):
        with pytest.raises(ValueError):
            reframe(w, local, missing, "detail")
    with pytest.raises(ValueError):
        bracket(w, (0, 125, 125))
    assert bracket(w, (0, 1875)) == (0, 375, 1500, 1875)


@settings(max_examples=20)
@given(st.lists(st.integers(0, 255), min_size=16, max_size=16))
def test_original_anchors_survive_every_policy(values: list[int]) -> None:
    views = tuple(
        measure(
            bytes([v]) * (WIDTH * HEIGHT),
            i * 125,
            bytes([values[i - 1]]) * (WIDTH * HEIGHT) if i else None,
        )
        for i, v in enumerate(values)
    )
    w = window(125, 500, 875, 1125, 1375, 1750)
    local = window(500, 875, 1125)
    for policy in ARMS:
        result = reframe(w, local, views, policy)
        assert len(set(result)) == 6
        assert set(local.times) <= set(result) <= set(bracket(w, result)) <= {v.at for v in views}


def test_recount_keeps_failures_and_rejects_regrading() -> None:
    doc = score()
    assert doc == read(OUTPUT)
    assert doc["totals"]["activity"]["positions"] == doc["totals"]["adaptive"]["positions"] == 258
    assert doc["totals"]["activity"]["joint"] == 22
    for subset in doc["recordings"].values():
        assert all(not subset["activity"]["lost_" + m] for m in ("joint", "exact", "near"))
    assert doc["recordings"]["eggplant"]["activity-replay"]["lost_joint"] == [14]
    assert doc["recordings"]["eggplant"]["detail"]["lost_joint"] == [9]
    for bad in ([], [[0, 1, True, "x"]], [[0, 0, "yes", "x"]]):
        with pytest.raises(ValueError):
            expand([(0, 125)], bad)
