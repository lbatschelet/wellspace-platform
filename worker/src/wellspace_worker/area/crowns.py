"""Finds single trees in the points of a laser scan.

Seen from above, the crowns form hills. Every spot on such a hill belongs to the tree whose top one reaches by
always walking to the highest neighbour."""

import numpy as np

from wellspace_worker.area.scans import GROUND, PLANTS, Scan
from wellspace_worker.scene import Floats, Ints

CELL_M = 0.5
GROUND_CELLS = 4
"""The ground changes less than the crowns: so many cells share one height."""
LOWEST_LEAF_M, HIGHEST_LEAF_M = 2.0, 45.0
"""Lower plants are shrubs and hedges. Nothing higher than this grows in a Swiss city, so it is a mistake."""
FEWEST_POINTS, FEWEST_CELLS, LOWEST_TREE_M = 20, 8, 2.5
TOP = 0.995
"""The height that all but a few points stay under. Birds and wires are above."""
OUTLINE = 1.27
"""Flown over in winter, a crown shows gaps at its edge. This makes up for them."""

BELL = np.exp(-0.5 * (np.arange(-6, 7) / 2) ** 2)
BELL /= BELL.sum()
"""Weights of the surroundings, over 3 m to each side. They even out single branches: otherwise a large crown
would become several trees."""
NEIGHBOURS = np.array([(i, j) for i in (-1, 0, 1) for j in (-1, 0, 1)])
SIDES = np.array([(0, 1), (0, -1), (1, 0), (-1, 0)])


def find_trees(scan: Scan) -> Floats:
    """East, north, height of the foot, width and height of every tree, in metres."""
    if not (scan.kinds == GROUND).any():
        return np.zeros((0, 5))
    corner = np.floor(scan.positions.min(axis=0)[:2])
    places = ((scan.positions[:, :2] - corner) / CELL_M).astype(int)
    ground = _ground(places // GROUND_CELLS, scan)
    heights = scan.positions[:, 2] - ground[*(places // GROUND_CELLS).T]
    leaves = (scan.kinds == PLANTS) & (heights >= LOWEST_LEAF_M) & (heights <= HIGHEST_LEAF_M)
    crowns = np.zeros(places.max(axis=0) + 1)
    places, heights = places[leaves], heights[leaves]
    np.maximum.at(crowns, tuple(places.T), heights)
    tree = _tops(_smooth(crowns))[*places.T]
    order = np.argsort(tree)
    ends = np.flatnonzero(np.diff(tree[order])) + 1
    groups = zip(np.split(places[order], ends), np.split(heights[order], ends), strict=True)
    found = [tree for group in groups for tree in _measure(*group, ground)]
    trees = np.array(found).reshape(-1, 5)
    trees[:, :2] += corner
    return trees


def _measure(places: Ints, heights: Floats, ground: Floats) -> list[Floats]:
    """One tree, or none if it is too small to be one."""
    if len(heights) < FEWEST_POINTS:
        return []
    covered, height = np.unique(places, axis=0), np.quantile(heights, TOP)
    if len(covered) < FEWEST_CELLS or height < LOWEST_TREE_M:
        return []
    middle = (covered.mean(axis=0) + 0.5) * CELL_M
    foot = ground[*(covered // GROUND_CELLS).T].min()
    # Of the circle that covers as much ground.
    width = 2 * np.sqrt(len(covered) * CELL_M**2 * OUTLINE / np.pi)
    return [np.array([*middle, foot, width, height])]


def _ground(squares: Ints, scan: Scan) -> Floats:
    """The lowest point of the ground in every square. Gaps, as under houses, are filled from their edges."""
    hit = scan.kinds == GROUND
    ground = np.full(squares.max(axis=0) + 1, np.inf)
    np.minimum.at(ground, tuple(squares[hit].T), scan.positions[hit, 2])
    while np.isinf(ground).any():
        sides = _around(ground, SIDES)
        known = np.isfinite(sides)
        reached = np.isinf(ground) & known.any(axis=0)
        ground[reached] = np.where(known, sides, 0).sum(axis=0)[reached] / known.sum(axis=0)[reached]
    return ground


def _smooth(heights: Floats) -> Floats:
    for axis in (0, 1):
        heights = np.apply_along_axis(np.convolve, axis, heights, BELL, "same")
    return heights


def _tops(heights: Floats) -> Ints:
    """For every cell the number of the cell on top of its hill.

    Among equally high neighbours the first one counts, so nobody walks in circles."""
    steps = NEIGHBOURS[np.nanargmax(_around(heights, NEIGHBOURS), axis=0)]
    to = (np.arange(heights.size).reshape(heights.shape) + steps @ [heights.shape[1], 1]).ravel()
    while (to[to] != to).any():
        to = to[to]
    return np.asarray(to.reshape(heights.shape))


def _around(values: Floats, steps: Ints) -> Floats:
    """The values of the neighbours in these directions, stacked. Beyond the edge there is no number."""
    rows, columns = values.shape
    padded = np.full((rows + 2, columns + 2), np.nan)
    padded[1:-1, 1:-1] = values
    return np.stack([padded[1 + i :, 1 + j :][:rows, :columns] for i, j in steps])
