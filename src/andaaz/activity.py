"""Compact, replayable pixel metadata for the local library only."""

from typing import Annotated, Literal

from pydantic import Field

from andaaz.cache import fingerprint
from andaaz.contracts import Digest, Millis, Record
from andaaz.discovery import Lines
from andaaz.motion import STEP, View, reframe
from andaaz.operations import Index
from andaaz.windows import retrieve

# Encode 64-bit image signatures as hex strings for browsers.
type Feature = tuple[int, int, int, int, Annotated[str, Field(pattern="^[0-9a-f]{16}$")], Digest]
type Times = Annotated[tuple[Millis, ...], Field(max_length=6)]


class Activity(Record):
    version: Literal["image-change-1"] = "image-change-1"
    pixels: tuple[Feature, ...] = Field(min_length=1, max_length=1440)
    positions: tuple[Times, ...] = Field(min_length=1, max_length=3600)
    seal: Digest

    @classmethod
    def create(
        cls, views: tuple[View, ...], index: Index, lines: Lines, speech: Digest, length: int
    ) -> "Activity":
        ticks = tuple(v.at for v in views)
        # Supplemental pointers cannot truncate the preceding source window.
        local = {
            w.word: w
            for added in (False, True)
            for w in retrieve(
                lines,
                tuple(
                    item.event for item in index.items if (item.context_line is not None) == added
                ),
                ticks,
                length,
                "local3",
            )
        }
        selections: list[Times] = []
        for original in index.items:
            window = original.window
            inside = local[window.word]
            # Some additions, e.g. words in another language, were discovered after
            # the original windows were bound. Never move a disputed anchor.
            selections.append(
                reframe(window, inside, views, "activity")
                if set(inside.times) <= set(window.times)
                else window.times
            )
        pixels: tuple[Feature, ...] = tuple(
            (v.luma, v.detail, v.difference, v.changed, f"{v.signature:016x}", v.checksum)
            for v in views
        )
        seal = fingerprint(
            "image-change-1", index.proxy_sha256, speech, index.binding, pixels, selections
        )
        return cls(pixels=pixels, positions=tuple(selections), seal=seal)

    def verify(self, index: Index, lines: Lines, speech: Digest, length: int) -> None:
        ticks = tuple(
            View(
                at=i * STEP,
                luma=a,
                detail=b,
                difference=c,
                changed=d,
                signature=int(bits, 16),
                checksum=sha,
            )
            for i, (a, b, c, d, bits, sha) in enumerate(self.pixels)
        )
        if (
            ticks[0].changed
            or ticks[0].difference
            or self != self.create(ticks, index, lines, speech, length)
        ):
            raise ValueError("activity view not bound to chapter")
