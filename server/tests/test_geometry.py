import pytest
from hypothesis import given
from hypothesis import strategies as st

from wellspace.common import geometry

SQUARE = [
    (2_600_000.0, 1_200_000.0),
    (2_600_100.0, 1_200_000.0),
    (2_600_100.0, 1_200_100.0),
    (2_600_000.0, 1_200_100.0),
]
L_SHAPE = [(0.0, 0.0), (10.0, 0.0), (10.0, 4.0), (4.0, 4.0), (4.0, 10.0), (0.0, 10.0)]


@given(st.floats(1, 99), st.floats(1, 99))
def test_points_in_a_square_are_inside(de: float, dn: float) -> None:
    assert geometry.contains(SQUARE, (2_600_000 + de, 1_200_000 + dn))


@given(st.floats(101, 10_000), st.floats(-10_000, 10_000))
def test_points_beside_a_square_are_outside(de: float, dn: float) -> None:
    assert not geometry.contains(SQUARE, (2_600_000 + de, 1_200_000 + dn))


@pytest.mark.parametrize(("point", "inside"), [((2.0, 8.0), True), ((8.0, 2.0), True), ((8.0, 8.0), False)])
def test_a_ring_may_bend_inwards(point: geometry.Point, inside: bool) -> None:
    assert geometry.contains(L_SHAPE, point) is inside
    assert geometry.contains(L_SHAPE[::-1], point) is inside


def test_area() -> None:
    assert geometry.area(SQUARE) == pytest.approx(10_000)
    assert geometry.area(L_SHAPE[::-1]) == pytest.approx(64)


def test_a_bow_tie_is_not_simple() -> None:
    a, b, c, d = SQUARE
    assert geometry.is_simple([a, b, c, d])
    assert not geometry.is_simple([a, c, b, d])
