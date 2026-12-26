"""Heights in the cells of a grid."""

import numpy as np

from wellspace_worker.scene import Floats, Ints

SIDES = np.array([(0, 1), (0, -1), (1, 0), (-1, 0)])


def filled(heights: Floats) -> Floats:
    """Cells without a number get one from their neighbours, from the edges of each gap to its middle."""
    while (missing := np.isnan(heights)).any():
        sides = around(heights, SIDES)
        known = np.isfinite(sides)
        reached = missing & known.any(axis=0)
        heights = heights.copy()
        heights[reached] = np.where(known, sides, 0).sum(axis=0)[reached] / known.sum(axis=0)[reached]
    return heights


def around(values: Floats, steps: Ints) -> Floats:
    """The values of the neighbours in these directions, stacked. Beyond the edge there is no number."""
    rows, columns = values.shape
    padded = np.full((rows + 2, columns + 2), np.nan)
    padded[1:-1, 1:-1] = values
    return np.stack([padded[1 + i :, 1 + j :][:rows, :columns] for i, j in steps])


def lowest(cells: Ints, values: Floats, size: Ints) -> Floats:
    """The lowest of the values in each cell, and no number where there are none."""
    found = np.full(size, np.inf)
    np.minimum.at(found, tuple(cells.T), values)
    return np.where(np.isinf(found), np.nan, found)


def highest(cells: Ints, values: Floats, size: Ints) -> Floats:
    return -lowest(cells, -values, size)
