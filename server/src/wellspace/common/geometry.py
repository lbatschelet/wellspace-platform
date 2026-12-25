"""Positions in Swiss coordinates: LV95 east and north, LN02 height, in metres."""

from collections.abc import Sequence
from itertools import pairwise
from typing import Annotated

from pydantic import Field

from wellspace.common.schema import Strict

East = Annotated[float, Field(ge=2_480_000, le=2_840_000)]
North = Annotated[float, Field(ge=1_070_000, le=1_300_000)]
Height = Annotated[float, Field(ge=-500, le=5_000)]

Point = tuple[float, float]
Ring = Annotated[list[tuple[East, North]], Field(min_length=3, max_length=500)]


class Position(Strict):
    e: East
    n: North
    h: Height


class View(Strict):
    """Where the camera looks. The tilt is fixed by the 3D view."""

    target: Position
    distance: Annotated[float, Field(gt=0, le=20_000)]
    bearing: Annotated[float, Field(ge=0, lt=360)]


def edges(ring: Sequence[Point]) -> list[tuple[Point, Point]]:
    return list(pairwise([*ring, ring[0]]))


def contains(ring: Sequence[Point], point: Point) -> bool:
    """Whether the point lies inside the ring: a line to the east crosses its edges an odd number of times."""
    e, n = point
    inside = False
    for (e1, n1), (e2, n2) in edges(ring):
        if (n1 > n) != (n2 > n) and e < (e2 - e1) * (n - n1) / (n2 - n1) + e1:
            inside = not inside
    return inside


def area(ring: Sequence[Point]) -> float:
    """Square metres."""
    e0, n0 = ring[0]
    doubled = sum((e1 - e0) * (n2 - n0) - (e2 - e0) * (n1 - n0) for (e1, n1), (e2, n2) in edges(ring))
    return abs(doubled) / 2


def _turn(a: Point, b: Point, c: Point) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _cross(a: Point, b: Point, c: Point, d: Point) -> bool:
    return _turn(a, b, c) * _turn(a, b, d) < 0 and _turn(c, d, a) * _turn(c, d, b) < 0


def is_simple(ring: Sequence[Point]) -> bool:
    """Whether no two edges cross each other."""
    lines = edges(ring)
    return not any(_cross(*first, *second) for i, first in enumerate(lines) for second in lines[i + 1 :])
