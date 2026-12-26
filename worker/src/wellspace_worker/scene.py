"""What every import is turned into before it is written: triangles in metres, x east, y north, z up."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np
from numpy.typing import NDArray
from PIL import Image

type Floats = NDArray[np.floating[Any]]
type Ints = NDArray[np.integer[Any]]
type Mask = NDArray[np.bool_]

WHITE = (1.0, 1.0, 1.0, 1.0)


@dataclass(frozen=True)
class Material:
    color: tuple[float, float, float, float] = WHITE
    texture: Image.Image | None = None
    """Parts that share an image share the object."""
    transparent: bool = False
    cutout: bool = False
    lit: bool = True
    """False for photographs, which already contain light and shadow."""

    def plain(self) -> bool:
        return self.texture is None and not self.transparent and self.lit


@dataclass(frozen=True)
class Part:
    positions: Floats
    faces: Ints
    material: Material = field(default_factory=Material)
    normals: Floats | None = None
    """Without normals every triangle is drawn flat, which suits buildings and saves half the data."""
    uvs: Floats | None = None
    colors: Floats | None = None
    """One colour per corner, 0 to 1. Takes the place of the material's colour."""

    def moved(self, matrix: Floats) -> "Part":
        """The part after a 4x4 transformation that keeps angles, apart from a mirror image."""
        linear = matrix[:3, :3]
        mirrored = bool(np.linalg.det(linear) < 0)
        normals = None if self.normals is None else unit(self.normals @ np.linalg.inv(linear))
        return replace(
            self,
            positions=self.positions @ linear.T + matrix[:3, 3],
            faces=self.faces[:, ::-1] if mirrored else self.faces,
            normals=normals,
        )

    def only(self, faces: Ints) -> "Part":
        """These triangles, without the corners nobody uses any more."""
        used, renumbered = np.unique(faces, return_inverse=True)

        def pick(values: Floats | None) -> Floats | None:
            return None if values is None else values[used]

        return replace(
            self,
            positions=self.positions[used],
            faces=renumbered.reshape(-1, 3),
            normals=pick(self.normals),
            uvs=pick(self.uvs),
            colors=pick(self.colors),
        )


@dataclass(frozen=True)
class Copies:
    """One shape drawn many times, such as trees. Each row: x, y, z, width, height, turn in radians.

    Width and height multiply those of the shape."""

    shape: Part
    places: Floats
    from_afar: Part | None = None
    """A simpler shape for the coarse view. Without one, the shape itself."""


@dataclass(frozen=True)
class Scene:
    parts: Sequence[Part]
    copies: Sequence[Copies] = ()

    def triangles(self) -> int:
        single = sum(len(part.faces) for part in self.parts)
        return single + sum(len(c.shape.faces) * len(c.places) for c in self.copies)

    def box(self) -> tuple[Floats, Floats]:
        """Lowest and highest corner of everything."""
        points = [part.positions for part in self.parts if len(part.positions)]
        for copies in self.copies:
            width, height = copies.places[:, 3], copies.places[:, 4]
            low, high = copies.shape.positions.min(axis=0), copies.shape.positions.max(axis=0)
            reach = max(np.abs([low[:2], high[:2]]).max() * np.sqrt(2), 0)
            points.append(
                copies.places[:, :3] + np.column_stack([-reach * width, -reach * width, low[2] * height])
            )
            points.append(
                copies.places[:, :3] + np.column_stack([reach * width, reach * width, high[2] * height])
            )
        everything = np.concatenate(points)
        return everything.min(axis=0), everything.max(axis=0)


def unit(vectors: Floats) -> Floats:
    lengths = np.linalg.norm(vectors, axis=1, keepdims=True)
    return np.asarray(vectors / np.where(lengths > 0, lengths, 1))


def _look(part: Part) -> tuple[object, ...]:
    material, flat = part.material, part.normals is None
    if material.plain():
        return ("plain", flat)
    return (
        flat,
        id(material.texture),
        material.color,
        material.transparent,
        material.cutout,
        material.lit,
    )


def merge(parts: Iterable[Part]) -> list[Part]:
    """Joins parts that look the same into one, because every part costs the phone time in every picture.

    Parts of one plain colour are joined too: their colour moves into the corners.
    """
    groups: dict[tuple[object, ...], list[Part]] = {}
    for part in parts:
        if len(part.faces):
            groups.setdefault(_look(part), []).append(part)
    return [_join(group) for group in groups.values()]


def _join(group: list[Part]) -> Part:
    material = group[0].material
    offsets = np.cumsum([0, *(len(part.positions) for part in group[:-1])])
    normals = [part.normals for part in group if part.normals is not None]
    colors = None
    if material.plain():
        colors = np.concatenate([_corner_colors(part) for part in group])
        material = Material()
    return Part(
        positions=np.concatenate([part.positions for part in group]),
        faces=np.concatenate([part.faces + offset for part, offset in zip(group, offsets, strict=True)]),
        material=material,
        normals=np.concatenate(normals) if normals else None,
        uvs=np.concatenate([_uvs(part) for part in group]) if material.texture else None,
        colors=colors,
    )


def _corner_colors(part: Part) -> Floats:
    if part.colors is not None:
        return part.colors
    return np.tile(np.array(part.material.color), (len(part.positions), 1))


def _uvs(part: Part) -> Floats:
    return part.uvs if part.uvs is not None else np.zeros((len(part.positions), 2))
