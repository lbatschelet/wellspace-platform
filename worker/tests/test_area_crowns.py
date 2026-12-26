"""Finding single trees in the points of a laser scan."""

import numpy as np
import pytest

from tests.scans import PLANTS, crown, field
from wellspace_worker.area import crowns, scans
from wellspace_worker.area.window import Window
from wellspace_worker.scene import Floats

HOUSE = 6


def found(*points: Floats) -> Floats:
    everything = np.concatenate(points)
    trees = crowns.find_trees(scans.Scan(everything[:, :3], everything[:, 3], "2024"))
    return trees[np.lexsort((trees[:, 1], trees[:, 0]))]


@pytest.mark.promise("E8")
def test_single_trees_are_found_with_their_place_and_size() -> None:
    trees = found(field(), crown(8, 10, 5, 9), crown(25, 12, 8, 14), crown(20, 32, 3, 4))
    assert trees[:, :3] == pytest.approx(
        np.array([[108, 210, 400], [120, 232, 400], [125, 212, 400]]), abs=0.15
    )
    # A little wider than what the laser hit, see OUTLINE.
    assert trees[:, 3] == pytest.approx([5 * 1.13, 3 * 1.13, 8 * 1.13], rel=0.08)
    assert trees[:, 4] == pytest.approx([9, 4, 14], abs=0.05)


@pytest.mark.promise("E8")
def test_crowns_that_touch_are_told_apart() -> None:
    trees = found(field(), crown(12, 20, 8, 12), crown(19, 20, 8, 10))
    assert trees[:, 0] == pytest.approx([112, 119], abs=0.6)
    assert trees[:, 4] == pytest.approx([12, 10], abs=0.1)


def test_one_uneven_crown_stays_one_tree() -> None:
    wide = crown(20, 20, 10, 12)
    wide[:, 2] += np.random.default_rng(3).uniform(-1.5, 1.5, len(wide))
    assert len(found(field(), wide)) == 1


def test_a_tree_stands_on_the_lowest_ground_below_it() -> None:
    (tree,) = found(field(slope=0.2), crown(20, 20, 6, 10, foot=404))
    assert 403 <= tree[2] <= 403.6
    assert tree[4] == pytest.approx(10, abs=0.6)


def test_ground_that_no_ray_reached_is_filled_from_around_it() -> None:
    ground = field(slope=0.1)
    hidden = np.hypot(ground[:, 0] - 120, ground[:, 1] - 220) < 5
    (tree,) = found(ground[~hidden], crown(20, 20, 6, 10, foot=402))
    assert tree[2] == pytest.approx(401.7, abs=0.4)
    assert tree[4] == pytest.approx(10, abs=0.4)


def test_a_square_gap_in_the_ground_is_filled_too() -> None:
    """At its sides only one neighbour is known."""
    ground = field()
    hidden = (np.abs(ground[:, :2] - [120, 220]) < 6).all(axis=1)
    (tree,) = found(ground[~hidden], crown(20, 20, 6, 10))
    assert tree[2] == 400


@pytest.mark.parametrize("corner", [(0, 0), (0, 36), (36, 0), (36, 36)])
def test_trees_at_the_edge_of_the_scan_are_found(corner: tuple[int, int]) -> None:
    x, y = corner
    (tree,) = found(field(), crown(x + 2, y + 2, 4, 6))
    assert tree[:2] == pytest.approx([102 + x, 202 + y], abs=0.1)


def flat(cells: int, height: float, points: int = 4) -> Floats:
    """A strip of two cells in width, at sea level, where numbers are exact."""
    x, y = np.divmod(np.arange(cells), 2)
    spots = np.column_stack([120.25 + x / 2, 220.25 + y / 2, np.full(cells, height), np.full(cells, PLANTS)])
    return np.repeat(spots, points, axis=0)


def test_the_limits_themselves_still_count() -> None:
    ground = field(height=0)
    assert len(found(ground, flat(8, 2.5))) == 1
    assert len(found(ground, flat(7, 2.5))) == 0
    assert len(found(ground, flat(8, 2.49))) == 0
    assert len(found(ground, flat(10, 6, points=2))) == 1
    assert len(found(ground, flat(10, 6, points=2)[1:])) == 0
    assert found(ground, flat(10, 45))[0, 4] == 45
    # Leaves at two metres belong to the crown, and make this one large enough. Lower ones do not.
    assert len(found(ground, flat(6, 6), flat(10, 2)[24:])) == 1
    assert len(found(ground, flat(6, 6), flat(10, 1.99)[24:])) == 0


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
def test_other_things_are_no_trees(what: Floats) -> None:
    assert found(field(), what).shape == (0, 5)


def test_a_single_bird_does_not_make_a_tree_higher() -> None:
    bird = np.array([[120, 220, 420, PLANTS]])
    (tree,) = found(field(), crown(20, 20, 6, 10), bird)
    assert tree[4] == pytest.approx(10, abs=0.1)


def test_without_any_ground_nothing_can_be_measured() -> None:
    assert found(crown(20, 20, 6, 10)).shape == (0, 5)
    assert crowns.find_trees(scans.Scan(np.zeros((0, 3)), np.zeros(0), "2024")).shape == (0, 5)


def test_a_window_grows_on_all_sides() -> None:
    assert Window(10, 20, 30, 40).wider(3) == Window(7, 17, 33, 43)
