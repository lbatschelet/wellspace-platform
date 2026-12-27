"""Small laser scans, written the way swisstopo does: as COPC, a LAZ file that can be read in pieces, or as
LAS in a ZIP file."""

import io
import json
import struct
import zipfile
from collections.abc import Callable

import httpx
import laspy
import lazrs
import numpy as np

from wellspace_worker.scene import Floats

CATALOGUE = "https://data.geo.admin.ch/api/stac/v0.9/collections/ch.swisstopo.swisssurface3d/items"
FILES = "https://data.geo.admin.ch/ch.swisstopo.swisssurface3d"
GROUND, PLANTS, HOUSE = 2, 3, 6
"""Kinds of points."""
SPACING = 8.0
"""Of the coarsest level. Each further one halves it, so half a metre is reached at the fifth."""
SIDE = 1024.0
type Piece = tuple[int, int, int, int]
"""Its level, and its place from the west, the south and the bottom."""


def leading_to(piece: Piece) -> dict[Piece, Floats]:
    """Without points of their own. A reader finds a piece only through the larger ones around it."""
    level, *place = piece
    ups = [(up, *(at >> up for at in place)) for up in range(1, level)]
    return {(level - up, x, y, z): np.zeros((0, 4)) for up, x, y, z in ups}


def copc(south_west: tuple[int, int], pieces: dict[Piece, Floats]) -> bytes:
    """A tile of one kilometre. Rows of points: east, north, height and kind."""
    header = laspy.LasHeader(point_format=6, version="1.4")
    header.scales, header.offsets = np.array([0.01] * 3), np.array([*south_west, 0.0])
    header.are_points_compressed = True
    zipped = lazrs.LazVlr.new_for_compression(6, 0, use_variable_size_chunks=True)
    packed = [_packed(header, zipped, points) for points in pieces.values()]
    header.vlrs.append(laspy.VLR("laszip encoded", 22204, record_data=zipped.record_data()))
    start = len(_begin(header, 0, 0))
    ends = np.cumsum([start, *map(len, packed)]).tolist()
    entries = [
        struct.pack("<iiiiQii", *piece, offset, len(data), len(points))
        for (piece, points), offset, data in zip(pieces.items(), ends[:-1], packed, strict=True)
    ]
    return b"".join([_begin(header, ends[-1], len(entries) * 32), *packed, *entries])


def _packed(header: laspy.LasHeader, zipped: lazrs.LazVlr, points: Floats) -> bytes:
    if not len(points):
        return b""
    scan = laspy.LasData(header)
    scan.x, scan.y, scan.z = points[:, :3].T
    scan.classification = points[:, 3].astype(np.uint8)
    file = io.BytesIO()
    compressor = lazrs.LasZipCompressor(file, zipped)
    compressor.compress_many(np.frombuffer(scan.points.memoryview(), np.uint8))
    compressor.done()
    data = file.getvalue()
    (end,) = struct.unpack_from("<q", data)
    return data[8:end]


def _begin(header: laspy.LasHeader, directory: int, size: int) -> bytes:
    middle = np.array(header.offsets) + SIDE / 2
    facts = struct.pack("<5d2Q2d88x", *middle, SIDE / 2, SPACING, directory, size, 0, 0)
    file, others = io.BytesIO(), header.vlrs
    header.vlrs = [laspy.VLR("copc", 1, record_data=facts), *others]
    header.mins, header.maxs = middle - SIDE / 2, middle + SIDE / 2
    header.write_to(file)
    header.vlrs = others
    return file.getvalue()


def packed(points: Floats) -> bytes:
    """The older form of a tile: everything in one ZIP file."""
    header = laspy.LasHeader(point_format=1, version="1.2")
    header.scales, header.offsets = np.array([0.01] * 3), np.array([2_600_000.0, 1_200_000.0, 0.0])
    scan = laspy.LasData(header)
    scan.x, scan.y, scan.z = points[:, :3].T
    scan.classification = points[:, 3].astype(np.uint8)
    inner, file = io.BytesIO(), io.BytesIO()
    scan.write(inner)
    with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("tile.las", inner.getvalue())
    return file.getvalue()


def item(year: int, tile: str, *endings: str) -> dict[str, object]:
    """An entry of the catalogue. The addresses are the ones swisstopo uses."""
    name = f"swisssurface3d_{year}_{tile}"
    files = {ending: {"href": f"{FILES}/{name}/{name}_2056_5728{ending}"} for ending in endings}
    return {"id": name, "properties": {"datetime": f"{year}-01-01T00:00:00Z"}, "assets": files}


def catalogue(*items: dict[str, object]) -> bytes:
    return json.dumps({"type": "FeatureCollection", "features": items}).encode()


def served(files: dict[str, bytes]) -> Callable[[httpx.Request], httpx.Response]:
    """A server that sends the asked part of a file, by the end of its address before any question mark."""

    def respond(request: httpx.Request) -> httpx.Response:
        name = request.url.path.rsplit("/", 1)[-1]
        if name not in files:
            return httpx.Response(404)
        if request.method == "HEAD":
            return httpx.Response(200, headers={"Content-Length": str(len(files[name]))})
        if "Range" not in request.headers:
            return httpx.Response(200, content=files[name])
        first, last = map(int, request.headers["Range"].removeprefix("bytes=").split("-"))
        if first >= len(files[name]):
            return httpx.Response(416)
        return httpx.Response(206, content=files[name][first : last + 1])

    return respond


def field(size: float = 40, height: float = 400, slope: float = 0.0) -> Floats:
    """Bare ground from the corner (100, 200), with a point every quarter of a metre."""
    x, y = np.meshgrid(*[np.arange(0.125, size, 0.25)] * 2, indexing="ij")
    up = height + slope * x
    return np.column_stack([100 + x.ravel(), 200 + y.ravel(), up.ravel(), np.full(x.size, GROUND)])


def crown(x: float, y: float, width: float, height: float, foot: float = 400) -> Floats:
    """The upper half of a ball, seen from above, with a point every quarter of a metre."""
    steps = np.arange(-width / 2 + 0.125, width / 2, 0.25)
    e, n = (values.ravel() for values in np.meshgrid(steps, steps, indexing="ij"))
    inside = np.hypot(e, n) <= width / 2
    e, n = e[inside], n[inside]
    up = foot + height - width / 2 + np.sqrt((width / 2) ** 2 - e**2 - n**2)
    return np.column_stack([100 + x + e, 200 + y + n, up, np.full(len(e), PLANTS)])
