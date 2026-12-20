"""No model, recording, labels or network needed for this temporal detector check."""

import io
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest

from andaaz.sound import SPAN, STEP, Tensor, window_count

with pytest.MonkeyPatch.context() as patch:
    patch.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product import kitchen_events as ev
    from scripts.product import kitchen_trial as trial
    from scripts.product import soundbank as source
    from scripts.product.kitchen_set import Mixture


def event(a: int, b: int) -> source.Event:
    return "Dishes", a, b


def test_same_class_one_to_one_including_reassignment() -> None:
    truth = (event(0, 1000), event(400, 1400))
    # The first proposal can cover either event with IoU >= .5.
    choices = (event(200, 1200), event(0, 1000))
    assert ev.matching(choices, truth, "iou") == {0: 1, 1: 0}
    assert len(ev.matching(choices, truth[:1], "iou")) == 1
    assert ev.matching((("Frying", 0, 1000),), truth, "iou") == {}
    for bad in (event(1, 1), event(-1, 5), event(0, 10001), ("fake", 0, 1)):
        with pytest.raises(ValueError):
            ev.matching((bad,), truth, "iou")


def test_interval_metrics_are_distinct_and_inclusive() -> None:
    assert ev.compatible(event(150, 190), event(100, 140), "collar")
    assert not ev.compatible(event(150, 190), event(100, 140), "iou")
    assert ev.compatible(event(0, 500), event(0, 1000), "iou")
    assert not ev.compatible(event(0, 499), event(0, 1000), "iou")
    assert ev.compatible(event(200, 2400), event(0, 2000), "collar")
    assert not ev.compatible(event(201, 2400), event(0, 2000), "collar")
    assert not ev.compatible(event(200, 2401), event(0, 2000), "collar")
    assert ev.metrics(0, 0, 0)["f1"] is None
    assert ev.confidence([]) is None
    assert ev.confidence([(0, 0, 0)]) is None
    assert ev.confidence([(2, 2, 2)]) == [1.0, 1.0]


def test_dense_bounds_and_union_never_merge_foreign_labels() -> None:
    x = np.zeros((62, 4), np.float64)
    x[:2, :2] = 0.5
    x[-1, 1] = 1
    assert ev.proposals(x, dense=True) == (event(0, 320), ("Frying", 0, 320), event(9760, 10000))
    assert ev.occupancy((event(80, 240),))[:, 1].sum() == 1
    x[3, 0] = np.nan
    with pytest.raises(ValueError):
        ev.proposals(x, dense=True)
    short = np.zeros((20, 4), np.float64)
    short[0, 1] = short[2, 1] = short[19, 1] = 0.52
    assert ev.proposals(short, dense=False) == (event(0, 1935), event(9120, 10000))


def mix(code: str) -> Mixture:
    return Mixture(code, (event(100, 1000),), "ab", code, (code,), (int(code),))


def test_every_source_leak_excluded_and_query_annotations_cannot_affect_scores() -> None:
    first = mix("1")
    second = mix("2")
    others = (
        second._replace(groups=(2, 1)),
        second._replace(ids=("1",)),
        second._replace(background="1"),
        first,
    )
    assert ev.permitted(first, second)
    assert not any(ev.permitted(first, x) for x in others)
    data = {"1": np.ones((62, 3)), "2": np.ones((62, 3))}
    pred, training = ev.scores(first, (first, second, *others), data)
    assert training == ["2"]
    different = first._replace(events=(("Blender", 0, 5000),))
    altered, training = ev.scores(different, (different, second), data)
    np.testing.assert_array_equal(pred, altered)
    with pytest.raises(ValueError, match="disjoint"):
        ev.scores(first, others, data)


def test_misses_and_absent_alarms_kept() -> None:
    rows = (mix("1"), mix("2"))
    direct = {"1": rows[0].events, "2": ()}
    alternate = {"1": (), "2": (("Running_water", 0, 200), event(100, 1000))}
    out = ev.tally(rows, alternate, "iou", direct)
    assert out["lost"] == out["gained"] == out["new_alarms"] == out["false_alarms"] == 1
    assert out["summary"] == ev.metrics(1, 2, 2)
    assert out["absent"] == 6 and out["assignments"] == {"1": [], "2": [[0, 1]]}


def test_dense_centers_and_blank_padding_have_no_overlap_with_other_copies() -> None:
    sig = trial.layout(b"\x01\x00" * trial.SAMPLES)
    assert np.count_nonzero(sig) == 4 * trial.SAMPLES
    assert window_count(len(sig)) > max(trial.DENSE)
    for i, frame in enumerate(trial.DENSE):
        block = i % 3 + 1
        origin = block * trial.BLOCK
        center = frame * STEP + SPAN // 2 - origin - trial.DELAYS[block]
        assert center == (80 + 160 * i) * 16
        assert origin <= frame * STEP < frame * STEP + SPAN < origin + trial.BLOCK
    with pytest.raises(ValueError):
        trial.layout(b"")


class Fake:
    def run(self, names: list[str], values: dict[str, Tensor]) -> list[Tensor]:
        n = window_count(len(values["waveform"]))
        scores = np.zeros((n, 521), dtype=np.float32)
        scores[0, 361] = 0.9
        scores[trial.DENSE[-1], 363] = 0.6
        return [scores, np.ones((n, 1024), dtype=np.float32)]


class Broken:
    def run(self, names: list[str], values: dict[str, Tensor]) -> list[Tensor]:
        raise RuntimeError("private")


def test_durable_feature_replay_and_damage_refusal(tmp_path: Path) -> None:
    k = "1" * 64
    assert trial.recall(tmp_path, k) is None
    trial.observe(tmp_path, k, Fake(), bytes(2 * trial.SAMPLES))
    restored = trial.recall(tmp_path, k)
    assert restored is not None
    _, data = restored
    assert data is not None
    assert data.direct[0, 0] == 0.9 and data.dense[-1, 2] == 0.6
    assert data.design.shape == (62, 1035)
    with pytest.raises(FileExistsError):
        trial.observe(tmp_path, k, Fake(), bytes(2 * trial.SAMPLES))
    (tmp_path / (k + ".bin")).write_bytes(b"altered")
    with pytest.raises(ValueError, match="damaged"):
        trial.recall(tmp_path, k)
    k = "2" * 64
    trial.observe(tmp_path, k, Broken(), bytes(2 * trial.SAMPLES))
    failure = trial.recall(tmp_path, k)
    assert failure and failure[0].error == "RECOGNITION_FAILED" and failure[1] is None
    assert b"private" not in (tmp_path / (k + ".json")).read_bytes()


def test_partial_download_cannot_escape_training_prefix_or_skip_crc() -> None:
    name = source.PREFIX + "1.wav"
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", compression=zipfile.ZIP_DEFLATED) as output:
        output.writestr(name, b"example")
        output.writestr("audio/validation/x.wav", b"unavailable")
    with zipfile.ZipFile(data) as book:
        raw = data.getvalue()
        info = book.getinfo(name)
        assert source.member(info, raw) == b"example"
        for changed in (raw[:30], raw.replace(b"1.wav", b"2.wav"), b"broken"):
            with pytest.raises(ValueError):
                source.member(info, changed)
        info.CRC += 1
        with pytest.raises(ValueError, match="changed"):
            source.member(info, raw)
        with pytest.raises(ValueError, match="partition"):
            source.member(book.getinfo("audio/validation/x.wav"), raw)
        with pytest.raises(ValueError, match="unknown"):
            source.asset(book, "../1.wav", download=True)
