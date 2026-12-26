"""Puts an own model at its real position, using spots known both in the model and in Switzerland."""

from dataclasses import dataclass

import numpy as np

from wellspace_worker.problems import Refused
from wellspace_worker.scene import Floats

__all__ = ["Fit", "fit"]

UNITS_M = {"metres": 1.0, "centimetres": 0.01, "millimetres": 0.001, "inches": 0.0254, "feet": 0.3048}
UNIT_TOLERANCE = 0.03
LEAST_SPREAD = 1e-6
LARGEST_ERROR_M = 2.0
LARGEST_ERROR_SHARE = 0.05


@dataclass(frozen=True)
class Fit:
    matrix: Floats
    """From the model, z up, to metres from the origin."""
    error: float


def fit(model: Floats, real: Floats) -> Fit:
    """The best turn around the vertical, one scale and one shift. Up stays up, so a tilt shows as an error.

    If the points nearly agree with a common unit, the model keeps its exact size: a model drawn in metres is
    more accurate than three points picked by hand.
    """
    centre_model, centre_real = model.mean(axis=0), real.mean(axis=0)
    a, b = model - centre_model, real - centre_real
    spread = float((a[:, :2] ** 2).sum())
    real_spread = float((b[:, :2] ** 2).sum())
    if spread < LEAST_SPREAD or real_spread < LEAST_SPREAD:
        raise Refused(
            "no_scale",
            "The reference points lie on top of each other, so size and direction are unknown. "
            "Choose points that are far apart, such as corners of the building.",
        )
    along = float((a[:, 0] * b[:, 0] + a[:, 1] * b[:, 1]).sum())
    across = float((a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum())
    turn = np.arctan2(across, along)
    scale = _exact_unit(float(np.hypot(along, across)) / spread)

    cos, sin = np.cos(turn), np.sin(turn)
    matrix = np.eye(4)
    matrix[:3, :3] = scale * np.array([[cos, -sin, 0], [sin, cos, 0], [0, 0, 1]])
    matrix[:3, 3] = centre_real - matrix[:3, :3] @ centre_model
    placed = model @ matrix[:3, :3].T + matrix[:3, 3]
    error = float(np.linalg.norm(placed - real, axis=1).max())
    _check(error, real)
    return Fit(matrix, error)


def _exact_unit(scale: float) -> float:
    for unit in UNITS_M.values():
        if abs(scale / unit - 1) < UNIT_TOLERANCE:
            return unit
    return scale


def _check(error: float, real: Floats) -> None:
    size = float(np.ptp(real, axis=0).max())
    if error > max(LARGEST_ERROR_M, size * LARGEST_ERROR_SHARE):
        raise Refused(
            "reference_points_do_not_fit",
            f"The reference points do not match: one ends up {error:.1f} m from where it should be. "
            "Check that each point marks the same spot in the model and on the map, and which way is up.",
        )
