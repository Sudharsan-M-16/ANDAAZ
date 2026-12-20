"""The wire representation is a closed projection, never an authorization to publish."""

import json
from typing import Any

import pytest

from andaaz.v1 import parse
from andaaz.v1_public import PublicIndex, PublicRecipe

type Data = dict[str, Any]


def card() -> Data:
    return dict(
        cue_id="c01",
        order=1,
        category="STATE",
        original_quote="like this",
        transcript_source="HUMAN",
        language="en",
        start_ms=100,
        end_ms=800,
        instruction_text="like this",
        translation=None,
        support="BOTH",
        selected_frame_id="c01-f01",
        observable_state="A hand holds a lid over cookware.",
        visibility="CLEAR",
        gesture_shown="NONE",
        unknowns=[],
        review_state="NONE",
        selected_timestamp_ms=400,
        selection_reason="The state is visible.",
        amounts=[],
        frames=[dict(frame_id="c01-f01", timestamp_ms=400, asset="images/view.jpg")],
    )


def header() -> Data:
    return dict(
        public_id="dish-1",
        title="Example",
        language="en",
        duration_ms=1000,
        video_asset="media/movie.mp4",
    )


def recipe() -> Data:
    return dict(
        **header(),
        schema_version="1.0",
        captions_asset="media/captions.vtt",
        transcript_source="HUMAN",
        cards=[card()],
        ingredients_mentioned=[],
        provider="local-vlm",
        model_id="synthetic",
        limitations=["Synthetic record."],
    )


def entry() -> Data:
    return dict(
        **header(),
        cue_count=1,
        unknown_count=0,
        thumbnail_asset=None,
        result_asset="recipes/dish.json",
    )


def index(*entries: Data) -> PublicIndex:
    doc = parse(
        "public_index", json.dumps(dict(schema_version="1.0", clips=list(entries))).encode()
    )
    assert isinstance(doc, PublicIndex)
    return doc


def read(**changes: object) -> PublicRecipe:
    doc = parse("public_recipe", json.dumps(recipe() | changes).encode())
    assert isinstance(doc, PublicRecipe)
    return doc


def test_checked_index_and_projections_include_empty_excerpts() -> None:
    body = read()
    assert body.model_dump(mode="json") == recipe()
    index(entry()).verify({"recipes/dish.json": body})
    index().verify({})
    index(entry() | {"cue_count": 0}).verify(
        {"recipes/dish.json": read(cards=[], captions_asset=None)}
    )
    for kind, data in [
        ("public_index", dict(schema_version="1.0", clips=[])),
        ("public_recipe", recipe()),
    ]:
        for key in data:
            with pytest.raises(ValueError):
                parse(kind, json.dumps({k: v for k, v in data.items() if k != key}).encode())
    for key in card():
        with pytest.raises(ValueError):
            read(cards=[{k: v for k, v in card().items() if k != key}])


@pytest.mark.parametrize(
    "asset",
    [
        "",
        ".",
        "..",
        "assets/../secret",
        "assets/./x",
        "assets/.hidden",
        "/home/clip",
        r"..\secret",
        "a//x",
        "%252e%252e/t",
        "nested/%2fhidden",
        "file:stream",
        "a?v=1",
        "b#x",
        "https://example.org/",
        "private/clip",
        "clips/PRIVATE/a.jpg",
        "assets/j" + "a" * 32 + "/clip",
        "a/" + "x" * 199,
        "movie.mp4\n",
    ],
)
def test_paths_never_escape_or_disclose_private_locations(asset: str) -> None:
    for key in ("result_asset", "video_asset", "thumbnail_asset"):
        with pytest.raises(ValueError):
            index(entry() | {key: asset})
    for key in ("video_asset", "captions_asset"):
        with pytest.raises(ValueError):
            read(**{key: asset})
    with pytest.raises(ValueError):
        read(cards=[card() | {"frames": [dict(card()["frames"][0], asset=asset)]}])


@pytest.mark.parametrize(
    "change",
    [
        dict(trace={"provider": "private"}),
        dict(job_id="j" + "1" * 32),
        dict(provider={"id": "private"}),
        dict(evidence_refs=[]),
        dict(language="hi"),
        dict(transcript_source="ASR"),
        dict(start_ms=800),
        dict(end_ms=1001),
        dict(cue_id="c02"),
        dict(order=True),
        dict(selected_timestamp_ms=450),
        dict(selected_frame_id="c02-f01"),
        dict(visibility="UNCLEAR"),
        dict(selection_reason=None),
        dict(selected_frame_id=None),
        dict(gesture_shown=None),
        dict(instruction_text="add salt"),
        dict(observable_state="Add salt."),
        dict(selection_reason="Use 2 cups"),
        dict(review_state="USER_CONFIRMED"),
        dict(translation={"text": "unverified", "model_id": "test", "provenance": "HUMAN"}),
        dict(frames=[]),
        dict(frames=card()["frames"] * 2),
        dict(support="UNKNOWN"),
    ],
)
def test_closed_card_requires_a_bound_claim(change: Data) -> None:
    with pytest.raises(ValueError):
        read(cards=[card() | change])


def test_abstention_can_have_unselected_candidates_and_no_measurement() -> None:
    c = card() | dict(
        selected_frame_id=None,
        selected_timestamp_ms=None,
        observable_state=None,
        support="UNKNOWN",
        visibility="UNCLEAR",
        gesture_shown="NONE",
        unknowns=[dict(reason="NOT_VISIBLE", detail="The view is unclear.")],
        selection_reason="The view is unclear.",
    )
    doc = read(cards=[c])
    index(entry() | dict(unknown_count=1)).verify({"recipes/dish.json": doc})
    for change in (
        dict(support="SHOWN"),
        dict(unknowns=[]),
        dict(selected_timestamp_ms=0),
        dict(gesture_shown="POSSIBLE"),
        dict(visibility="PARTIAL"),
    ):
        with pytest.raises(ValueError):
            read(cards=[c | change])


def test_stated_owner_and_conflicting_measurements_stay_separate() -> None:
    amount = dict(value="2", unit="spoon", ingredient="ghee", source_type="STATED")
    item = dict(name="ghee", amount_status="STATED")
    c = card() | dict(
        category="EXPLICIT_QUANTITY",
        original_quote="two spoons ghee",
        instruction_text="two spoons ghee",
        amounts=[amount],
    )
    read(cards=[c], ingredients_mentioned=[item])
    reviewed = c | dict(
        review_state="USER_CONFIRMED", amounts=[amount | dict(source_type="USER_CONFIRMED")]
    )
    read(cards=[reviewed], ingredients_mentioned=[item | dict(amount_status="USER_CONFIRMED")])
    other = c | dict(
        cue_id="c02",
        order=2,
        selected_frame_id="c02-f01",
        frames=[dict(frame_id="c02-f01", timestamp_ms=500, asset="images/next.jpg")],
        selected_timestamp_ms=500,
        original_quote="one spoon ghee",
        instruction_text="one spoon ghee",
        amounts=[amount | dict(value="1")],
    )
    read(cards=[c, other], ingredients_mentioned=[item | dict(amount_status="CONFLICTING")])
    for cards, inventory in [
        ([c], []),
        ([reviewed], [item]),
        ([c, other], [item]),
        ([c], [item, item]),
        ([c | dict(unknowns=[dict(reason="ASR_UNCLEAR", detail="weak")])], [item]),
        ([c | dict(amounts=[amount | dict(value="0")])], [item]),
        ([c | dict(amounts=[amount | dict(value="5")])], [item]),
        ([c | dict(amounts=[amount | dict(source_span_id="s1:0-15")])], [item]),
    ]:
        with pytest.raises(ValueError):
            read(cards=cards, ingredients_mentioned=inventory)


def test_identity_timeline_and_asset_collisions() -> None:
    for changes in (
        dict(public_id="UPPER"),
        dict(public_id="j" + "1" * 32),
        dict(job_id="hidden"),
        dict(cards=[card(), card()]),
        dict(duration_ms=400),
        dict(captions_asset=header()["video_asset"]),
        dict(video_asset="images/view.jpg"),
        dict(cards=[card()] * 13),
    ):
        with pytest.raises(ValueError):
            read(**changes)
    for items in (
        [entry()] * 2,
        [entry()] * 26,
        [entry(), entry() | dict(public_id="other")],
        [entry() | dict(result_asset=header()["video_asset"])],
        [entry() | dict(run_id="secret")],
    ):
        with pytest.raises(ValueError):
            index(*items)
    for change in (
        dict(title="Wrong"),
        dict(language="ta"),
        dict(video_asset="x/y.mp4"),
        dict(public_id="dish-2"),
        dict(cue_count=0),
        dict(unknown_count=1),
        dict(duration_ms=1001),
        dict(result_asset="elsewhere/result.json"),
    ):
        with pytest.raises(ValueError):
            index(entry() | change).verify({"recipes/dish.json": read()})
    with pytest.raises(ValueError):
        index().verify({"recipes/dish.json": read()})
    with pytest.raises(ValueError):
        index(entry()).verify({})
