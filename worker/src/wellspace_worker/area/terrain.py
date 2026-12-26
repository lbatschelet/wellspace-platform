"""The ground, from a service in the "quantized mesh" format, and its cut along straight edges."""

import gzip
import struct
from dataclasses import replace

import numpy as np

from wellspace_worker.area import swiss
from wellspace_worker.area.fetch import Fetcher
from wellspace_worker.area.tiles3d import changed
from wellspace_worker.area.window import Window
from wellspace_worker.scene import Floats, Ints, Material, Part

WORLD_CORNER = np.array([-180.0, -90.0])
HEADER_BYTES = 88
HEIGHTS_AT = 24
FULL = 32767
LARGE_TILE = 65536
MOST_TILES = 1200
BASE_BELOW_M = 6.0
TOUCHING_M = 0.02


def read_terrain(fetcher: Fetcher, address: str, zoom: int, window: Window) -> Part:
    tiles = _tiles(window, zoom)
    if len(tiles) > MOST_TILES:
        raise changed("the ground comes in many more pieces than expected")
    urls = [address.format(z=zoom, x=x, y=y) for x, y in tiles]
    pieces = [terrain_in(data, zoom, x, y) for data, (x, y) in zip(fetcher.get_all(urls), tiles, strict=True)]
    offsets = np.cumsum([0, *(len(positions) for positions, _ in pieces[:-1])])
    faces = [faces + offset for (_, faces), offset in zip(pieces, offsets, strict=True)]
    return Part(np.concatenate([positions for positions, _ in pieces]), np.concatenate(faces))


def _tiles(window: Window, zoom: int) -> list[tuple[int, int]]:
    width = 180 / 2**zoom
    degrees = swiss.to_degrees(window.corners)[:, :2] - WORLD_CORNER
    first = np.floor(degrees.min(axis=0) / width).astype(int)
    last = np.floor(degrees.max(axis=0) / width).astype(int)
    return [(int(x), int(y)) for x in range(first[0], last[0] + 1) for y in range(first[1], last[1] + 1)]


def terrain_in(data: bytes, zoom: int, x: int, y: int) -> tuple[Floats, Ints]:
    try:
        if data[:2] == b"\x1f\x8b":
            data = gzip.decompress(data)
        lowest, highest = struct.unpack_from("<2f", data, HEIGHTS_AT)
        (count,) = struct.unpack_from("<I", data, HEADER_BYTES)
        start = HEADER_BYTES + 4
        steps = np.frombuffer(data, "<u2", count * 3, start).reshape(3, count).astype(np.int64)
        u, v, up = np.cumsum((steps >> 1) ^ -(steps & 1), axis=1) / FULL
        faces = _faces(data, start + count * 6, count)
    except (struct.error, ValueError, OSError) as error:
        raise changed("the ground has a different format") from error
    width = 180 / 2**zoom
    degrees = np.column_stack(
        [-180 + (x + u) * width, -90 + (y + v) * width, lowest + up * (highest - lowest)]
    )
    return swiss.from_degrees(degrees), faces


def _faces(data: bytes, start: int, corners: int) -> Ints:
    kind = "<u4" if corners > LARGE_TILE else "<u2"
    size = int(kind[-1])
    start += -start % size
    (count,) = struct.unpack_from("<I", data, start)
    codes = np.frombuffer(data, kind, count * 3, start + 4).astype(np.int64)
    # Each number says how far back from the highest corner so far; 0 means a new corner.
    highest = np.concatenate([[0], np.cumsum(codes == 0)[:-1]])
    faces = highest - codes
    if len(faces) and (faces.min() < 0 or faces.max() >= corners):
        raise ValueError("A triangle uses a corner that does not exist")
    return np.asarray(faces.reshape(-1, 3))


def cut(part: Part, window: Window) -> Part:
    """The part inside the window, with straight edges."""
    for axis, limit, sign in (
        (0, window.west, 1),
        (0, window.east, -1),
        (1, window.south, 1),
        (1, window.north, -1),
    ):
        part = _cut_along(part, axis, limit, sign)
    return part


def _cut_along(part: Part, axis: int, limit: float, sign: int) -> Part:
    """Keeps what lies on one side of a line. Triangles across the line become one or two smaller ones."""
    distance = (part.positions[:, axis] - limit) * sign
    inside = distance[part.faces] >= 0
    count = inside.sum(axis=1)
    faces = [part.faces[count == 3]]  # noqa: PLR2004 - all three corners
    positions = [part.positions]
    total = len(part.positions)
    for wanted in (1, 2):
        crossing, marks = part.faces[count == wanted], inside[count == wanted]
        if not len(crossing):
            continue
        # Turn each triangle so that the corner that is alone on its side comes first.
        alone = np.argmax(marks == (wanted == 1), axis=1)
        a, b, c = (crossing[np.arange(len(crossing)), (alone + turn) % 3] for turn in range(3))
        first, second = _between(part.positions, distance, a, b), _between(part.positions, distance, a, c)
        ab, ac = total + np.arange(len(a)), total + len(a) + np.arange(len(a))
        positions += [first, second]
        total += 2 * len(a)
        if wanted == 1:
            faces.append(np.column_stack([a, ab, ac]))
        else:
            faces += [np.column_stack([ab, b, c]), np.column_stack([ab, c, ac])]
    return Part(np.concatenate(positions), np.concatenate(faces), part.material).only(np.concatenate(faces))


def _between(positions: Floats, distance: Floats, a: Ints, b: Ints) -> Floats:
    share = distance[a] / (distance[a] - distance[b])
    return np.asarray(positions[a] + (positions[b] - positions[a]) * share[:, None])


def base(ground: Part, window: Window, material: Material) -> Part:
    """Side walls down to one level, so that the area looks like a piece cut out of a landscape model."""
    level = ground.positions[:, 2].min() - BASE_BELOW_M
    walls = []
    for axis, limit in ((0, window.west), (0, window.east), (1, window.south), (1, window.north)):
        on_edge = np.abs(ground.positions[:, axis] - limit) < TOUCHING_M
        for start, end in ((0, 1), (1, 2), (2, 0)):
            edges = ground.faces[:, [start, end]]
            walls.append(edges[on_edge[edges].all(axis=1)])
    edges = np.concatenate(walls)
    top = ground.positions[edges.reshape(-1)]
    bottom = top.copy()
    bottom[:, 2] = level
    a = np.arange(len(edges)) * 2
    b, below = a + 1, len(top)
    faces = np.concatenate([np.column_stack([a, a + below, b]), np.column_stack([b, a + below, b + below])])
    return Part(np.concatenate([top, bottom]), faces, material)


def drape(ground: Part, window: Window, photo: Material) -> Part:
    """Lays a picture of the window over the ground. Pictures start at the top left."""
    share = (ground.positions[:, :2] - [window.west, window.north]) / [
        window.east - window.west,
        window.south - window.north,
    ]
    return replace(ground, uvs=np.clip(share, 0, 1), material=photo)
