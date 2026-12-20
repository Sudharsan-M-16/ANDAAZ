"""Closed public wire formats. These structural checks cannot grant consent or read assets."""

import re
from collections.abc import Mapping
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, Field, model_validator

from andaaz.claims import REASONS, STATES
from andaaz.contracts import Record
from andaaz.quantities import stated
from andaaz.v1 import Category, CueId, FrameId, ReferenceAmount, Segment, Time
from andaaz.v1_cards import Explanation, Gesture, MachineText, Statement, Unknown, Visibility
from andaaz.v1_run import Count, Label, Title


def _public(value: str) -> str:
    for part in value.lower().split("/"):
        if (
            part in {"private", "home", "jobs", "credentials", "secrets"}
            or part.startswith(".")
            or part.endswith(".")
            or re.search(r"j[a-f0-9]{32}|[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}", part)
        ):
            raise ValueError("not a public identifier")
    return value


type Path = Annotated[
    str,
    Field(max_length=200, pattern=r"^[a-zA-Z0-9_-]+(/[a-zA-Z0-9_.-]+)*$"),
    AfterValidator(_public),
]
type PublicId = Annotated[str, Field(pattern=r"^[a-z0-9-]{1,48}$"), AfterValidator(_public)]
type Language = Annotated[str, Field(max_length=16, pattern=r"\S")]
type Source = Literal["HUMAN", "ASR"]


class Header(Record):
    public_id: PublicId
    title: Title
    language: Language
    duration_ms: Time
    video_asset: Path


class Frame(Record):
    frame_id: FrameId
    timestamp_ms: Time
    asset: Path


class Measurement(ReferenceAmount):
    source_type: Literal["STATED", "USER_CONFIRMED"]


class Mention(Record):
    name: Label
    amount_status: Literal["NOT_ESTABLISHED", "STATED", "USER_CONFIRMED", "CONFLICTING"]


class Card(Record):
    cue_id: CueId
    order: int = Field(ge=1, le=12)
    category: Category
    original_quote: str = Field(max_length=6000, pattern=r"\S")
    transcript_source: Source
    language: Language | None
    start_ms: Time
    end_ms: Time
    instruction_text: str = Field(max_length=6000, pattern=r"\S")
    translation: MachineText | None
    support: Literal["STATED", "SHOWN", "BOTH", "UNKNOWN"]
    selected_frame_id: FrameId | None
    observable_state: Statement | None
    visibility: Visibility | None
    gesture_shown: Gesture | None
    unknowns: tuple[Unknown, ...] = Field(max_length=12)
    review_state: Literal["NONE", "USER_CONFIRMED", "LEFT_UNKNOWN"]
    selected_timestamp_ms: Time | None
    selection_reason: Explanation | None
    amounts: tuple[Measurement, ...] = Field(max_length=16)
    frames: tuple[Frame, ...] = Field(max_length=6)

    @model_validator(mode="after")
    def linked(self) -> Self:
        if (
            self.cue_id != f"c{self.order:02d}"
            or self.start_ms >= self.end_ms
            or self.instruction_text != self.original_quote
            or (self.support == "UNKNOWN" and not self.unknowns)
        ):
            raise ValueError("invalid public quote or cue")
        self._check_images()
        self._check_amounts()
        return self

    def _check_images(self) -> None:
        timeline = {f.frame_id: f.timestamp_ms for f in self.frames}
        if (
            len(timeline) != len(self.frames)
            or list(timeline.values()) != sorted(set(timeline.values()))
            or any(not key.startswith(self.cue_id + "-") for key in timeline)
            or (self.observable_state is not None and self.observable_state not in STATES)
            or (self.selection_reason is not None and self.selection_reason not in REASONS)
        ):
            raise ValueError("invalid image or description")
        if self.selected_frame_id is None:
            if (
                self.visibility not in (None, "UNCLEAR")
                or self.gesture_shown not in (None, "NONE")
                or self.support in ("BOTH", "SHOWN")
                or self.observable_state is not None
                or self.selected_timestamp_ms is not None
                or self.selection_reason
                not in (None, "The view is unclear.", "The relevant state is not visible.")
            ):
                raise ValueError("unbound visual claim")
        elif (
            self.selected_timestamp_ms is None
            or timeline.get(self.selected_frame_id) != self.selected_timestamp_ms
            or self.visibility not in ("CLEAR", "PARTIAL")
            or self.gesture_shown is None
            or self.support not in ("BOTH", "SHOWN")
            or self.selection_reason not in ("The state is visible.", "The gesture is visible.")
            or (self.selection_reason == "The gesture is visible." and self.gesture_shown == "NONE")
            or (self.selection_reason == "The state is visible." and self.observable_state is None)
        ):
            raise ValueError("wrong image reference")

    def _check_amounts(self) -> None:
        confirmed = any(a.source_type == "USER_CONFIRMED" for a in self.amounts)
        if confirmed != (self.review_state == "USER_CONFIRMED"):
            raise ValueError("unmarked owner decision")
        spoken = [
            (a.ingredient, a.value, a.unit) for a in self.amounts if a.source_type == "STATED"
        ]
        if not spoken:
            return
        segment = Segment(
            segment_id=self.cue_id,
            start_ms=self.start_ms,
            end_ms=self.end_ms,
            text=self.original_quote,
            words=(),
            avg_logprob=None,
            no_speech_prob=None,
        )
        if any(u.reason == "ASR_UNCLEAR" for u in self.unknowns) or spoken != [
            (a.ingredient, a.value, a.unit) for a in stated(segment)
        ]:
            raise ValueError("public amount not supported by quote")


def _distinct(assets: list[str]) -> None:
    if len({v.casefold() for v in assets}) != len(assets):
        raise ValueError("overlapping public assets")


class PublicRecipe(Header):
    schema_version: Literal["1.0"]
    captions_asset: Path | None
    transcript_source: Source
    cards: tuple[Card, ...] = Field(max_length=12)
    ingredients_mentioned: tuple[Mention, ...] = Field(max_length=100)
    provider: Label
    model_id: Statement
    limitations: tuple[Annotated[str, Field(max_length=500, pattern=r"\S")], ...] = Field(
        max_length=20
    )

    @model_validator(mode="after")
    def consistent(self) -> Self:
        last, order = -1, 0
        assets = [self.video_asset]
        if self.captions_asset:
            assets.append(self.captions_asset)
        for card in self.cards:
            if (
                card.order <= order
                or card.start_ms < last
                or card.end_ms > self.duration_ms
                or card.language not in (None, self.language)
                or card.transcript_source != self.transcript_source
                or any(f.timestamp_ms >= self.duration_ms for f in card.frames)
            ):
                raise ValueError("unbound public timeline")
            last, order = card.start_ms, card.order
            assets.extend(f.asset for f in card.frames)
        _distinct(assets)
        amounts = [a for c in self.cards for a in c.amounts]
        names = {m.name for m in self.ingredients_mentioned}
        if len(names) != len(self.ingredients_mentioned) or any(
            a.ingredient not in names for a in amounts
        ):
            raise ValueError("changed public ingredient inventory")
        for item in self.ingredients_mentioned:
            values = [a for a in amounts if a.ingredient == item.name]
            expected = (
                "NOT_ESTABLISHED"
                if not values
                else "CONFLICTING"
                if len({(a.value, a.unit) for a in values}) > 1
                else "USER_CONFIRMED"
                if any(a.source_type == "USER_CONFIRMED" for a in values)
                else "STATED"
            )
            if item.amount_status != expected:
                raise ValueError("incorrect measurement summary")
        return self


class Clip(Header):
    cue_count: int = Field(ge=0, le=12)
    unknown_count: Count
    thumbnail_asset: Path | None
    result_asset: Path


class PublicIndex(Record):
    schema_version: Literal["1.0"]
    clips: tuple[Clip, ...] = Field(max_length=25)

    @model_validator(mode="after")
    def unique(self) -> Self:
        if len({c.public_id for c in self.clips}) != len(self.clips):
            raise ValueError("duplicate public clip")
        _distinct(
            [p for c in self.clips for p in (c.video_asset, c.result_asset, c.thumbnail_asset) if p]
        )
        return self

    def verify(self, recipes: Mapping[str, PublicRecipe]) -> None:
        if set(recipes) != {c.result_asset for c in self.clips}:
            raise ValueError("wrong result inventory")
        for c in self.clips:
            doc = recipes[c.result_asset]
            if (
                c.public_id != doc.public_id
                or c.title != doc.title
                or c.language != doc.language
                or c.duration_ms != doc.duration_ms
                or c.video_asset != doc.video_asset
                or c.cue_count != len(doc.cards)
                or c.unknown_count != sum(len(v.unknowns) for v in doc.cards)
            ):
                raise ValueError("inconsistent public index")
