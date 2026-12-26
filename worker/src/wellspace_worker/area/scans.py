"""Points measured by laser from an aeroplane.

They come from a catalogue of tiles as swisstopo offers it (STAC and COPC). Tiles are large, so of each we
read only the pieces that the window touches."""

import io
import json
import math
import re
from dataclasses import dataclass
from typing import Any

import numpy as np
from laspy import Bounds, CopcReader

from wellspace_worker.area import swiss
from wellspace_worker.area.fetch import Fetcher
from wellspace_worker.area.tiles3d import changed
from wellspace_worker.area.window import Window
from wellspace_worker.problems import Failed
from wellspace_worker.scene import Floats

GROUND, PLANTS = 2, 3
"""Kinds of points, numbered as in every laser scan (LAS)."""
KILOMETRE = 1000
TILE = re.compile(r"_(\d{4})-(\d{4})$")
"""An item is named after the kilometres of its south-west corner."""


@dataclass(frozen=True)
class Scan:
    """East, north and height of every point, and what it hit."""

    positions: Floats
    kinds: Floats
    date: str


def read_scan(fetcher: Fetcher, address: str, spacing: float, window: Window) -> Scan | None:
    """None where the source has no scan of the whole window in a form that can be read in pieces."""
    tiles = _newest(_items(fetcher, address, window))
    wanted = {
        (e, n)
        for e in range(math.floor(window.west / KILOMETRE), math.ceil(window.east / KILOMETRE))
        for n in range(math.floor(window.south / KILOMETRE), math.ceil(window.north / KILOMETRE))
    }
    if not wanted <= tiles.keys():
        return None
    points = [_points(fetcher, tiles[tile][1], spacing, window) for tile in sorted(wanted)]
    found = np.concatenate(points)
    return Scan(found[:, :3], found[:, 3], max(tiles[tile][0] for tile in wanted))


def _items(fetcher: Fetcher, address: str, window: Window) -> list[dict[str, Any]]:
    degrees = swiss.to_degrees(window.corners)
    box = ",".join(f"{value:.6f}" for value in (*degrees.min(axis=0), *degrees.max(axis=0)))
    try:
        return list(json.loads(fetcher.get(f"{address}?bbox={box}&limit=100"))["features"])
    except (KeyError, TypeError, ValueError) as error:
        raise changed("its list of laser scans looks different") from error


def _newest(items: list[dict[str, Any]]) -> dict[tuple[int, int], tuple[str, str]]:
    """Year and address of the newest scan of each tile. Older ones often exist only as one packed file."""
    newest: dict[tuple[int, int], tuple[str, str]] = {}
    try:
        for item in items:
            corner = TILE.search(item["id"])
            files = [file["href"] for file in item["assets"].values() if file["href"].endswith(".copc.laz")]
            if corner and files:
                tile, year = (int(corner[1]), int(corner[2])), item["properties"]["datetime"][:4]
                newest[tile] = max(newest.get(tile, ("", "")), (year, files[0]))
    except (AttributeError, KeyError, TypeError) as error:
        raise changed("its list of laser scans looks different") from error
    return newest


def _points(fetcher: Fetcher, url: str, spacing: float, window: Window) -> Floats:
    file = io.BufferedReader(_Remote(fetcher, url))
    bounds = Bounds(np.array([window.west, window.south]), np.array([window.east, window.north]))
    try:
        found = CopcReader(file).query(bounds, resolution=spacing)
        return np.column_stack([found.x, found.y, found.z, found.classification])
    except Failed:
        raise
    except Exception as error:
        raise changed("a laser scan cannot be read") from error


class _Remote(io.RawIOBase):
    """A file on a server, of which only the wanted bytes are fetched."""

    def __init__(self, fetcher: Fetcher, url: str) -> None:
        self.fetcher, self.url, self.place = fetcher, url, 0

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        self.place = offset + (self.place if whence == io.SEEK_CUR else 0)
        return self.place

    def tell(self) -> int:
        return self.place

    def readinto(self, buffer: Any) -> int:
        data = self.fetcher.get(self.url, Range=f"bytes={self.place}-{self.place + len(buffer) - 1}")
        if len(data) > len(buffer):
            raise changed("it no longer sends parts of a file")
        buffer[: len(data)] = data
        self.place += len(data)
        return len(data)
