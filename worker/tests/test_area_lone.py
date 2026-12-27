"""Trees that the list lacks, where a laser scan shows them clearly."""

import numpy as np
import pytest

from tests.scans import HOUSE, crown, field
from wellspace_worker.area import crowns, lone, scans
from wellspace_worker.scene import Floats, Ints

NONE = np.zeros((0, 5))


def found(*points: Floats, listed: Floats = NONE) -> Floats:
    everything = np.concatenate([field(), *points])
    leaves = crowns.leaves(scans.Scan(everything[:, :3], everything[:, 3], "2024"))
    assert leaves is not None
    trees = lone.lone_trees(leaves, crowns.measured(listed, leaves)[1])
    return trees[np.lexsort((trees[:, 1], trees[:, 0]))]


def tree(x: float, y: float, height: float = 9) -> Floats:
    return np.array([[100 + x, 200 + y, 400, 99, height]])


def as_house(points: Floats) -> Floats:
    return np.column_stack([points[:, :3], np.full(len(points), HOUSE)])


def turned(points: Floats, narrower: float) -> Floats:
    """The same leaves around (120, 220), closer together in one direction."""
    return (points - [120, 220, 0, 0]) * [narrower, 1, 1, 1] + [120, 220, 0, 0]


@pytest.mark.promise("E8")
def test_small_trees_that_stand_free_are_found_with_their_place_and_size() -> None:
    """As on the island at Viktoriaplatz in Bern, where three young trees almost touch."""
    trees = found(crown(10, 10, 4, 8), crown(15, 13, 4, 9), crown(9, 30, 5, 6.5))
    assert trees[:, :3] == pytest.approx(
        np.array([[109, 230, 400], [110, 210, 400], [115, 213, 400]]), abs=0.15
    )
    assert trees[:, 3] == pytest.approx([5 * 1.13, 4 * 1.13, 4 * 1.13], rel=0.1)
    assert trees[:, 4] == pytest.approx([6.5, 8, 9], abs=0.05)


@pytest.mark.promise("E8")
def test_the_branches_of_a_wide_crown_are_no_trees() -> None:
    turns = np.arange(0, 2 * np.pi, np.pi / 4)
    branches = [crown(20 + 6 * np.cos(turn), 20 + 6 * np.sin(turn), 5, 16) for turn in turns]
    assert len(found(crown(20, 20, 8, 17), *branches)) == 0
    assert len(found(*branches)) == 0


@pytest.mark.promise("E8")
def test_what_touches_a_listed_tree_or_a_house_is_none() -> None:
    small = crown(20, 20, 5, 8)
    assert len(found(small, crown(28, 20, 6, 9), listed=tree(28, 20))) == 1
    assert len(found(small, crown(25.5, 20, 6, 9), listed=tree(25.5, 20))) == 0
    assert len(found(small, as_house(crown(28, 20, 6, 9)))) == 1
    assert len(found(small, as_house(crown(25.5, 20, 6, 9)))) == 0


def test_a_listed_tree_is_not_found_again() -> None:
    assert len(found(crown(20, 20, 5, 8), listed=tree(20, 20))) == 0


def test_a_foot_stands_on_the_lowest_ground_below_the_leaves() -> None:
    everything = np.concatenate([field(height=399, slope=0.2), crown(20, 20, 6, 10, foot=403)])
    leaves = crowns.leaves(scans.Scan(everything[:, :3], everything[:, 3], "2024"))
    assert leaves is not None
    ((*_, foot, _, height),) = lone.lone_trees(leaves, np.zeros(leaves.houses.shape, bool))
    assert 402 <= foot <= 402.6
    assert height == pytest.approx(10, abs=0.6)


@pytest.mark.parametrize("corner", [(2, 2), (2, 38), (38, 2), (38, 38)])
def test_trees_at_the_edge_of_the_scan_are_found(corner: tuple[int, int]) -> None:
    ((e, n, *_),) = found(crown(*corner, 4, 6.5))
    assert (e, n) == pytest.approx((100 + corner[0], 200 + corner[1]), abs=0.1)


@pytest.mark.parametrize(
    "what",
    [
        turned(crown(20, 20, 8, 9), 0.45),
        crown(20, 20, 2.5, 11),
        crown(20, 20, 7, 5),
        crown(20, 20, 2.3, 5),
        crown(20, 20, 5, 9)[::20],
    ],
    ids=["a hedge", "a lamp", "a bush", "a shrub", "a flock of birds"],
)
def test_other_things_are_no_trees(what: Floats) -> None:
    assert found(what).shape == (0, 5)


def block(across: int, along: int) -> Ints:
    return np.array([(i, j) for i in range(across) for j in range(along)])


@pytest.mark.parametrize(
    ("width", "height", "tree"),
    [
        (3.0, 10.0, True),
        (2.99, 10.0, False),
        (5.0, 5.0, True),
        (5.01, 5.0, False),
        (3.0, 5.9, True),
        (2.9, 5.9, False),
        (2.9, 6.0, True),
    ],
)
def test_the_limits_themselves_still_count(width: float, height: float, tree: bool) -> None:
    assert lone._looks_like_a_tree(block(6, 6), width, height) is tree


def test_a_tree_is_about_as_long_as_it_is_wide() -> None:
    # The spread of n cells in a row is n² - 1.
    assert (6**2 - 1) / (11**2 - 1) < lone.ROUND < (6**2 - 1) / (10**2 - 1)
    assert lone._looks_like_a_tree(block(6, 10), 5, 9)
    assert lone._looks_like_a_tree(block(10, 6), 5, 9)
    assert not lone._looks_like_a_tree(block(6, 11), 5, 9)


@pytest.mark.parametrize(("valley", "clear"), [(6.0, True), (6.1, False)])
def test_a_hill_stands_out_if_the_way_to_the_next_leads_down(valley: float, clear: bool) -> None:
    hills = np.array([[0, 0, 0, 0, 0], [0, 10, valley, 20, 0], [0, 0, 0, 0, 0]], dtype=float)
    top = lone._tops(hills)
    assert (top[1, 1], top[1, 2], top[1, 3]) == (6, 8, 8)
    assert lone._stands_out(hills, top)[[6, 8]].tolist() == [clear, True]
