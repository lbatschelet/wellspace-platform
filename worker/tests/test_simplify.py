"""Leaving out triangles nobody would miss."""

from dataclasses import replace
from typing import Any

import numpy as np
import pytest

from tests.builders import block, bumpy
from wellspace_worker.area.check import to_surface
from wellspace_worker.scene import Floats, Part, unit
from wellspace_worker.simplify import simplify, weld, without_needless_normals


def wave(count: int = 40) -> Part:
    """A gentle hill of 100 by 100 metres."""
    flat = bumpy(count)
    x, y = flat.positions[:, 0] / 100, flat.positions[:, 1] / 100
    return replace(flat, positions=np.column_stack([x * 100, y * 100, 5 * np.sin(x * 3) * np.sin(y * 3)]))


def edge(part: Part) -> set[tuple[float, ...]]:
    """The corners on the open edge of the hill."""
    on_edge = np.isin(part.positions[:, :2], [0, 100]).any(axis=1)
    return {tuple(row) for row in part.positions[on_edge].round(6).tolist()}


def furthest(points: Floats, part: Part) -> float:
    return max(to_surface(point, part.positions[part.faces]) for point in points)


@pytest.mark.promise("T1")
def test_no_surface_moves_further_than_three_times_the_error() -> None:
    hill = wave()
    fine = simplify(hill, 0.1)
    assert len(fine.faces) < len(hill.faces) / 3
    assert furthest(hill.positions, fine) < 0.3
    assert edge(fine) == edge(hill)


@pytest.mark.promise("T1")
def test_edges_may_go_if_nobody_joins_them() -> None:
    hill = wave()
    coarse = simplify(hill, 0.5, 40, keep_edges=False)
    assert len(coarse.faces) < len(simplify(hill, 0.5, 40).faces)
    assert furthest(hill.positions[::7], coarse) < 1.5
    assert len(edge(coarse)) < len(edge(hill))


def test_nothing_stays_nothing() -> None:
    nothing = Part(np.zeros((0, 3)), np.zeros((0, 3), int), normals=np.zeros((0, 3)))
    assert simplify(nothing, 1.0) is nothing
    assert without_needless_normals(nothing) is nothing


@pytest.mark.promise("T2")
def test_corners_that_are_the_same_become_one() -> None:
    cube = block((0, 0, 0), (1, 2, 3))
    loose = Part(cube.positions[cube.faces].reshape(-1, 3), np.arange(36).reshape(-1, 3))
    joined = weld(loose)
    assert len(joined.positions) == 8
    assert joined.positions[joined.faces] == pytest.approx(loose.positions[loose.faces])


@pytest.mark.promise("T2")
@pytest.mark.parametrize("what", ["normals", "uvs", "colors"])
def test_corners_that_look_different_stay_apart(what: str) -> None:
    cube = block((0, 0, 0), (1, 2, 3))
    loose = Part(cube.positions[cube.faces].reshape(-1, 3), np.arange(36).reshape(-1, 3))
    sides = np.repeat(np.repeat(np.eye(3), 2, axis=0), 6, axis=0)
    looks: Any = {"normals": sides, "uvs": sides[:, :2], "colors": np.column_stack([sides, sides[:, 0]])}[
        what
    ]
    different: dict[str, Any] = {what: looks}
    joined = weld(replace(loose, **different))
    kept = getattr(joined, what)
    assert kept[joined.faces].reshape(looks.shape) == pytest.approx(looks)
    assert 8 < len(kept) == len(joined.positions) < 36


@pytest.mark.promise("T2")
def test_the_back_of_a_surface_and_lines_are_not_drawn() -> None:
    corners = np.array([[0.0, 0, 0], [1, 0, 0], [0, 1, 0]])
    faces = np.array([[0, 1, 2], [2, 1, 0], [1, 2, 0], [0, 0, 1]])
    assert weld(Part(corners, faces)).faces.tolist() == [[0, 1, 2]]


@pytest.mark.promise("T3")
def test_directions_go_only_if_nearly_all_is_flat() -> None:
    cube = block((0, 0, 0), (1, 1, 1))
    loose = Part(cube.positions[cube.faces].reshape(-1, 3), np.arange(36).reshape(-1, 3))
    a, b, c = np.moveaxis(loose.positions[loose.faces], 1, 0)
    flat = np.repeat(unit(np.cross(b - a, c - a)), 3, axis=0)
    assert without_needless_normals(replace(loose, normals=flat)).normals is None
    # Some programs write the direction of the back.
    assert without_needless_normals(replace(loose, normals=-flat)).normals is None
    rounded = replace(loose, normals=unit(loose.positions - 0.5))
    assert without_needless_normals(rounded) is rounded
    assert without_needless_normals(loose) is loose


@pytest.mark.promise("T2")
def test_a_tenth_of_a_millimetre_makes_no_difference_but_a_whole_one_does() -> None:
    corners = np.array(
        [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0.00001, 0, 0], [1, 1, 0], [0, 1, 0.001], [-0.0, 0, 0]]
    )
    faces = np.array([[0, 1, 2], [3, 4, 5], [6, 4, 1], [1, 6, 2]])
    joined = weld(Part(corners, faces))
    assert joined.positions.tolist() == corners[[0, 1, 2, 4, 5]].tolist()
    assert joined.faces.tolist() == [[0, 1, 2], [0, 3, 4], [0, 3, 1]]
    colors = np.zeros((6, 4))
    colors[3:] = 0.00001
    twice = Part(np.tile(np.eye(3), (2, 1)), np.array([[0, 1, 2], [3, 4, 2]]), colors=colors)
    assert len(weld(twice).positions) == 3


@pytest.mark.promise("T2")
def test_the_same_triangle_is_found_in_any_order_of_its_corners() -> None:
    square = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0.0]])
    turns = [[0, 1, 2], [1, 3, 2], [1, 2, 0], [2, 0, 1], [3, 2, 1]]
    assert weld(Part(square, np.array(turns))).faces.tolist() == [[0, 1, 2], [1, 3, 2]]


@pytest.mark.promise("T3")
def test_one_round_corner_among_many_flat_ones_does_not_count() -> None:
    flat = bumpy(4)
    flat = replace(flat, positions=flat.positions * [1, 1, 0])
    normals = np.tile([0, 0, 1.0], (25, 1))
    normals[0] = [1, 0, 0]
    # Of 32 triangles two use this corner. That is 6 %, and 5 % are allowed.
    assert without_needless_normals(replace(flat, normals=normals)).normals is not None
    normals[[0, 4]] = [[0, 0, 1], [1, 0, 0]]
    # Only one uses this one.
    assert without_needless_normals(replace(flat, normals=normals)).normals is None


@pytest.mark.promise("T3")
def test_exactly_nineteen_of_twenty_flat_triangles_are_too_few() -> None:
    faces = np.arange(60).reshape(20, 3)
    normals = np.tile(unit(np.ones((1, 3))), (60, 1))
    normals[0] = [1, 0, 0]
    part = Part(np.tile(np.eye(3), (20, 1)), faces, normals=normals)
    assert without_needless_normals(part) is part
