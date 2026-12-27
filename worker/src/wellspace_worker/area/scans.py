"""Points measured by laser from an aeroplane.

They come from a catalogue of tiles as swisstopo offers it (STAC). Many tiles can be read in pieces (COPC): of
those we fetch only what the window touches. Others are one packed file (LAS in a ZIP) of about 130 MB.
It passes through once, and only the points of the window stay in memory."""

import io
import json
import math
import re
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import laspy
import numpy as np
from laspy import Bounds, CopcReader

from wellspace_worker.area import swiss
from wellspace_worker.area.fetch import Fetcher
from wellspace_worker.area.tiles3d import changed
from wellspace_worker.area.window import Window
from wellspace_worker.problems import Failed
from wellspace_worker.scene import Floats

GROUND, PLANTS, HOUSE = 2, 3, 6
"""Kinds of points, numbered as in every laser scan (LAS)."""
KILOMETRE = 1000
IN_PIECES, PACKED = ".copc.laz", ".las.zip"
AT_A_TIME = 8 * 2**20
"""Bytes of a packed file."""
POINTS_AT_A_TIME = 1_000_000
TILE = re.compile(r"_(\d{4})-(\d{4})$")
"""An item is named after the kilometres of its south-west corner."""


@dataclass(frozen=True)
class Scan:
    """East, north and height of every point, and what it hit."""

    positions: Floats
    kinds: Floats
    date: str


def read_scan(fetcher: Fetcher, address: str, spacing: float, window: Window) -> Scan | None:
    """None where the source has no scan of the whole window."""
    tiles = _newest(_items(fetcher, address, window))
    wanted = {
        (e, n)
        for e in range(math.floor(window.west / KILOMETRE), math.ceil(window.east / KILOMETRE))
        for n in range(math.floor(window.south / KILOMETRE), math.ceil(window.north / KILOMETRE))
    }
    if not wanted <= tiles.keys():
        return None
    points = [_points(fetcher, tiles[tile][-1], spacing, window) for tile in sorted(wanted)]
    found = np.concatenate(points)
    return Scan(found[:, :3], found[:, 3], max(tiles[tile][0] for tile in wanted))


def _items(fetcher: Fetcher, address: str, window: Window) -> list[dict[str, Any]]:
    degrees = swiss.to_degrees(window.corners)
    box = ",".join(f"{value:.6f}" for value in (*degrees.min(axis=0), *degrees.max(axis=0)))
    try:
        return list(json.loads(fetcher.get(f"{address}?bbox={box}&limit=100"))["features"])
    except (KeyError, TypeError, ValueError) as error:
        raise changed("its list of laser scans looks different") from error


def _newest(items: list[dict[str, Any]]) -> dict[tuple[int, int], tuple[str, bool, str]]:
    """Year and address of the newest scan of each tile. Between them stands if it can be read in pieces:
    such a file wins over a packed one of the same year."""
    newest: dict[tuple[int, int], tuple[str, bool, str]] = {}
    try:
        for item in items:
            corner = TILE.search(item["id"])
            for url in [file["href"] for file in item["assets"].values()]:
                if corner and url.endswith((IN_PIECES, PACKED)):
                    tile, year = (int(corner[1]), int(corner[2])), item["properties"]["datetime"][:4]
                    file = (year, url.endswith(IN_PIECES), url)
                    newest[tile] = max(newest.get(tile, file), file)
    except (AttributeError, KeyError, TypeError) as error:
        raise changed("its list of laser scans looks different") from error
    return newest


def _points(fetcher: Fetcher, url: str, spacing: float, window: Window) -> Floats:
    try:
        if url.endswith(IN_PIECES):
            bounds = Bounds(np.array([window.west, window.south]), np.array([window.east, window.north]))
            file = io.BufferedReader(_Remote(fetcher, url))
            return _table(CopcReader(file).query(bounds, resolution=spacing))
        parts = [part[window.holds(part)] for part in _unpacked(_RemoteWhole(fetcher, url))]
        return np.concatenate(parts)
    except Failed:
        raise
    except Exception as error:
        raise changed("a laser scan cannot be read") from error


def _unpacked(file: "_RemoteWhole") -> Iterator[Floats]:
    """All points one after the other: there is no coarser choice of them."""
    with zipfile.ZipFile(io.BufferedReader(file, AT_A_TIME)) as archive:
        content = archive.open(archive.namelist()[0])
        with content, laspy.open(content) as scan:
            yield from map(_table, scan.chunk_iterator(POINTS_AT_A_TIME))


def _table(points: laspy.ScaleAwarePointRecord) -> Floats:
    return np.column_stack([points.x, points.y, points.z, points.classification])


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


class _RemoteWhole(_Remote):
    """Knows where it ends: the list of what a ZIP file contains is its last part."""

    def __init__(self, fetcher: Fetcher, url: str) -> None:
        super().__init__(fetcher, url)
        self.size = fetcher.size(url)

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        return super().seek(offset + self.size) if whence == io.SEEK_END else super().seek(offset, whence)

    def readinto(self, buffer: Any) -> int:
        return super().readinto(buffer) if self.place < self.size else 0
