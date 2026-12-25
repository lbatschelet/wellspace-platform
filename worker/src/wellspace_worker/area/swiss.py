"""Between the coordinates map services use and Swiss ones: LV95 with heights in LN02."""

from functools import cache

import numpy as np
from pyproj import Transformer

from wellspace_worker.scene import Floats

GLOBE, DEGREES, LV95 = "EPSG:4978", "EPSG:4979", "EPSG:2056"


@cache
def _transformer(source: str, target: str) -> Transformer:
    return Transformer.from_crs(source, target, always_xy=True)


def from_globe(points: Floats) -> Floats:
    """From metres measured from the centre of the earth.

    swisstopo's 3D services write the LN02 height where the format expects a height above the ellipsoid.
    So the height is taken over as it is: correcting it would put everything 47 m too high in Zurich.
    The known points on the source's sheet guard this.
    """
    return from_degrees(np.column_stack(_transformer(GLOBE, DEGREES).transform(*points.T)))


def from_degrees(points: Floats) -> Floats:
    """From longitude, latitude and LN02 height."""
    e, n = _transformer(DEGREES, LV95).transform(points[:, 0], points[:, 1])
    return np.column_stack([e, n, points[:, 2]])


def to_degrees(points: Floats) -> Floats:
    """From east and north to longitude and latitude."""
    return np.column_stack(_transformer(LV95, DEGREES).transform(points[:, 0], points[:, 1]))


def to_globe(points: Floats) -> Floats:
    """The way back of `from_globe`."""
    degrees = to_degrees(points)
    return np.column_stack(_transformer(DEGREES, GLOBE).transform(degrees[:, 0], degrees[:, 1], points[:, 2]))
