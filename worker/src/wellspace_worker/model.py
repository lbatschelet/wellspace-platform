"""An uploaded model becomes a scene in Swiss coordinates."""

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from wellspace_worker.fit import fit
from wellspace_worker.glb_read import read_glb
from wellspace_worker.place_write import Description
from wellspace_worker.problems import Failed, Refused
from wellspace_worker.scene import Floats, Scene

FROM_Y_UP = np.array([[1.0, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]])
MOST_BYTES = 300_000_000
MOST_OUTLINE_POINTS = 500


@dataclass(frozen=True)
class Imported:
    scene: Scene
    description: Description
    input_bytes: int
    reference_error: float | None = None


def import_model(task: dict[str, Any], folder: Path) -> Imported:
    data = _read(folder / task["file"], task["sha256"])
    # A GLB always counts as y up while its nodes are applied; "z" means the author drew it lying on its side.
    turn = FROM_Y_UP if task["up_axis"] == "y" else np.eye(4)
    parts = [mesh.part.moved(turn) for mesh in read_glb(data)]
    model = np.array([point["model"] for point in task["reference_points"]], dtype=np.float64)
    real = np.array([[p["position"][key] for key in "enh"] for p in task["reference_points"]])
    origin = np.floor(real.mean(axis=0))

    placed = fit(model @ turn[:3, :3].T, real - origin)
    scene = Scene([part.moved(placed.matrix) for part in parts])
    boundary = _boundary(task["boundary"], scene.parts, origin)
    description = Description(origin, boundary, [{"text": task["credit"]}])
    return Imported(scene, description, len(data), placed.error)


def _read(path: Path, sha256: str) -> bytes:
    if path.stat().st_size > MOST_BYTES:
        raise Refused(
            "file_too_large", f"The file is larger than {MOST_BYTES // 1_000_000} MB. Reduce the model first."
        )
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise Failed("upload_damaged", "The file changed on the way to us. Please upload it again.")
    return data


def _boundary(given: list[list[float]] | None, parts: Any, origin: Floats) -> list[tuple[float, float]]:
    points = np.concatenate([part.positions[:, :2] for part in parts]) + origin[:2]
    if given is None:
        return outline(points)
    ring = np.array(given)
    low, high = points.min(axis=0), points.max(axis=0)
    if (ring.max(axis=0) < low).any() or (ring.min(axis=0) > high).any():
        raise Refused(
            "model_outside_boundary",
            "The model lies outside the boundary. Check the reference points, or draw the boundary again.",
        )
    return [(e, n) for e, n in given]


def outline(points: Floats) -> list[tuple[float, float]]:
    """The tightest ring without dents around the points (Andrew's monotone chain), counter-clockwise."""
    ordered = [(e, n) for e, n in np.unique(points.round(2), axis=0).tolist()]
    ring = [*_half(ordered), *_half(ordered[::-1])]
    if len(ring) < 3:  # noqa: PLR2004 - a triangle at least
        raise Refused("model_is_flat", "Seen from above, the model is only a line. Check which way is up.")
    step = -(-len(ring) // MOST_OUTLINE_POINTS)
    return ring[::step]


def _half(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    chain: list[tuple[float, float]] = []
    for point in points:
        while len(chain) > 1 and _turns_right(chain[-2], chain[-1], point):
            chain.pop()
        chain.append(point)
    return chain[:-1]


def _turns_right(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> bool:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) <= 0
