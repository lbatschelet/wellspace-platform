"""The rectangle that is cut out: the boundary and a little around it, to recognise the surroundings."""

from dataclasses import dataclass

import numpy as np

from wellspace_worker.scene import Floats, Mask

MARGIN_M = 40.0
CORNERS = 4


@dataclass(frozen=True)
class Window:
    west: float
    south: float
    east: float
    north: float

    @classmethod
    def around(cls, boundary: Floats) -> "Window":
        low, high = np.floor(boundary.min(axis=0) - MARGIN_M), np.ceil(boundary.max(axis=0) + MARGIN_M)
        return cls(float(low[0]), float(low[1]), float(high[0]), float(high[1]))

    @property
    def inner(self) -> "Window":
        """Without the margin."""
        return self.wider(-MARGIN_M)

    def wider(self, by: float) -> "Window":
        """On all four sides."""
        return Window(self.west - by, self.south - by, self.east + by, self.north + by)

    @property
    def corners(self) -> Floats:
        return np.array(
            [
                [self.west, self.south],
                [self.east, self.south],
                [self.east, self.north],
                [self.west, self.north],
            ]
        )

    @property
    def middle(self) -> Floats:
        return np.array([(self.west + self.east) / 2, (self.south + self.north) / 2])

    def holds(self, points: Floats) -> Mask:
        e, n = points[:, 0], points[:, 1]
        return np.asarray((e >= self.west) & (e <= self.east) & (n >= self.south) & (n <= self.north))

    def meets(self, low: Floats, high: Floats) -> bool:
        """Whether a box with these corners has anything in common with the window."""
        return bool(
            low[0] <= self.east and high[0] >= self.west and low[1] <= self.north and high[1] >= self.south
        )
