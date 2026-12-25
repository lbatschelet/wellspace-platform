"""Small models for the tests."""

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from wellspace_worker.glb_write import write_glb
from wellspace_worker.scene import Floats, Material, Part, Scene

JOB_ID = "0b0f3c56-7e0e-4c5c-9d0e-0a5a6c0f2f11"
SPOT = np.array([2_681_350.0, 1_249_430.0, 402.0])
"""Turbinenplatz."""
CUBE_FACES = [
    *([0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4]),
    *([1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]),
]


def block(low: tuple[float, ...], high: tuple[float, ...], material: Material | None = None) -> Part:
    (x0, y0, z0), (x1, y1, z1) = low, high
    corners = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
    positions = np.array([[*c, z0] for c in corners] + [[*c, z1] for c in corners], dtype=float)
    return Part(positions, np.array(CUBE_FACES), material or Material(color=(0.8, 0.3, 0.2, 1)))


def house(material: Material | None = None) -> Scene:
    """20 m to the east, 10 m to the north, 6 m high, with a small tower on its north-east corner."""
    return Scene([block((0, 0, 0), (20, 10, 6), material), block((18, 8, 6), (20, 10, 9))])


def bumpy(count: int, size: float = 100.0) -> Part:
    """A field of about 2 x count x count triangles that cannot be simplified away."""
    x, y = np.meshgrid(np.linspace(0, size, count + 1), np.linspace(0, size, count + 1))
    z = 3 * np.random.default_rng(1).random(x.size)
    a = (np.arange(count)[:, None] * (count + 1) + np.arange(count)).ravel()
    faces = np.concatenate(
        [np.column_stack([a, a + 1, a + count + 2]), np.column_stack([a, a + count + 2, a + count + 1])]
    )
    return Part(np.column_stack([x.ravel(), y.ravel(), z]), faces)


def picture(side: int = 64) -> Image.Image:
    noise = np.random.default_rng(2).integers(0, 255, (side, side, 3), dtype=np.uint8)
    return Image.fromarray(noise)


def turned(point: Floats | list[float], angle: float = 0.0, scale: float = 1.0) -> Floats:
    """Where a point of the model really is: turned around the vertical, scaled, at Turbinenplatz."""
    cos, sin = np.cos(angle), np.sin(angle)
    x, y, z = np.asarray(point, dtype=float) * scale
    return np.asarray(SPOT + np.array([x * cos - y * sin, x * sin + y * cos, z]))


def position(point: Floats) -> dict[str, float]:
    e, n, h = point.tolist()
    return {"e": e, "n": n, "h": h}


def model_task(data: bytes, points: list[list[float]] | None = None, **placing: float) -> dict[str, Any]:
    """`points` in the model's own axes, z up. The file has y up, as GLB files do."""
    chosen = points or [[0, 0, 0], [20, 0, 0], [20, 10, 6]]
    return {
        "kind": "model",
        "file": "model.glb",
        "sha256": hashlib.sha256(data).hexdigest(),
        "up_axis": "y",
        "reference_points": [
            {"model": [x, z, -y], "position": position(turned([x, y, z], **placing))} for x, y, z in chosen
        ],
        "boundary": None,
        "credit": "Test model",
    }


def job(jobs: Path, data: bytes, task: dict[str, Any] | None = None) -> Path:
    """A job as the application writes it."""
    folder = jobs / JOB_ID
    (folder / "input").mkdir(parents=True)
    (folder / "input" / "model.glb").write_bytes(data)
    document = {"format": 1, "id": JOB_ID, "task": task or model_task(data)}
    (folder / "job.json").write_text(json.dumps(document))
    return folder


def as_glb(scene: Scene) -> bytes:
    return write_glb(scene)
