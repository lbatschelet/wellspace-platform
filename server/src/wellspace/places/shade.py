"""Whether a spot lay in the sun at a moment, if the sky was clear.

Computed from the place's heights of houses and crowns, whenever somebody asks. Versions of places never
change, so the result is always the same and nothing has to be stored."""

from __future__ import annotations

import json
import zlib
from collections import Counter
from dataclasses import dataclass
from math import cos, radians, sin, tan
from typing import TYPE_CHECKING, Literal

from wellspace.places import files
from wellspace.places.sun import Sun, sun_at

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime
    from uuid import UUID

    from wellspace.common.geometry import Position

Kind = Literal["sun", "house", "tree", "uncertain", "low_sun", "night", "unknown"]
LOW = 10
"""Degrees. Below, hills and far houses may hide the sun, and we do not know those."""
CHEST_M = 1.1
"""Of a standing person, above the marker."""
NO_LEAF = 65535
STEPS_PER_METRE = 10
CERTAIN = 0.9
"""If fewer of the spots around agree, a marker set a step aside would have given another result."""
AROUND = [(0.0, 0.0)] + [
    (reach * cos(radians(turn)), reach * sin(radians(turn))) for reach in (1, 2) for turn in range(0, 360, 45)
]
"""In metres. People place a marker about as precisely as this."""


@dataclass(frozen=True, slots=True)
class Shade:
    kind: Kind
    share: float | None
    sun_height: float
    scanned: str | None


def shades[Key](version: UUID, asked: Mapping[Key, tuple[Position, datetime]]) -> dict[Key, Shade]:
    heights = _read(version)
    return {
        key: _shade(heights, spot, sun_at((spot.e, spot.n), moment)) for key, (spot, moment) in asked.items()
    }


def _shade(heights: _Heights | None, spot: Position, sun: Sun) -> Shade:
    scanned = heights.scanned if heights else None
    if sun.height <= 0:
        return Shade("night", None, sun.height, scanned)
    if heights is None or not heights.covers(spot.e, spot.n):
        return Shade("unknown", None, sun.height, scanned)
    if sun.height < LOW:
        return Shade("low_sun", None, sun.height, scanned)
    top = spot.h + CHEST_M
    standing = [(spot.e + e, spot.n + n) for e, n in AROUND]
    # Nobody stands inside a wall. If the marker itself is under a roof, all rays end at once.
    if heights.solid_at(spot.e, spot.n) <= top:
        standing = [place for place in standing if heights.solid_at(*place) <= top]
    found = Counter(heights.hidden_by(e, n, top, sun) for e, n in standing)
    share = 1 - found["sun"] / len(standing)
    if 1 - CERTAIN < share < CERTAIN:
        return Shade("uncertain", share, sun.height, scanned)
    if share <= 1 - CERTAIN:
        return Shade("sun", share, sun.height, scanned)
    return Shade("house" if found["house"] >= found["tree"] else "tree", share, sun.height, scanned)


@dataclass(frozen=True, slots=True)
class _Heights:
    """The file that place.json calls `shade_map`, see contracts/place.schema.json. Heights in decimetres."""

    west: float
    south: float
    cell: float
    columns: int
    rows: int
    lowest: float
    scanned: str
    grids: memoryview[int]
    highest: int

    def covers(self, e: float, n: float) -> bool:
        return self._cell(e, n) is not None

    def _cell(self, e: float, n: float) -> int | None:
        column, row = int((e - self.west) // self.cell), int((n - self.south) // self.cell)
        inside = 0 <= column < self.columns and 0 <= row < self.rows
        return row * self.columns + column if inside else None

    def solid_at(self, e: float, n: float) -> float:
        cell = self._cell(e, n)
        return self.lowest if cell is None else self.lowest + self.grids[cell] / STEPS_PER_METRE

    def hidden_by(self, e: float, n: float, height: float, sun: Sun) -> Literal["sun", "house", "tree"]:
        """Walks towards the sun, cell by cell, until something is in the way or nothing higher can come."""
        east, north = self.cell * sin(radians(sun.azimuth)), self.cell * cos(radians(sun.azimuth))
        up = self.cell * tan(radians(sun.height)) * STEPS_PER_METRE
        size = self.columns * self.rows
        at, leaves = (height - self.lowest) * STEPS_PER_METRE, False
        while at <= self.highest and (cell := self._cell(e, n)) is not None:
            if self.grids[cell] > at:
                return "house"
            if self.grids[size + cell] <= at <= self.grids[2 * size + cell] != NO_LEAF:
                leaves = True
            e, n, at = e + east, n + north, at + up
        return "tree" if leaves else "sun"


def _read(version: UUID) -> _Heights | None:
    """None for places without a laser scan, such as models that somebody uploaded."""
    folder = files.finished(version)
    entry = json.loads((folder / "place.json").read_text()).get("shade_map")
    if entry is None:
        return None
    grids = memoryview(zlib.decompress((folder / entry.pop("file")).read_bytes())).cast("H")
    highest = max(height for height in grids if height != NO_LEAF)
    return _Heights(**entry, grids=grids, highest=highest)
