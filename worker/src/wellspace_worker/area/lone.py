"""Finds trees that the list lacks, but only where the laser scan shows them clearly.

Seen from above, crowns form hills. Such a hill is a tree if it stands free of houses and of every listed
tree, if a deep valley lies around it, and if it has the shape of a single tree. The branches of one wide
crown have no deep valleys between them. In doubt there is no tree."""

import numpy as np

from wellspace_worker.area.crowns import CELL_M, GROUND_CELLS, Leaves, size
from wellspace_worker.area.grids import around, highest
from wellspace_worker.scene import Floats, Ints, Mask

BELL = np.exp(-0.5 * (np.arange(-6, 7) / 2) ** 2)
BELL /= BELL.sum()
"""Weights of the surroundings, over 3 m to each side. They even out single branches."""
NEIGHBOURS = np.array([(i, j) for i in (-1, 0, 1) for j in (-1, 0, 1)])
VALLEY = 0.6
"""The way to the next hill has to lead down at least to this part of the height."""
ROUND = 0.3
"""Spread of the leaves across and along, squared. A hedge is long and narrow."""
NARROWEST, WIDEST = 0.3, 1.0
"""Width of a tree, as a part of its height. Lamps are narrower, and bushes wider."""
SURELY_WIDE_M, SURELY_HIGH_M = 3.0, 6.0
"""What is both narrower and lower may just as well be a shrub."""


def lone_trees(leaves: Leaves, taken: Mask) -> Floats:
    """Rows like those of the listed trees. `taken` are the cells of the listed ones."""
    hills = _smooth(np.nan_to_num(highest(leaves.cells, leaves.heights, np.array(taken.shape))))
    top = _tops(hills)
    clear = _stands_out(hills, top) & _stands_free(taken | leaves.houses, leaves.cells, top)
    of_leaf = top[*leaves.cells.T]
    found = []
    for number in np.flatnonzero(clear):
        mine = of_leaf == number
        cells = np.unique(leaves.cells[mine], axis=0)
        measures = size(len(cells), leaves.heights[mine])
        if measures and _looks_like_a_tree(cells, *measures):
            place = leaves.corner + (cells.mean(axis=0) + 0.5) * CELL_M
            found.append([*place, leaves.ground[*(cells // GROUND_CELLS).T].min(), *measures])
    return np.array(found).reshape(-1, 5)


def _looks_like_a_tree(cells: Ints, width: float, height: float) -> bool:
    across, along = np.linalg.eigvalsh(np.cov(cells.T))
    slim = NARROWEST <= width / height <= WIDEST
    return bool(slim and across >= ROUND * along and (width >= SURELY_WIDE_M or height >= SURELY_HIGH_M))


def _smooth(heights: Floats) -> Floats:
    for axis in (0, 1):
        heights = np.apply_along_axis(np.convolve, axis, heights, BELL, "same")
    return heights


def _tops(hills: Floats) -> Ints:
    """For every cell the number of the cell on top of its hill: one always walks to the highest neighbour.

    Among equally high neighbours the first one counts, so nobody walks in circles."""
    steps = NEIGHBOURS[np.nanargmax(around(hills, NEIGHBOURS), axis=0)]
    to = (np.arange(hills.size).reshape(hills.shape) + steps @ [hills.shape[1], 1]).ravel()
    while (to[to] != to).any():
        to = to[to]
    return np.asarray(to.reshape(hills.shape))


def _stands_out(hills: Floats, top: Ints) -> Mask:
    """For every number of a hill whether all ways to other hills lead through a deep valley."""
    beyond = around(top.astype(float), NEIGHBOURS) != top
    ways = np.where(beyond, np.minimum(np.nan_to_num(around(hills, NEIGHBOURS)), hills), 0).max(axis=0)
    highest_way = np.zeros(hills.size)
    np.maximum.at(highest_way, top.ravel(), ways.ravel())
    return np.asarray(highest_way <= VALLEY * hills.ravel())


def _stands_free(others: Mask, cells: Ints, top: Ints) -> Mask:
    """For every number of a hill whether none of its leaves touches a house or another tree."""
    beside = np.nan_to_num(around(others.astype(float), NEIGHBOURS)).any(axis=0)[*cells.T]
    free = np.zeros(top.size, bool)
    free[top[*cells.T]] = True
    free[top[*cells[beside].T]] = False
    return free
