"""Buildings and trees from a 3D Tiles service, as swisstopo offers it."""

import json
import struct
from collections.abc import Iterator
from dataclasses import dataclass, replace
from typing import Any
from urllib.parse import urljoin

import numpy as np

from wellspace_worker.area import swiss
from wellspace_worker.area.fetch import Fetcher
from wellspace_worker.area.window import Window
from wellspace_worker.glb_read import FROM_Y_UP, read_glb
from wellspace_worker.problems import Failed, Refused
from wellspace_worker.scene import WHITE, Floats, Material, Part

HEADER = "<4sIIIIII"
HEADER_BYTES = 28
COMPOSITE_HEADER_BYTES = 16
MOST_DIRECTORIES = 400
WIDTH_OF_HEIGHT = 0.62
"""These services say only how high a tree is."""
LOWEST, HIGHEST = -200.0, 5000.0
"""Heights between which anything in Switzerland lies."""


@dataclass(frozen=True)
class Box:
    """The search area as a ball around the window, in both ways a directory describes areas."""

    centre: Floats
    radius: float
    lonlat: Floats

    @classmethod
    def around(cls, window: Window, height: float) -> "Box":
        middle = np.array([[*window.middle, height]])
        half = np.hypot(window.east - window.west, window.north - window.south) / 2
        corners = np.radians(swiss.to_degrees(window.corners))
        return cls(
            swiss.to_globe(middle)[0], float(half), np.array([corners.min(axis=0), corners.max(axis=0)])
        )

    def touches(self, volume: dict[str, Any]) -> bool:
        if "region" in volume:
            west, south, east, north = volume["region"][:4]
            (w, s), (e, n) = self.lonlat
            return bool(west <= e and w <= east and south <= n and s <= north)
        if "box" in volume:
            numbers = np.array(volume["box"])
            axes = numbers[3:].reshape(3, 3)
            lengths = np.linalg.norm(axes, axis=1)
            along = np.abs(axes @ (self.centre - numbers[:3])) / np.maximum(lengths, 1e-9)
            return bool((along <= lengths + self.radius + HIGHEST).all())
        x, y, z, radius = volume["sphere"]
        return bool(np.linalg.norm(self.centre - [x, y, z]) <= radius + self.radius + HIGHEST)


def find_tiles(fetcher: Fetcher, address: str, window: Window) -> list[str]:
    """Walks through the directories, going only where the window is."""
    box = Box.around(window, 0.0)
    found: list[str] = []
    waiting = [address]
    for _ in range(MOST_DIRECTORIES):
        if not waiting:
            return found
        directory = waiting.pop()
        for link in _links(_json(fetcher.get(directory)), box):
            url = urljoin(directory, link)
            (waiting if url.split("?")[0].endswith(".json") else found).append(url)
    raise changed("its list of files is much longer than expected")


def _links(document: dict[str, Any], box: Box) -> Iterator[str]:
    try:
        tiles = [document["root"]]
        while tiles:
            tile = tiles.pop()
            if not box.touches(tile["boundingVolume"]):
                continue
            if "content" in tile:
                yield tile["content"].get("uri") or tile["content"]["url"]
            tiles += tile.get("children", [])
    except (KeyError, TypeError, ValueError) as error:
        raise changed("its list of files looks different") from error


def _json(data: bytes) -> dict[str, Any]:
    try:
        document = json.loads(data)
    except ValueError as error:
        raise changed("its list of files cannot be read") from error
    if not isinstance(document, dict):
        raise changed("its list of files looks different")
    return document


def changed(what: str) -> Failed:
    return Failed(
        "source_changed",
        f"The map source has changed: {what}. We have to adapt Wellspace; "
        "places that are already imported keep working.",
    )


@dataclass(frozen=True)
class _Tile:
    features: dict[str, Any]
    numbers: bytes
    model: bytes


def _inner_tiles(data: bytes) -> list[bytes]:
    """A composite file holds several others; any other file holds itself."""
    if data[:4] != b"cmpt":
        return [data]
    try:
        (count,) = struct.unpack_from("<I", data, 12)
        found, start = [], COMPOSITE_HEADER_BYTES
        for _ in range(count):
            (length,) = struct.unpack_from("<I", data, start + 8)
            if length < COMPOSITE_HEADER_BYTES:
                raise changed("a file has a different format")
            found += _inner_tiles(data[start : start + length])
            start += length
    except (struct.error, RecursionError) as error:
        raise changed("a file has a different format") from error
    return found


def _open(data: bytes, magic: bytes, extra: int = 0) -> _Tile:
    try:
        found, version, _, json_size, binary_size, names, name_numbers = struct.unpack_from(HEADER, data)
        start = HEADER_BYTES + extra
        middle = start + json_size
        end = middle + binary_size
        tile = _Tile(json.loads(data[start:middle]), data[middle:end], data[end + names + name_numbers :])
    except (struct.error, ValueError) as error:
        raise changed("a file has a different format") from error
    if found != magic or version != 1:
        raise changed("a file has a different format")
    return tile


def read_buildings(fetcher: Fetcher, urls: list[str], colors: dict[str, str]) -> list[list[Part]]:
    """All buildings of these files in Swiss coordinates. A building has one part per colour."""
    files = [tile for data in fetcher.get_all(urls) for tile in _inner_tiles(data)]
    return [building for tile in files for building in buildings_in(tile, colors)]


def buildings_in(data: bytes, colors: dict[str, str]) -> list[list[Part]]:
    tile = _open(data, b"b3dm")
    centre = np.array(tile.features.get("RTC_CENTER", (0, 0, 0)))
    buildings: dict[int, list[Part]] = {}
    try:
        meshes = read_glb(tile.model)
    except Refused as error:
        # That advice is for people who upload a model of their own.
        raise changed("the buildings have a different format") from error
    for mesh in meshes:
        # Corners first go to their place on the globe and only then to Swiss coordinates. Directions are
        # left out: walls and roofs are flat, and the globe's axes mean nothing here.
        part = replace(mesh.part.moved(FROM_Y_UP), normals=None)
        part = replace(
            part,
            positions=swiss.from_globe(part.positions + centre),
            material=_painted(part.material, colors),
        )
        numbers = np.zeros(len(part.positions), int) if mesh.batch is None else mesh.batch
        building = numbers[part.faces[:, 0]]
        for number in np.unique(building).tolist():
            buildings.setdefault(number, []).append(part.only(part.faces[building == number]))
    return list(buildings.values())


def _painted(material: Material, colors: dict[str, str]) -> Material:
    """The source's signal red and yellow become the calmer colours on the sheet."""
    color = colors.get(as_hex(material.color), colors.get("other", ""))
    return Material(color=from_hex(color) if color else material.color)


def as_hex(color: tuple[float, ...]) -> str:
    return "#" + "".join(f"{round(value * 255):02x}" for value in color[:3])


def from_hex(text: str) -> tuple[float, float, float, float]:
    """From the way colours are written for screens to amounts of light, as 3D files want them."""
    r, g, b = (_light(int(text[i : i + 2], 16) / 255) for i in (1, 3, 5))
    return (r, g, b, WHITE[3])


def _light(value: float) -> float:
    threshold = 0.04045
    return float(value / 12.92 if value <= threshold else ((value + 0.055) / 1.055) ** 2.4)


def read_trees(fetcher: Fetcher, urls: list[str]) -> Floats:
    """East, north, height of the foot, width and height of every tree, in metres."""
    found = [trees_in(tile) for data in fetcher.get_all(urls) for tile in _inner_tiles(data)]
    return np.concatenate(found) if found else np.zeros((0, 5))


def trees_in(data: bytes) -> Floats:
    tile = _open(data, b"i3dm", extra=4)
    try:
        count = tile.features["INSTANCES_LENGTH"]
        centre = np.array(tile.features.get("RTC_CENTER", (0, 0, 0)))
        points = np.frombuffer(tile.numbers, "<f4", count * 3, tile.features["POSITION"]["byteOffset"])
        sizes = np.frombuffer(tile.numbers, "<f4", count, tile.features["SCALE"]["byteOffset"])
    except (KeyError, TypeError, ValueError) as error:
        raise changed("the trees are described differently") from error
    feet = swiss.from_globe(points.reshape(-1, 3).astype(float) + centre)
    return np.column_stack([feet, sizes * WIDTH_OF_HEIGHT, sizes])
