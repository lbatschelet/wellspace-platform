"""The file from which the server computes shade. Its form is described in contracts/place.schema.json."""

import zlib
from dataclasses import dataclass
from typing import Any

import numpy as np

from wellspace_worker.scene import Floats

FILE = "shade.bin"
STEPS_PER_METRE = 10
NO_LEAF = 65535


@dataclass(frozen=True)
class ShadeMap:
    """Three grids in Swiss heights, as rows from the south. Where nothing grows, leaves have no number."""

    west: float
    south: float
    cell: float
    solid: Floats
    lowest_leaf: Floats
    highest_leaf: Floats
    scanned: str

    def entry(self) -> dict[str, Any]:
        """What place.json says about the file."""
        rows, columns = self.solid.shape
        return {
            "file": FILE,
            "west": self.west,
            "south": self.south,
            "columns": columns,
            "rows": rows,
            "cell": self.cell,
            "lowest": self._lowest(),
            "scanned": self.scanned,
        }

    def packed(self) -> bytes:
        steps = (
            np.stack([self.solid, self.lowest_leaf, self.highest_leaf]) - self._lowest()
        ) * STEPS_PER_METRE
        return zlib.compress(np.where(np.isnan(steps), NO_LEAF, steps.round()).astype("<u2").tobytes())

    def _lowest(self) -> float:
        """Of everything, as leaves stand above the ground."""
        return float(np.floor(self.solid.min()))
