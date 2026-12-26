"""The shape every tree is drawn with: a trunk and a rounded crown, one metre high, few triangles."""

import numpy as np

from wellspace_worker.scene import Copies, Floats, Part, merge

SIDES = 7
TRUNK, CROWN = (0.17, 0.11, 0.07, 1.0), (0.16, 0.27, 0.11, 1.0)
RINGS = ((0.22, 0.0), (0.34, 0.25), (0.6, 0.31), (0.85, 0.2), (1.0, 0.0))
"""Height and radius of the crown from bottom to top."""


def trees(places: Floats) -> Copies:
    """`places`: x, y, z and size. The turn follows from the position, so that a repeat gives the same."""
    turns = (places[:, 0] * 7.3 + places[:, 1] * 3.1) % (2 * np.pi)
    return Copies(_shape(), np.column_stack([places, places[:, 3], turns]))


def _shape() -> Part:
    trunk = _lathe(((-0.05, 0.03), (0.3, 0.025)))
    crown = _lathe(RINGS)
    parts = [
        Part(p.positions, p.faces, colors=np.tile(c, (len(p.positions), 1)))
        for p, c in ((trunk, TRUNK), (crown, CROWN))
    ]
    return merge(parts)[0]


def _lathe(rings: tuple[tuple[float, float], ...]) -> Part:
    angles = np.arange(SIDES) / SIDES * 2 * np.pi
    circle = np.column_stack([np.cos(angles), np.sin(angles)])
    positions = np.concatenate([np.column_stack([circle * r, np.full(SIDES, h)]) for h, r in rings])
    here = np.arange(SIDES)
    there = (here + 1) % SIDES
    faces = []
    for ring in range(len(rings) - 1):
        a, b, c, d = (
            here + ring * SIDES,
            there + ring * SIDES,
            here + (ring + 1) * SIDES,
            there + (ring + 1) * SIDES,
        )
        faces += [np.column_stack([a, b, d]), np.column_stack([a, d, c])]
    every = np.concatenate(faces)
    corners = positions[every]
    size = np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1)
    return Part(positions, every[size > 0])
