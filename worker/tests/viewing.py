"""Reads a finished place the way a 3D Tiles viewer does."""

import json
from pathlib import Path
from typing import Any

import numpy as np

from wellspace_worker.glb_read import FROM_Y_UP, read_glb
from wellspace_worker.scene import Floats, Part


def pieces(folder: Path, *, finest: bool = True) -> list[Part]:
    """What is shown up close, or from afar, in Swiss coordinates."""
    root = json.loads((folder / "tileset.json").read_text())["root"]
    tiles = root.get("children", [root]) if finest else [root]
    place = json.loads((folder / "place.json").read_text())
    origin = np.array([place["origin"][key] for key in "enh"])
    shift = np.eye(4)
    shift[:3, 3] = origin
    found = [mesh.part for tile in tiles for mesh in read_glb((folder / tile["content"]["uri"]).read_bytes())]
    return [part.moved(shift @ FROM_Y_UP) for part in found]


def triangles(parts: list[Part]) -> Floats:
    return np.concatenate([part.positions[part.faces] for part in parts])


def tap(parts: list[Part], e: float, n: float) -> Floats:
    """The highest point at this spot: a tap seen from straight above."""
    a, b, c = np.moveaxis(triangles(parts), 1, 0)
    ab, ac, ap = b - a, c - a, np.array([e, n]) - a[:, :2]
    size = ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]
    with np.errstate(divide="ignore", invalid="ignore"):
        u = (ap[:, 0] * ac[:, 1] - ap[:, 1] * ac[:, 0]) / size
        v = (ab[:, 0] * ap[:, 1] - ab[:, 1] * ap[:, 0]) / size
        hit = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        heights = (a[:, 2] + u * ab[:, 2] + v * ac[:, 2])[hit]
    return np.array([e, n, heights.max()])


def document(folder: Path, name: str) -> dict[str, Any]:
    found: dict[str, Any] = json.loads((folder / name).read_text())
    return found


def directions(part: Part) -> dict[tuple[int, ...], float]:
    """How many square metres face each way. Only for shapes with straight sides."""
    a, b, c = np.moveaxis(part.positions[part.faces], 1, 0)
    across = np.cross(b - a, c - a) / 2
    areas = np.linalg.norm(across, axis=1)
    found: dict[tuple[int, ...], float] = {}
    for way, area in zip(np.rint(across / areas[:, None]).astype(int).tolist(), areas.tolist(), strict=True):
        found[tuple(way)] = found.get(tuple(way), 0) + area
    return found
