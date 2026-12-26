"""Removes triangles nobody would miss, up to a stated error in metres.

The library estimates the error. Measured, single spots move up to about twice as far.
"""

from dataclasses import replace
from typing import Any

import meshoptimizer
import numpy as np
from numpy.typing import NDArray

from wellspace_worker.scene import Ints, Part, unit

__all__ = ["simplify", "weld", "without_needless_normals"]

FINE = meshoptimizer.SIMPLIFY_ERROR_ABSOLUTE | meshoptimizer.SIMPLIFY_LOCK_BORDER
ALMOST_FLAT = 0.998
MOSTLY = 0.95
COARSE = meshoptimizer.SIMPLIFY_ERROR_ABSOLUTE | meshoptimizer.SIMPLIFY_PRUNE


def weld(part: Part) -> Part:
    """Joins corners that are the same in every respect, and drops triangles that are there twice.

    Many programs export the front and the back of a surface separately. We draw both sides anyway.
    """
    columns = [part.positions.round(4)]
    columns += [values.round(4) for values in (part.normals, part.uvs, part.colors) if values is not None]
    first, same = _same_rows(np.concatenate(columns, axis=1) + 0.0)
    order = np.argsort(first)
    rank = np.empty_like(order)
    rank[order] = np.arange(len(order))
    keep = first[order]

    spots = _same_rows(columns[0] + 0.0)[1][part.faces]
    a, b, c = spots.T
    real = (a != b) & (b != c) & (a != c)
    once = np.sort(_same_rows(np.sort(spots[real], axis=1))[0])
    faces = rank[same][part.faces][real][once]
    return replace(
        part,
        positions=part.positions[keep],
        faces=faces,
        normals=None if part.normals is None else part.normals[keep],
        uvs=None if part.uvs is None else part.uvs[keep],
        colors=None if part.colors is None else part.colors[keep],
    )


def without_needless_normals(part: Part) -> Part:
    """Drops the directions if nearly every triangle is flat anyway: the phone works those out by itself."""
    if part.normals is None or not len(part.faces):
        return part
    a, b, c = (part.positions[part.faces[:, corner]] for corner in range(3))
    across = unit(np.cross(b - a, c - a))
    turned = np.abs(np.einsum("fcd,fd->fc", part.normals[part.faces], across)).min(axis=1)
    return replace(part, normals=None) if (turned > ALMOST_FLAT).mean() > MOSTLY else part


def _same_rows(table: NDArray[np.number[Any]]) -> tuple[Ints, Ints]:
    """For each different row where it first occurs, and for every row the number of its kind."""
    solid = np.ascontiguousarray(table)
    rows = solid.view(np.dtype((np.void, solid.dtype.itemsize * solid.shape[1]))).reshape(-1)
    _, first, same = np.unique(rows, return_index=True, return_inverse=True)
    return first, same


def simplify(part: Part, error: float, triangles: int = 0, *, keep_edges: bool = True) -> Part:
    """About `error` metres away from the original, and not fewer than about `triangles` triangles.

    With `keep_edges` the open edges stay where they are, which neighbouring pieces rely on.
    """
    if not len(part.faces):
        return part
    indices = np.ascontiguousarray(part.faces, dtype=np.uint32).reshape(-1)
    result = np.zeros_like(indices)
    count = meshoptimizer.simplify(
        result,
        indices,
        np.ascontiguousarray(part.positions, dtype=np.float32),
        target_index_count=triangles * 3,
        target_error=error,
        options=FINE if keep_edges else COARSE,
    )
    return part.only(result[:count].reshape(-1, 3).astype(np.int64))
