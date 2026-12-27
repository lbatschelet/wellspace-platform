"""Measures the trees of a list in the points of a laser scan.

The list says which trees there are and where. The scan alone cannot: seen from above, the branches of one
wide tree look like several trees."""

import numpy as np

from wellspace_worker.area.grids import filled, lowest
from wellspace_worker.area.scans import GROUND, PLANTS, Scan
from wellspace_worker.scene import Floats, Ints

CELL_M = 0.5
GROUND_CELLS = 4
"""The ground changes less than the crowns: so many cells share one height."""
LOWEST_LEAF_M, HIGHEST_LEAF_M = 2.0, 45.0
"""Lower plants are shrubs and hedges. Nothing higher than this grows in a Swiss city, so it is a mistake."""
FEWEST_POINTS, FEWEST_CELLS, LOWEST_TREE_M = 20, 8, 2.5
REACH = 0.5
"""So far from its trunk a tree has leaves, as a part of its height. Further away is another plant."""
TOP = 0.995
"""The height that all but a few points stay under. Birds and wires are above."""
OUTLINE = 1.27
"""Flown over in winter, a crown shows gaps at its edge. This makes up for them."""


def measured(trees: Floats, scan: Scan) -> Floats:
    """The listed trees, as wide and high as in the scan. Those without leaves there are left out: they have
    been felled. Rows: east, north, height of the foot, width and height, in metres."""
    if not (scan.kinds == GROUND).any():
        return trees
    corner = np.floor(scan.positions.min(axis=0)[:2])
    places = ((scan.positions[:, :2] - corner) / CELL_M).astype(int)
    ground = _ground(places // GROUND_CELLS, scan)
    heights = scan.positions[:, 2] - ground[*(places // GROUND_CELLS).T]
    leaves = (scan.kinds == PLANTS) & (heights >= LOWEST_LEAF_M) & (heights <= HIGHEST_LEAF_M)
    cells, cell = np.unique(places[leaves], axis=0, return_inverse=True)
    owner = _owners(corner + (cells + 0.5) * CELL_M, trees)
    found = []
    for number, (*foot, _, _) in enumerate(trees):
        size = _size(int(np.count_nonzero(owner == number)), heights[leaves][owner[cell] == number])
        found += [[*foot, *size]] if size else []
    return np.array(found).reshape(-1, 5)


def _owners(cells: Floats, trees: Floats) -> Ints:
    """For every cell the number of its tree, or -1. A high tree reaches further than a low one."""
    owner, nearest = np.full(len(cells), -1), np.full(len(cells), REACH)
    for number, (east, north, _, _, height) in enumerate(trees):
        away = np.hypot(*(cells - [east, north]).T) / height
        closer = away < nearest
        owner[closer], nearest[closer] = number, away[closer]
    return owner


def _size(covered: int, heights: Floats) -> tuple[float, float] | None:
    """Width and height of a crown, or none if there are too few leaves for a tree."""
    if len(heights) < FEWEST_POINTS or covered < FEWEST_CELLS:
        return None
    height = float(np.quantile(heights, TOP))
    # Of the circle that covers as much ground.
    width = 2 * float(np.sqrt(covered * CELL_M**2 * OUTLINE / np.pi))
    return (width, height) if height >= LOWEST_TREE_M else None


def _ground(squares: Ints, scan: Scan) -> Floats:
    """The lowest point of the ground in every square. Gaps, as under houses, are filled from their edges."""
    hit = scan.kinds == GROUND
    return filled(lowest(squares[hit], scan.positions[hit, 2], squares.max(axis=0) + 1))
