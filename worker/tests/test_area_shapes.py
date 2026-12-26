"""The geometry of an import from a map, each step alone and with numbers that one can check in the head."""

import numpy as np
import pytest

from tests.viewing import directions
from wellspace_worker.area import terrain, tree
from wellspace_worker.area.check import to_surface
from wellspace_worker.area.importer import Collected
from wellspace_worker.area.window import Window
from wellspace_worker.scene import Floats, Material, Part

WINDOW = Window(100, 200, 110, 230)
"""10 m wide and 30 m deep."""


@pytest.mark.parametrize(
    ("e", "n", "inside"),
    [
        (105, 215, True),
        *((100, 200, True), (110, 230, True)),
        *((99.9, 215, False), (110.1, 215, False), (105, 199.9, False), (105, 230.1, False)),
    ],
)
def test_a_window_holds_what_lies_within_all_four_sides(e: float, n: float, inside: bool) -> None:
    assert WINDOW.holds(np.array([[e, n, 0.0]])).tolist() == [inside]


@pytest.mark.parametrize(
    ("low", "high", "meets"),
    [
        ((90, 190), (120, 240), True),
        *(((90, 190), (100, 200), True), ((110, 230), (120, 240), True)),
        *(((80, 210), (99, 220), False), ((111, 210), (120, 220), False)),
        *(((102, 180), (108, 199), False), ((102, 231), (108, 240), False)),
    ],
)
def test_a_window_meets_every_box_that_it_shares_a_point_with(
    low: tuple[float, float], high: tuple[float, float], meets: bool
) -> None:
    assert WINDOW.meets(np.array(low), np.array(high)) == meets


def test_a_building_stays_if_it_is_whole_or_reaches_into_the_boundary() -> None:
    collected = Collected(Window(0, 0, 100, 100))
    whole, in_the_margin, across, outside = (
        np.array([[west, 50, 0], [east, 60, 5.0]])
        for west, east in ((45, 55), (5, 15), (90, 110), (110, 120))
    )
    assert [collected.wants(each) for each in (whole, in_the_margin, across, outside)] == [
        *(True, True, False, False)
    ]
    # From the middle, 40 m from every side, to far beyond the window.
    assert collected.wants(np.array([[50, 50, 0], [150, 50, 5.0]]))


def test_around_a_known_point_every_building_nearby_counts() -> None:
    collected = Collected(Window(0, 0, 6, 6), keep_partly_inside=True)
    assert collected.wants(np.array([[-50, -50, 0], [50, 50, 0], [0, 80, 9.0]]))
    assert not collected.wants(np.array([[7, 7, 0], [50, 50, 9.0]]))


TRIANGLE = [[0, 0, 0], [4, 0, 0], [0, 3, 0]]


@pytest.mark.parametrize(
    ("point", "distance"),
    [
        ((1, 1, 5), 5),
        ((1, 1, -5), 5),
        ((2, -3, 4), 5),
        ((-3, 1, 4), 5),
        # Straight away from the middle of the long side.
        ((2 + 3, 1.5 + 4, 0), 5),
        # Beyond each corner.
        *(((-3, -4, 12), 13), ((4 + 3, -4, 12), 13), ((-3, 3 + 4, 12), 13)),
    ],
)
@pytest.mark.parametrize("size", [1, 0.01])
def test_the_distance_to_a_surface_is_the_shortest_one(
    point: tuple[float, ...], distance: float, size: float
) -> None:
    beside = np.array([TRIANGLE, [[90, 90, 90]] * 3], dtype=float) * size
    for turned in (beside, beside[:, ::-1], np.roll(beside, 1, axis=1)):
        assert to_surface(np.array(point) * size, turned) == pytest.approx(distance * size)


def test_the_nearest_of_several_surfaces_counts() -> None:
    above = np.array(TRIANGLE) + np.array([0, 0, 3.0])
    assert to_surface(np.array([1, 1, 1.0]), np.array([TRIANGLE, above])) == pytest.approx(1)


def test_no_spot_of_a_triangle_is_nearer_than_the_distance() -> None:
    """Compared with 5,000 spots spread over each of 60 triangles that lie anywhere."""
    numbers = np.random.default_rng(3)
    shares = numbers.dirichlet([0.6, 0.6, 0.6], 5000)
    for triangle in numbers.uniform(-2, 2, (60, 3, 3)):
        point = numbers.uniform(-2, 2, 3)
        nearest = np.linalg.norm(shares @ triangle - point, axis=1).min()
        assert to_surface(point, triangle[None]) == pytest.approx(nearest, abs=0.03)
        assert to_surface(point, triangle[None]) <= nearest + 1e-9


def rectangle(west: float, south: float, east: float, north: float) -> Part:
    """Flat ground at a height of 7 m."""
    corners = [[west, south, 7], [east, south, 7], [east, north, 7], [west, north, 7.0]]
    return Part(np.array(corners), np.array([[0, 1, 2], [0, 2, 3]]), Material(cutout=True))


def test_cut_ground_fills_the_window_and_still_faces_up() -> None:
    ground = terrain.cut(rectangle(0, 0, 500, 500), WINDOW)
    a, b, c = np.moveaxis(ground.positions[ground.faces], 1, 0)
    up = np.cross(b - a, c - a)
    assert (up[:, 2] > 0).all()
    assert up[:, 2].sum() / 2 == pytest.approx(10 * 30)
    assert ground.material == Material(cutout=True)


@pytest.mark.parametrize(
    "beyond", [(95, 205, 105, 225), (105, 205, 115, 225), (102, 190, 107, 210), (102, 220, 107, 240)]
)
def test_ground_that_crosses_a_single_side_faces_up_too(beyond: tuple[float, float, float, float]) -> None:
    ground = terrain.cut(rectangle(*beyond), WINDOW)
    a, b, c = np.moveaxis(ground.positions[ground.faces], 1, 0)
    up = np.cross(b - a, c - a)[:, 2]
    assert (up > 0).all()
    assert up.sum() / 2 == pytest.approx(5 * 20 if beyond[2] - beyond[0] == 10 else 5 * 10)


def test_ground_that_ends_at_the_window_stays_as_it_is() -> None:
    ground = terrain.cut(rectangle(100, 200, 110, 230), WINDOW)
    assert (len(ground.positions), len(ground.faces)) == (4, 2)


@pytest.mark.parametrize("turn", [0, 1, 2])
def test_the_base_closes_all_four_sides(turn: int) -> None:
    """Whichever corner of a triangle its list begins with."""
    ground = rectangle(100, 200, 110, 230)
    ground = Part(ground.positions, np.roll(ground.faces, turn, axis=1))
    brown = Material(color=(0.5, 0.4, 0.3, 1))
    walls = terrain.base(ground, WINDOW, brown)
    assert walls.material == brown
    assert (walls.positions.min(axis=0).tolist(), walls.positions.max(axis=0).tolist()) == (
        *([100, 200, 1], [110, 230, 7]),
    )
    areas = {direction: round(area) for direction, area in directions(walls).items()}
    # Each wall faces outwards. Two are 10 m long, two 30 m, all 6 m high.
    assert areas == {(0, -1, 0): 60, (0, 1, 0): 60, (-1, 0, 0): 180, (1, 0, 0): 180}


def test_a_photograph_lies_on_the_ground_with_north_at_its_top() -> None:
    corners = np.array(
        [[100, 230, 0], [110, 230, 0], [100, 200, 0], [102.5, 215, 0], [90, 260, 0], [120, 0, 0.0]]
    )
    draped = terrain.drape(Part(corners, np.array([[0, 1, 2]])), WINDOW, Material(lit=False))
    assert draped.uvs is not None
    assert draped.uvs.tolist() == [[0, 0], [1, 0], [0, 1], [0.25, 0.5], [0, 0], [1, 1]]
    assert not draped.material.lit


def test_a_tree_is_a_closed_trunk_and_crown_one_metre_high() -> None:
    copies = tree.trees(np.array([[10, 20, 400, 12.0]]))
    shape = copies.shape
    assert shape.colors is not None
    trunk = (shape.colors == tree.TRUNK).all(axis=1)
    crown = (shape.colors == tree.CROWN).all(axis=1)
    assert (trunk | crown).all()

    def outline(points: Floats) -> list[tuple[float, float]]:
        """Height and distance from the middle."""
        around = np.hypot(points[:, 0], points[:, 1])
        return sorted({(round(h, 3), round(r, 3)) for h, r in zip(points[:, 2], around, strict=True)})

    assert outline(shape.positions[trunk]) == [(-0.05, 0.03), (0.3, 0.025)]
    assert outline(shape.positions[crown]) == list(tree.RINGS)
    a, b, c = np.moveaxis(shape.positions[shape.faces], 1, 0)
    across = np.cross(b - a, c - a)
    assert (np.linalg.norm(across, axis=1) > 0).all()
    # Everything faces away from the middle of its ring.
    outwards = (a + b + c)[:, :2] / 3
    assert (np.einsum("ij,ij->i", across[:, :2], outwards) > 0).all()
    # A side spans one step around the middle, so the crown is round and does not cut through itself.
    assert np.hypot(*(b - a)[:, :2].T).max() < 2 * 0.31 * np.sin(np.pi / tree.SIDES) + 1e-9
    # Every edge of the crown belongs to two triangles, so it has no holes.
    faces = shape.faces[crown[shape.faces].all(axis=1)]
    spots = np.unique(shape.positions.round(6), axis=0, return_inverse=True)[1][faces]
    edges = np.sort(np.concatenate([spots[:, [0, 1]], spots[:, [1, 2]], spots[:, [2, 0]]]), axis=1)
    assert set(np.unique(edges, axis=0, return_counts=True)[1].tolist()) == {2}


def test_trees_are_turned_differently_but_always_the_same_way() -> None:
    places = np.array([[1, 2, 400, 9], [2, 2, 400, 9], [1, 3, 400, 9], [1, 2, 500, 9.0]])
    first, east, north, higher = tree.trees(places).places[:, 4]
    assert first == pytest.approx(7.3 + 6.2 - 4 * np.pi)
    assert first == higher
    assert len({round(turn, 3) for turn in (first, east, north)}) == 3
    assert (tree.trees(places * 100).places[:, 4] < 2 * np.pi).all()
