"""Measuring the trees of a list in the points of a laser scan."""

import numpy as np
import pytest

from tests.scans import HOUSE, PLANTS, crown, field
from wellspace_worker.area import crowns, scans
from wellspace_worker.area.window import Window
from wellspace_worker.scene import Floats


def listed(*trees: tuple[float, float, float]) -> Floats:
    """Place and height. The list knows no width, so ours is a guess."""
    return np.array([[100 + x, 200 + y, 400, 99, height] for x, y, height in trees])


def measured(trees: Floats, *points: Floats) -> Floats:
    everything = np.concatenate(points)
    leaves = crowns.leaves(scans.Scan(everything[:, :3], everything[:, 3], "2024"))
    assert leaves is not None
    return crowns.measured(trees, leaves)[0]


@pytest.mark.promise("E8")
def test_listed_trees_get_the_size_that_the_scan_shows() -> None:
    trees = listed((8, 10, 9), (25, 12, 13), (20, 32, 5))
    found = measured(trees, field(), crown(8, 10, 5, 9), crown(25, 12, 8, 14), crown(20, 32, 3, 4))
    assert found[:, :3].tolist() == trees[:, :3].tolist()
    # A little wider than what the laser hit, see OUTLINE.
    assert found[:, 3] == pytest.approx([5 * 1.13, 8 * 1.13, 3 * 1.13], rel=0.08)
    assert found[:, 4] == pytest.approx([9, 14, 4], abs=0.05)


@pytest.mark.promise("E8")
def test_a_wide_crown_with_many_tops_stays_one_tree() -> None:
    """As at Viktoriaplatz in Bern: from above, every large branch of a plane tree looks like a tree."""
    turns = np.arange(0, 2 * np.pi, np.pi / 4)
    branches = [crown(20 + 6 * np.cos(turn), 20 + 6 * np.sin(turn), 5, 16) for turn in turns]
    (tree,) = measured(listed((20, 20, 20)), field(), crown(20, 20, 5, 20), *branches)
    assert tree[:2].tolist() == [120, 220]
    assert tree[3] == pytest.approx(17, abs=1)
    assert tree[4] == pytest.approx(20, abs=0.1)


@pytest.mark.promise("E8")
def test_leaves_without_a_listed_tree_make_none() -> None:
    (tree,) = measured(listed((10, 10, 9)), field(), crown(10, 10, 5, 9), crown(30, 30, 5, 9))
    assert tree[:2].tolist() == [110, 210]
    assert tree[3] == pytest.approx(5 * 1.13, rel=0.08)


@pytest.mark.promise("E8")
def test_a_listed_tree_that_was_felled_is_left_out() -> None:
    trees = listed((10, 10, 9), (30, 30, 9))
    assert measured(trees, field(), crown(30, 30, 5, 9))[:, 0].tolist() == [130]
    assert measured(trees, field()).shape == (0, 5)


def test_a_place_without_listed_trees_has_none() -> None:
    assert measured(np.zeros((0, 5)), field(), crown(10, 10, 5, 9)).shape == (0, 5)


def test_between_two_trunks_the_higher_tree_reaches_further() -> None:
    """All leaves are 6 m high, from one trunk to the other and beyond."""
    x, y = (values.ravel() for values in np.meshgrid(np.arange(5.25, 35, 0.5), np.arange(18.25, 22, 0.5)))
    leaves = np.repeat(np.column_stack([100 + x, 200 + y, x * 0 + 406, x * 0 + PLANTS]), 2, axis=0)
    high, low = measured(listed((14, 20, 16), (26, 20, 8)), field(), leaves)
    across = np.pi / 4 / 1.27
    # The high one has everything up to 8 m from its trunk, and the low one the rest within 4 m.
    assert high[3] ** 2 * across == pytest.approx(16 * 4, rel=0.05)
    assert low[3] ** 2 * across == pytest.approx(8 * 4, rel=0.05)


def test_the_height_counts_from_the_ground_below_the_leaves() -> None:
    (tree,) = measured(listed((20, 20, 9)), field(slope=0.2), crown(20, 20, 6, 10, foot=404))
    assert tree[2] == 400
    assert tree[4] == pytest.approx(10, abs=0.6)


def test_ground_that_no_ray_reached_is_filled_from_around_it() -> None:
    ground = field(slope=0.1)
    hidden = np.hypot(ground[:, 0] - 120, ground[:, 1] - 220) < 5
    (tree,) = measured(listed((20, 20, 9)), ground[~hidden], crown(20, 20, 6, 10, foot=402))
    assert tree[4] == pytest.approx(10, abs=0.4)


def test_a_square_gap_in_the_ground_is_filled_too() -> None:
    """At its sides only one neighbour is known."""
    ground = field()
    hidden = (np.abs(ground[:, :2] - [120, 220]) < 6).all(axis=1)
    (tree,) = measured(listed((20, 20, 9)), ground[~hidden], crown(20, 20, 6, 10))
    assert tree[4] == pytest.approx(10, abs=0.05)


@pytest.mark.parametrize("corner", [(0, 0), (0, 36), (36, 0), (36, 36)])
def test_trees_at_the_edge_of_the_scan_are_measured(corner: tuple[int, int]) -> None:
    x, y = corner
    (tree,) = measured(listed((x + 2, y + 2, 6)), field(), crown(x + 2, y + 2, 4, 6))
    assert tree[3] == pytest.approx(4 * 1.13, rel=0.1)


def flat(cells: int, height: float, points: int = 4) -> Floats:
    """A strip of two cells in width, at sea level, where numbers are exact."""
    x, y = np.divmod(np.arange(cells), 2)
    spots = np.column_stack([120.25 + x / 2, 220.25 + y / 2, np.full(cells, height), np.full(cells, PLANTS)])
    return np.repeat(spots, points, axis=0)


def test_the_limits_themselves_still_count() -> None:
    ground, here = field(height=0), listed((21, 20.5, 20))
    assert len(measured(here, ground, flat(8, 2.5))) == 1
    assert len(measured(here, ground, flat(7, 2.5))) == 0
    assert len(measured(here, ground, flat(8, 2.49))) == 0
    assert len(measured(here, ground, flat(10, 6, points=2))) == 1
    assert len(measured(here, ground, flat(10, 6, points=2)[1:])) == 0
    assert measured(here, ground, flat(10, 45))[0, 4] == 45
    # Leaves at two metres belong to the crown, and make this one large enough. Lower ones do not.
    assert len(measured(here, ground, flat(6, 6), flat(10, 2)[24:])) == 1
    assert len(measured(here, ground, flat(6, 6), flat(10, 1.99)[24:])) == 0


@pytest.mark.parametrize(
    "what",
    [
        np.repeat(crown(20, 20, 1, 6), 5, axis=0),
        crown(20, 20, 5, 1.9),
        crown(20, 20, 5, 2.4),
        crown(20, 20, 5, 60),
        crown(20, 20, 5, 9)[::20],
        crown(20, 20, 5, 9) * [1, 1, 1, 0] + [0, 0, 0, HOUSE],
    ],
    ids=["a pole", "a hedge", "a shrub", "a crane", "a flock of birds", "a house"],
)
def test_other_things_do_not_stand_for_a_felled_tree(what: Floats) -> None:
    assert measured(listed((20, 20, 9)), field(), what).shape == (0, 5)


def test_a_single_bird_does_not_make_a_tree_higher() -> None:
    bird = np.array([[120, 220, 420, PLANTS]])
    (tree,) = measured(listed((20, 20, 9)), field(), crown(20, 20, 6, 10), bird)
    assert tree[4] == pytest.approx(10, abs=0.1)


def test_without_any_ground_nothing_can_be_measured() -> None:
    for points in (crown(20, 20, 6, 10), np.zeros((0, 4))):
        assert crowns.leaves(scans.Scan(points[:, :3], points[:, 3], "2024")) is None


def test_a_window_grows_on_all_sides() -> None:
    assert Window(10, 20, 30, 40).wider(3) == Window(7, 17, 33, 43)
