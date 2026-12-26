"""Writes a scene as a finished place: a coarse view first, then the detail in square pieces."""

import json
import math
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from wellspace_worker import contracts
from wellspace_worker.glb_write import write_glb
from wellspace_worker.problems import Refused
from wellspace_worker.scene import Floats, Part, Scene, merge
from wellspace_worker.shade_map import FILE, ShadeMap
from wellspace_worker.simplify import simplify, weld, without_needless_normals

__all__ = ["Description", "Written", "write_place"]

FIRST_VIEW_LIMIT = 3_000_000
WARN_TOTAL = 10_000_000
REFUSE_TOTAL = 30_000_000

FINE_ERROR_M = 0.02
"""Together with rounding to a grid this stays well below the 10 cm we promise for a tap."""
COARSE_ERROR_M = 0.6
FIRST_TRIANGLES = 90_000
FIRST_PICTURE = 1024
PIECE_PICTURE = 1024
PIECE_TRIANGLES = 50_000
PHOTO_PIECE_M = 150
MOST_PIECES_PER_SIDE = 8

PIXELS_PER_ERROR = 16
"""The viewer loads detail once an error covers this many pixels, so one dot of a picture counts 16-fold."""


@dataclass(frozen=True)
class Description:
    """Everything about a place that is not geometry. `origin` is where the scene's zero lies."""

    origin: Floats
    boundary: Sequence[tuple[float, float]]
    credits: Sequence[dict[str, str]]
    floors: Sequence[dict[str, Any]] = field(default_factory=list)
    shade_map: ShadeMap | None = None


@dataclass(frozen=True)
class Written:
    place: dict[str, Any]
    triangles: int
    dimensions: list[float]
    warnings: list[dict[str, str]]


def write_place(scene: Scene, description: Description, folder: Path) -> Written:
    folder.mkdir(parents=True, exist_ok=True)
    joined = merge(without_needless_normals(part) for part in scene.parts)
    simple = [simplify(weld(part), FINE_ERROR_M) for part in joined]
    fine = Scene([part for part in simple if len(part.faces)], scene.copies)
    pieces = list(_pieces(fine))
    contents = {f"piece-{column}-{row}.glb": piece for (column, row), piece in pieces}
    written = {
        name: write_glb(_with_small_pictures(piece, PIECE_PICTURE)) for name, piece in contents.items()
    }
    first, first_error = _first_view(fine, list(written.values()))
    tileset = _tileset(fine, contents if first is not None else {}, first_error, list(written))
    files = {**written, "tileset.json": _encode(tileset)}
    if first is not None:
        files["first.glb"] = first
    for name, data in files.items():
        (folder / name).write_bytes(data)

    shown_first = files["first.glb"] if first is not None else next(iter(written.values()))
    size = {
        "first_view_bytes": len(files["tileset.json"]) + len(shown_first),
        "total_bytes": sum(len(data) for data in files.values()),
    }
    warnings = _judge(size["total_bytes"])
    place = _place(fine, description, size)
    contracts.check("place", place)
    if description.shade_map:
        (folder / FILE).write_bytes(description.shade_map.packed())
    (folder / "place.json").write_bytes(_encode(place))
    low, high = fine.box()
    return Written(place, fine.triangles(), (high - low).round(2).tolist(), warnings)


def _judge(total: int) -> list[dict[str, str]]:
    megabytes = total / 1e6
    if total > REFUSE_TOTAL:
        raise Refused(
            "place_too_large",
            f"Even after we reduced it, the place is {megabytes:.0f} MB. At most {REFUSE_TOTAL / 1e6:.0f} MB "
            "is possible. Remove details nobody needs, such as furniture or screws, or use a smaller area.",
        )
    if total <= WARN_TOTAL:
        return []
    message = (
        f"The place is {megabytes:.0f} MB. That is slow on mobile data. "
        f"Below {WARN_TOTAL / 1e6:.0f} MB works better: remove details that nobody needs."
    )
    return [{"code": "place_is_heavy", "message": message}]


def _encode(document: object) -> bytes:
    return json.dumps(document, separators=(",", ":"), sort_keys=True, ensure_ascii=False).encode()


# Pieces


def _pieces(scene: Scene) -> Iterator[tuple[tuple[int, int], Scene]]:
    low, high = scene.box()
    side = max(float((high - low)[:2].max()), 1e-3)
    count = _pieces_per_side(scene, side)

    def cell(points: Floats) -> Any:
        columns = np.clip((points[:, :2] - low[:2]) / side * count, 0, count - 1).astype(int)
        return columns[:, 0] * count + columns[:, 1]

    part_cells = [cell(part.positions[part.faces].mean(axis=1)) for part in scene.parts]
    copy_cells = [cell(copies.places) for copies in scene.copies]
    for number in range(count * count):
        parts = [
            part.only(part.faces[cells == number])
            for part, cells in zip(scene.parts, part_cells, strict=True)
            if (cells == number).any()
        ]
        copies = [
            replace(group, places=group.places[cells == number])
            for group, cells in zip(scene.copies, copy_cells, strict=True)
            if (cells == number).any()
        ]
        if parts or copies:
            yield divmod(number, count), Scene(parts, copies)


def _pieces_per_side(scene: Scene, side: float) -> int:
    by_triangles = math.sqrt(scene.triangles() / PIECE_TRIANGLES)
    has_photo = any(not part.material.lit for part in scene.parts)
    by_photo = side / PHOTO_PIECE_M if has_photo else 0
    return min(max(math.ceil(max(by_triangles, by_photo)), 1), MOST_PIECES_PER_SIDE)


# The coarse view


def _first_view(fine: Scene, pieces: list[bytes]) -> tuple[bytes | None, float]:
    """The coarse view and its error in metres. None if a single piece is small enough to come first."""
    if len(pieces) == 1 and len(pieces[0]) < FIRST_VIEW_LIMIT / 2:
        return None, 0.0
    error, triangles, picture = COARSE_ERROR_M, FIRST_TRIANGLES, FIRST_PICTURE
    while True:
        coarse = _coarse(fine, error, triangles)
        data = write_glb(_with_small_pictures(coarse, picture))
        if len(data) < FIRST_VIEW_LIMIT * 0.95:
            return data, max(error, _dot_size(fine, picture))
        error, triangles, picture = error * 2, triangles // 2, max(picture // 2, 64)


def _coarse(scene: Scene, error: float, triangles: int) -> Scene:
    """Flat shading: corners then need no direction, so more of them can be left out."""
    flat = [weld(replace(part, normals=None)) for part in scene.parts]
    total = max(sum(len(part.faces) for part in flat), 1)
    parts = [
        simplify(part, error, min(triangles * len(part.faces) // total, len(part.faces)), keep_edges=False)
        for part in flat
    ]
    copies = [replace(group, shape=group.from_afar or group.shape) for group in scene.copies]
    return Scene(merge(part for part in parts if len(part.faces)), copies)


def _dot_size(scene: Scene, picture: int) -> float:
    """How many metres one dot of the photograph covers."""
    if all(part.material.lit for part in scene.parts):
        return 0.0
    low, high = scene.box()
    return float((high - low)[:2].max()) / picture


# Pictures


def _with_small_pictures(scene: Scene, longest: int) -> Scene:
    done: dict[int, Image.Image] = {}

    def small(part: Part) -> Part:
        picture = part.material.texture
        if picture is None or part.uvs is None:
            return part
        if not part.material.lit:
            return _cropped(part, picture, part.uvs, longest)
        shrunk = done.setdefault(id(picture), _shrunk(picture, longest))
        return replace(part, material=replace(part.material, texture=shrunk))

    return Scene([small(part) for part in scene.parts], scene.copies)


def _shrunk(picture: Image.Image, longest: int) -> Image.Image:
    factor = longest / max(picture.size)
    if factor >= 1:
        return picture
    width, height = (max(round(side * factor), 1) for side in picture.size)
    return picture.resize((width, height), Image.Resampling.LANCZOS)


def _cropped(part: Part, picture: Image.Image, uvs: Floats, longest: int) -> Part:
    """Keeps only the piece of a photograph that these triangles show."""
    size = np.array(picture.size)
    low = np.maximum(np.floor(uvs.min(axis=0) * size), 0)
    high = np.minimum(np.ceil(uvs.max(axis=0) * size), size)
    piece = _shrunk(picture.crop((low[0], low[1], high[0], high[1])), longest)
    return replace(
        part,
        uvs=(uvs * size - low) / (high - low),
        material=replace(part.material, texture=piece),
    )


# Descriptions


def _box(scene: Scene) -> dict[str, list[float]]:
    low, high = scene.box()
    middle, half = (low + high) / 2, np.maximum((high - low) / 2, 0.01)
    return {"box": [*middle.round(3).tolist(), half[0], 0, 0, 0, half[1], 0, 0, 0, half[2]]}


def _tileset(scene: Scene, pieces: dict[str, Scene], error: float, names: list[str]) -> dict[str, Any]:
    root: dict[str, Any] = {"boundingVolume": _box(scene), "refine": "REPLACE"}
    if pieces:
        root |= {
            "geometricError": round(error * PIXELS_PER_ERROR, 3),
            "content": {"uri": "first.glb"},
            "children": [
                {"boundingVolume": _box(piece), "geometricError": 0, "content": {"uri": name}}
                for name, piece in pieces.items()
            ],
        }
    else:
        root |= {"geometricError": 0, "content": {"uri": names[0]}}
    top = max(float(np.ptp(np.array(scene.box()), axis=0).max()), 1.0) * PIXELS_PER_ERROR
    return {"asset": {"version": "1.1"}, "geometricError": round(top, 3), "root": root}


def _place(scene: Scene, description: Description, size: dict[str, int]) -> dict[str, Any]:
    def position(point: Floats) -> dict[str, float]:
        e, n, h = (description.origin + point).round(3).tolist()
        return {"e": e, "n": n, "h": h}

    low, high = scene.box()
    ring = np.array(description.boundary)
    middle = (ring.min(axis=0) + ring.max(axis=0)) / 2 - description.origin[:2]
    reach = float(np.ptp(ring, axis=0).max())
    target = np.array([*middle, _ground(scene, middle)])
    return {
        "format": 1,
        "origin": position(np.zeros(3)),
        "boundary": ring.round(3).tolist(),
        "extent": {"min": position(low), "max": position(high)},
        "tileset": "tileset.json",
        "credits": list(description.credits),
        "start_view": {"target": position(target), "distance": round(max(reach * 1.3, 5), 1), "bearing": 0},
        "floors": list(description.floors),
        "size": size,
        **({"shade_map": description.shade_map.entry()} if description.shade_map else {}),
    }


def _ground(scene: Scene, middle: Floats) -> float:
    """About the height of the ground there: low down among everything nearby."""
    points = np.concatenate([part.positions for part in scene.parts])
    distance = np.hypot(*(points[:, :2] - middle).T)
    return float(np.quantile(points[distance <= np.quantile(distance, 0.1), 2], 0.1))
