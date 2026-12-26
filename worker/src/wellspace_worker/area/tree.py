"""How trees are drawn: a few shapes with twigs, one metre wide and high, each used for many trees."""

from dataclasses import dataclass
from functools import cache

import numpy as np
from PIL import Image, ImageDraw

from wellspace_worker.scene import Copies, Floats, Material, Part, merge, unit

GOLDEN_ANGLE = 2.399963
"""Turning by this from one to the next leaves no gaps and no rows."""
SIDES = 8
BARK, SHADE, LIGHT = (0.2, 0.14, 0.1), (0.045, 0.115, 0.05), (0.2, 0.33, 0.115)
TWIGS, TWIGS_FROM_AFAR = 72, 20
PICTURE_SIDE = 128


@dataclass(frozen=True)
class Outline:
    """`crown` starts at the height `lowest`. Its rings: how far up the crown, and what part of the width."""

    lowest: float
    crown: tuple[tuple[float, float], ...]

    def radius(self, up: Floats) -> Floats:
        heights, shares = zip(*self.crown, strict=True)
        return np.asarray(np.interp(up, heights, shares) / 2)

    def height(self, up: Floats) -> Floats:
        return np.asarray(self.lowest + up * (1 - self.lowest))


LOW = Outline(0.12, ((0, 0.6), (0.3, 1), (0.6, 0.9), (1, 0.4)))
ROUND = Outline(0.25, ((0, 0.45), (0.25, 0.9), (0.5, 1), (0.75, 0.82), (1, 0.3)))
SLENDER = Outline(0.18, ((0, 0.55), (0.2, 0.95), (0.4, 1), (0.7, 0.7), (1, 0.18)))
LOW_BELOW_M = 4.5
SLENDER_FROM = 2.0
"""This many times as high as wide."""


def trees(places: Floats) -> list[Copies]:
    """`places`: x, y, z, width, height. The turn follows from the position: a repeat gives the same."""
    width, height = places[:, 3], places[:, 4]
    turns = (places[:, 0] * 7.3 + places[:, 1] * 3.1) % (2 * np.pi)
    low = height < LOW_BELOW_M
    slender = ~low & (height >= SLENDER_FROM * width)
    rows = np.column_stack([places, turns])
    groups = ((LOW, low), (ROUND, ~low & ~slender), (SLENDER, slender))
    return [copies for outline, which in groups if which.any() for copies in _group(outline, rows[which])]


def _group(outline: Outline, rows: Floats) -> list[Copies]:
    """Leaves have a picture and the rest has none, so they are drawn one after the other."""
    return [
        Copies(inside(outline, 0.72), rows, inside(outline, 0.95)),
        Copies(leaves(outline, TWIGS, 0.17), rows, leaves(outline, TWIGS_FROM_AFAR, 0.24)),
    ]


def inside(outline: Outline, share: float) -> Part:
    """The trunk, and a smooth crown of this share of the width that closes the gaps between the leaves."""
    trunk = _turned(np.array([[-0.05, 0.03], [outline.lowest + 0.15, 0.022]]))
    up = np.array([0, 0.25, 0.5, 0.75, 1])
    rings = np.column_stack([outline.height(up * share + (1 - share) / 2), outline.radius(up) * share])
    crown = _turned(np.array([[rings[0, 0], 0], *rings, [rings[-1, 0], 0]]))
    outwards = unit(crown.positions - [0, 0, outline.height(np.array(0.5))])
    bark = np.tile([*BARK, 1], (len(trunk.positions), 1))
    return merge(
        [
            Part(trunk.positions, trunk.faces, normals=unit(trunk.positions * [1, 1, 0]), colors=bark),
            Part(
                crown.positions, crown.faces, normals=outwards, colors=_green(crown.positions, outwards, -0.2)
            ),
        ]
    )[0]


def leaves(outline: Outline, count: int, size: float) -> Part:
    """Twigs spread evenly over the crown: square pictures of leaves, each a little tilted."""
    number = np.arange(count)
    level = 1 - (2 * number + 1) / count
    around = number * GOLDEN_ANGLE
    flat = np.sqrt(1 - level**2)
    outwards = np.column_stack([np.cos(around) * flat, np.sin(around) * flat, level])
    up = (level + 1) / 2
    away = outline.radius(up) * flat**0.35 * (1 - size * 0.7)
    middles = np.column_stack([np.cos(around) * away, np.sin(around) * away, outline.height(up)])
    middles[:, 2] -= level * size * 0.45
    tilts = np.column_stack([np.sin(number * 2.7), np.sin(number * 4.1), np.sin(number * 5.3)])
    front = unit(outwards + tilts * 0.45)
    mostly_up = np.roll(tilts, 1, axis=1) + np.array([0, 0, 1.5])
    right = unit(np.cross(front, mostly_up))
    top = np.cross(front, right)
    square = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * size
    positions = (middles[:, None] + square @ np.stack([right, top], axis=1)).reshape(-1, 3)
    # Light falls on a leaf as on the crown around it, or every twig would look like a card.
    normals = unit(np.repeat(outwards, 4, axis=0) + (positions - np.repeat(middles, 4, axis=0)) * 1.5)
    faces = np.array([[0, 1, 2], [0, 2, 3]]) + number[:, None, None] * 4
    return Part(
        positions,
        faces.reshape(-1, 3),
        Material(texture=twig(), cutout=True),
        normals,
        uvs=np.tile([[0.0, 0], [1, 0], [1, 1], [0, 1]], (count, 1)),
        colors=_green(positions, normals, np.repeat(np.sin(number * 3.3) * 0.12, 4)),
    )


@cache
def twig() -> Image.Image:
    """White leaves on nothing. The corners give them their colour."""
    large = PICTURE_SIDE * 4
    mask = Image.new("L", (large, large))
    draw = ImageDraw.Draw(mask)
    side = np.linspace(0, np.pi, 9)
    leaf = np.concatenate(
        [np.exp(1j * side).real + 0.42j * np.sin(side), np.cos(side) - 0.42j * np.sin(side)]
    )
    for number in range(64):
        middle = np.sqrt((number + 0.5) / 64) * 0.4 * np.exp(1j * number * GOLDEN_ANGLE)
        turned = leaf * (0.075 + 0.015 * np.sin(number * 2.3)) * np.exp(1j * number * 1.9)
        points = (middle + turned + 0.5 + 0.5j) * large
        draw.polygon([(point.real, point.imag) for point in points.tolist()], fill=255)
    small = mask.resize((PICTURE_SIDE, PICTURE_SIDE), Image.Resampling.LANCZOS)
    picture = Image.new("RGBA", small.size, "white")
    picture.putalpha(small)
    return picture


def _green(positions: Floats, normals: Floats, light: Floats | float) -> Floats:
    """Darker inside and below, lighter towards the sky."""
    share = np.maximum(0.45 * positions[:, 2] + 0.2 * normals[:, 2] + 0.2 + light, 0)[:, None]
    colors = np.array(SHADE) + (np.array(LIGHT) - np.array(SHADE)) * share
    return np.column_stack([colors, np.ones(len(positions))])


def _turned(rings: Floats) -> Part:
    """A body like one from a lathe. `rings`: height and radius from bottom to top."""
    angles = np.arange(SIDES) / SIDES * 2 * np.pi
    circle = np.column_stack([np.cos(angles), np.sin(angles)])
    positions = np.concatenate([np.column_stack([circle * r, np.full(SIDES, h)]) for h, r in rings])
    here = np.arange(SIDES)
    there = (here + 1) % SIDES
    faces = []
    for start in range(0, (len(rings) - 1) * SIDES, SIDES):
        a, b, c, d = start + here, start + there, start + SIDES + here, start + SIDES + there
        faces += [np.column_stack([a, b, d]), np.column_stack([a, d, c])]
    every = np.concatenate(faces)
    corners = positions[every]
    size = np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1)
    return Part(positions, every[size > 0])
