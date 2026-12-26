"""How high houses and crowns stand, so that shade can be computed for any moment later."""

import numpy as np

from wellspace_worker.area.crowns import HIGHEST_LEAF_M, LOWEST_LEAF_M
from wellspace_worker.area.grids import filled, highest, lowest
from wellspace_worker.area.scans import GROUND, PLANTS, Scan
from wellspace_worker.area.window import Window
from wellspace_worker.scene import Floats, Mask
from wellspace_worker.shade_map import ShadeMap

HOUSE, BRIDGE = 6, 17
CELL_M = 0.5
REACH_M = 100.0
"""So far around the window houses count. With the sun 10 degrees high, 17 m throw a shadow of that length."""


def shade_map(scan: Scan, window: Window) -> ShadeMap | None:
    """None where the laser hit no ground at all, as on a lake."""
    is_ground = scan.kinds == GROUND
    if not is_ground.any():
        return None
    corner = np.array([window.west, window.south])
    size = np.ceil((np.array([window.east, window.north]) - corner) / CELL_M).astype(int)
    cells = np.minimum(((scan.positions[:, :2] - corner) / CELL_M).astype(int), size - 1)
    heights = scan.positions[:, 2]

    def layer(kinds: Mask) -> Floats:
        return highest(cells[kinds], heights[kinds], size)

    ground = filled(lowest(cells[is_ground], heights[is_ground], size))
    solid = filled(layer(is_ground | (scan.kinds == HOUSE) | (scan.kinds == BRIDGE)))
    above = heights - ground[*cells.T]
    leaves = (scan.kinds == PLANTS) & (above >= LOWEST_LEAF_M) & (above <= HIGHEST_LEAF_M)
    return ShadeMap(
        west=window.west,
        south=window.south,
        cell=CELL_M,
        solid=solid.T,
        lowest_leaf=lowest(cells[leaves], heights[leaves], size).T,
        highest_leaf=layer(leaves).T,
        scanned=scan.date,
    )
