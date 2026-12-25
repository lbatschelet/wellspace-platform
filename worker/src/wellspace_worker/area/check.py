"""Compares what an import delivers with points measured in the official survey map."""

from dataclasses import dataclass

import httpx
import numpy as np

from wellspace_worker.area.fetch import Fetcher
from wellspace_worker.area.importer import READERS, Collected
from wellspace_worker.area.sheets import KnownPoint, Sheet
from wellspace_worker.area.window import Window
from wellspace_worker.scene import Floats

AROUND_M = 3.0


@dataclass(frozen=True)
class Checked:
    point: KnownPoint
    distance_m: float

    @property
    def fits(self) -> bool:
        return self.distance_m <= self.point.tolerance_m


def check_known_points(sheet: Sheet, transport: httpx.BaseTransport | None = None) -> list[Checked]:
    with Fetcher({layer.host for layer in sheet.layers}, transport) as fetcher:
        return [Checked(point, _distance(fetcher, sheet, point)) for point in sheet.known_points]


def _distance(fetcher: Fetcher, sheet: Sheet, point: KnownPoint) -> float:
    layer = next(layer for layer in sheet.layers if layer.name == point.layer)
    e, n, _ = point.position
    collected = Collected(
        Window(e - AROUND_M, n - AROUND_M, e + AROUND_M, n + AROUND_M), keep_partly_inside=True
    )
    READERS[layer.reader](fetcher, layer, collected)
    parts = [*collected.buildings, *([collected.ground] if collected.ground else [])]
    return min(
        (to_surface(np.array(point.position), p.positions[p.faces]) for p in parts), default=float("inf")
    )


def to_surface(point: Floats, triangles: Floats) -> float:
    """The shortest way from a point to any of the triangles."""
    corners = triangles - point
    a, b, c = corners[:, 0], corners[:, 1], corners[:, 2]
    edges = np.concatenate([_to_segment(a, b), _to_segment(b, c), _to_segment(c, a)])
    across = np.cross(b - a, c - a)
    size = np.einsum("ij,ij->i", across, across)
    flat = size > 0
    a, b, c, across, size = a[flat], b[flat], c[flat], across[flat], size[flat]
    # The foot of the perpendicular lies inside if it is on the same side of all three edges.
    foot = across * (np.einsum("ij,ij->i", a, across) / size)[:, None]
    sides = [np.einsum("ij,ij->i", np.cross(q - p, foot - p), across) for p, q in ((a, b), (b, c), (c, a))]
    inside = np.all([side >= 0 for side in sides], axis=0)
    return float(min(edges.min(), np.linalg.norm(foot[inside], axis=1).min(initial=np.inf)))


def _to_segment(a: Floats, b: Floats) -> Floats:
    """From zero to the line between each a and b."""
    along = b - a
    length = np.einsum("ij,ij->i", along, along)
    share = np.divide(-np.einsum("ij,ij->i", a, along), length, out=np.zeros_like(length), where=length > 0)
    return np.asarray(np.linalg.norm(a + along * np.clip(share, 0, 1)[:, None], axis=1))
