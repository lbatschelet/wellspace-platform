"""Promises L10 and L11: where the sun stands, and what is in its way."""

from datetime import UTC, datetime
from math import asin, atan2, cos, radians, sin
from uuid import UUID, uuid4

import pytest

from tests.skylines import Cells, build
from wellspace.common.geometry import Position
from wellspace.places import contract as places
from wellspace.places import files, shade
from wellspace.places.sun import Sun, _place_in_the_sky, sun_at, to_degrees

WEST, SOUTH = 2_681_400, 1_249_300
NOON = datetime(2027, 12, 21, 11, 28, tzinfo=UTC)
"""The sun stands in the south, 19 degrees high."""
SUMMER = datetime(2027, 6, 21, 11, 27, tzinfo=UTC)
"""66 degrees."""


@pytest.mark.promise("L10")
@pytest.mark.parametrize(
    ("spot", "moment", "height", "azimuth"),
    [
        ((2681430, 1249310), datetime(2027, 8, 10, 11, 30, tzinfo=UTC), 58.153, 178.594),
        ((2681430, 1249310), datetime(2027, 12, 21, 11, 30, tzinfo=UTC), 19.159, 180.706),
        ((2681430, 1249310), datetime(2027, 6, 21, 4, 30, tzinfo=UTC), 7.939, 63.011),
        ((2500000, 1118000), datetime(2030, 3, 20, 15, 0, tzinfo=UTC), 26.844, 239.118),
        ((2790000, 1170000), datetime(2025, 10, 5, 8, 0, tzinfo=UTC), 23.766, 125.196),
        ((2600000, 1200000), datetime(2026, 6, 21, 23, 0, tzinfo=UTC), -19.240, 352.188),
    ],
)
def test_the_sun_stands_where_astronomers_say(
    spot: tuple[float, float], moment: datetime, height: float, azimuth: float
) -> None:
    """The numbers come from the algorithm of the US energy laboratory NREL (pvlib 0.13), and the direction of
    the grid from PROJ."""
    found = sun_at(spot, moment)
    assert found.height == pytest.approx(height, abs=0.02)
    assert found.azimuth == pytest.approx(azimuth, abs=0.03)


def test_the_sun_among_the_stars_as_in_the_textbook() -> None:
    """Meeus, Astronomical Algorithms, example 25.a: 13 October 1992. The sun's longitude and the tilt of the
    earth's axis are printed there; 0.00569 is what the light's travel time takes off."""
    longitude, tilt = radians(199.90988 - 0.00569), radians(23.44023)
    declination, right_ascension = _place_in_the_sky(-0.072183436)
    assert declination == pytest.approx(asin(sin(tilt) * sin(longitude)), abs=radians(2e-5))
    expected = atan2(cos(tilt) * sin(longitude), cos(longitude))
    assert right_ascension == pytest.approx(expected, abs=radians(2e-5))


@pytest.mark.parametrize(
    ("spot", "longitude", "latitude"),
    [
        ((2681430, 1249310), 8.5171418, 47.3895844),
        ((2500000, 1118000), 6.1429542, 46.2060070),
        ((2790000, 1170000), 9.9211909, 46.6541829),
        ((2723000, 1077000), 9.0215544, 45.8334798),
    ],
)
def test_swiss_coordinates_become_degrees(
    spot: tuple[float, float], longitude: float, latitude: float
) -> None:
    assert to_degrees(spot) == pytest.approx((longitude, latitude), abs=2e-5)


@pytest.fixture
def version() -> UUID:
    return uuid4()


def wall(south: int, height: float, *, thick: int = 1) -> Cells:
    """From west to east through the whole place."""
    return {(e, n): height for e in range(100) for n in range(south, south + thick)}


def at(version: UUID, moment: datetime, e: float = 50.5, n: float = 50.5, up: float = 0) -> places.Shade:
    return places.shades(version, {"it": (Position(e=WEST + e, n=SOUTH + n, h=400 + up), moment)})["it"]


@pytest.mark.promise("L11")
def test_a_wall_throws_a_shadow_of_the_right_length(version: UUID) -> None:
    """At 19.2 degrees 11.1 m of wall above the chest reach 32 m far."""
    build(version, WEST, SOUTH, wall(10, 12.2))
    assert at(version, NOON, n=38).kind == "house"
    assert at(version, NOON, n=42).kind == "uncertain"
    assert at(version, NOON, n=46).kind == "sun"
    assert at(version, SUMMER, n=18).kind == "sun"
    assert at(version, NOON, n=5).kind == "sun"
    once, twice = at(version, NOON, n=42), at(version, NOON, n=42)
    assert once == twice


@pytest.mark.parametrize(
    ("azimuth", "e", "n"),
    [(0, 50, 60), (90, 60, 50), (180, 50, 40), (270, 40, 50), (45, 58, 58), (225, 42, 42)],
)
def test_what_stands_towards_the_sun_is_in_the_way(version: UUID, azimuth: float, e: int, n: int) -> None:
    tower = {(e + right, n + up): 30.0 for right in range(-3, 4) for up in range(-3, 4)}
    build(version, WEST, SOUTH, tower)
    heights = shade._read(version)
    spot = Position(e=WEST + 50.5, n=SOUTH + 50.5, h=400)
    assert shade._shade(heights, spot, Sun(30, azimuth)).kind == "house"
    assert shade._shade(heights, spot, Sun(30, (azimuth + 180) % 360)).kind == "sun"


def test_a_crown_throws_shade_but_light_comes_in_below_it(version: UUID) -> None:
    crown = {(e, n): (5.0, 9.0) for e in range(40, 61) for n in range(30, 41)}
    build(version, WEST, SOUTH, {}, leaves=crown)
    assert [at(version, NOON, n=n).kind for n in (35, 38, 55, 80)] == ["sun", "sun", "tree", "sun"]
    assert at(version, SUMMER, n=35).kind == "tree"
    assert at(version, SUMMER, n=35, up=20).kind == "sun"


def test_a_wall_behind_a_tree_counts_as_a_house(version: UUID) -> None:
    crown = {(e, 45): (0.5, 9.0) for e in range(100)}
    build(version, WEST, SOUTH, wall(40, 20), leaves=crown)
    assert at(version, NOON).kind == "house"


def test_the_share_says_how_many_spots_around_agree(version: UUID) -> None:
    """The shadow ends between the marker and the spots north of it."""
    build(version, WEST, SOUTH, wall(10, 12.2))
    found = at(version, NOON, n=42)
    assert found.share is not None
    assert found.share * 17 == pytest.approx(round(found.share * 17))
    assert 0.1 < found.share < 0.9
    assert found.sun_height == pytest.approx(19.2, abs=0.05)
    assert found.scanned == "2024"


def test_spots_inside_a_wall_do_not_count(version: UUID) -> None:
    """Somebody leans against the north side of a house that ends west of them, in the evening sun."""
    build(version, WEST, SOUTH, {(e, n): 20 for e in range(50, 100) for n in range(100)})
    found = at(version, datetime(2027, 6, 21, 15, 0, tzinfo=UTC), e=49.5)
    assert (found.kind, found.share) == ("sun", 0)


def test_under_a_roof_there_is_no_sun(version: UUID) -> None:
    build(version, WEST, SOUTH, {(e, n): 5 for e in range(45, 56) for n in range(45, 56)})
    assert at(version, SUMMER).kind == "house"
    assert at(version, SUMMER, up=5).kind == "sun"


def test_what_nobody_can_know_is_said(version: UUID) -> None:
    build(version, WEST, SOUTH, wall(10, 12))
    assert at(version, datetime(2027, 12, 21, 23, tzinfo=UTC)).kind == "night"
    low = at(version, datetime(2027, 12, 21, 14, 45, tzinfo=UTC))
    assert (low.kind, low.share) == ("low_sun", None)
    assert 0 < low.sun_height < 10
    assert low.scanned == "2024"
    outside = at(version, NOON, e=-1)
    assert (outside.kind, outside.share, outside.scanned) == ("unknown", None, "2024")
    files.write_json(files.finished(version) / "place.json", {})
    assert at(version, NOON).kind == "unknown"
    assert at(version, NOON).scanned is None


def test_edges_of_the_grid_belong_to_it(version: UUID) -> None:
    build(version, WEST, SOUTH, {})
    for e, n, inside in [
        (0, 0, True),
        (99.9, 99.9, True),
        (100, 50, False),
        (50, 100, False),
        (50, -0.1, False),
        (-0.1, 50, False),
    ]:
        assert (at(version, NOON, e=e, n=n).kind == "sun") is inside, (e, n)


@pytest.mark.parametrize(("height", "kind"), [(0, "night"), (0.5, "low_sun"), (9.9, "low_sun"), (10, "sun")])
def test_from_which_height_on_the_sun_counts(version: UUID, height: float, kind: str) -> None:
    build(version, WEST, SOUTH, {})
    spot = Position(e=WEST + 50.5, n=SOUTH + 50.5, h=400)
    assert shade._shade(shade._read(version), spot, Sun(height, 180)).kind == kind


@pytest.mark.parametrize(
    ("houses", "trees", "kind", "share"),
    [
        (0, 1, "sun", 0.1),
        (0, 2, "uncertain", 0.2),
        (8, 0, "uncertain", 0.8),
        (0, 9, "tree", 0.9),
        (6, 4, "house", 1),
        (5, 5, "house", 1),
        (4, 6, "tree", 1),
    ],
)
def test_nine_of_ten_spots_decide(
    version: UUID, monkeypatch: pytest.MonkeyPatch, houses: int, trees: int, kind: str, share: float
) -> None:
    """Ten spots in a row to the north-east, the sun in the south-east, and something there for some."""
    monkeypatch.setattr(shade, "AROUND", [(step, step) for step in range(10)])
    crowns = {(60 + houses + step, 40 + houses + step): (0.0, 30.0) for step in range(trees)}
    build(version, WEST, SOUTH, {(60 + step, 40 + step): 30 for step in range(houses)}, leaves=crowns)
    spot = Position(e=WEST + 50.5, n=SOUTH + 50.5, h=400)
    found = shade._shade(shade._read(version), spot, Sun(30, 135))
    assert found.kind == kind
    assert found.share == pytest.approx(share)


def test_something_low_to_stand_on_is_no_wall(version: UUID) -> None:
    """A platform as high as the chest. A house stands east of it, the evening sun comes from the west."""
    platform: Cells = {(e, n): 1.1 for e in range(100) for n in range(100)}
    build(version, WEST, SOUTH, platform | {(e, n): 20 for e in range(51, 100) for n in range(100)})
    spot = Position(e=WEST + 50.5, n=SOUTH + 50.5, h=400)
    found = shade._shade(shade._read(version), spot, Sun(30, 270))
    assert (found.kind, found.share) == ("sun", 0)


@pytest.mark.parametrize(
    ("house", "crown", "expected"),
    [
        (2.0, None, "sun"),
        (2.1, None, "house"),
        (0, (2.0, 9.0), "tree"),
        (0, (1.0, 2.0), "tree"),
        (0, (2.1, 9.0), "sun"),
        (0, (1.0, 1.9), "sun"),
    ],
)
def test_what_is_exactly_as_high(
    version: UUID, house: float, crown: tuple[float, float] | None, expected: str
) -> None:
    """A roof lets the sun pass at its own height, a crown does not."""
    build(version, WEST, SOUTH, {(50, 50): house}, leaves={(50, 50): crown} if crown else {})
    heights = shade._read(version)
    assert heights is not None
    assert heights.hidden_by(WEST + 50.5, SOUTH + 50.5, 402, Sun(30, 180)) == expected


def test_heights_above_three_kilometres_fit(version: UUID) -> None:
    """The file counts decimetres in two bytes, up to 6.5 km above the lowest ground."""
    ground: Cells = {(e, n): 3400 for e in range(100) for n in range(100)}
    build(version, WEST, SOUTH, ground | wall(40, 3420), ground=-3000)
    assert at(version, NOON).kind == "house"
    assert at(version, SUMMER).kind == "sun"
