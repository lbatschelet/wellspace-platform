"""Contract T: moving, joining and measuring parts."""

from dataclasses import replace

import numpy as np
import pytest

from tests.builders import block, picture
from tests.viewing import directions
from wellspace_worker.scene import Copies, Floats, Material, Part, Scene, merge, unit

CUBE = block((0, 0, 0), (1, 2, 3))
OUTSIDE = {(-1, 0, 0): 6, (1, 0, 0): 6, (0, -1, 0): 3, (0, 1, 0): 3, (0, 0, -1): 2, (0, 0, 1): 2}


def triangle(material: Material | None = None, **more: Floats) -> Part:
    return Part(np.eye(3), np.array([[0, 1, 2]]), material or Material(), **more)


def volume(part: Part) -> float:
    """Of a closed shape. Less than nothing if it is inside out."""
    a, b, c = np.moveaxis(part.positions[part.faces], 1, 0)
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6)


@pytest.mark.parametrize("mirror", [1, -1])
def test_the_outside_stays_outside_even_in_a_mirror(mirror: int) -> None:
    matrix = np.diag([mirror, 1, 1, 1.0])
    matrix[:3, 3] = [10, 20, 30]
    normals = unit(CUBE.positions - [0.5, 1, 1.5])
    moved = replace(CUBE, normals=normals).moved(matrix)
    assert directions(moved) == pytest.approx(OUTSIDE)
    assert volume(moved) == pytest.approx(6)
    assert moved.positions.min(axis=0).tolist() == [10 if mirror > 0 else 9, 20, 30]
    assert moved.normals == pytest.approx(normals * [mirror, 1, 1])


def test_directions_are_one_long_or_nothing() -> None:
    assert unit(np.array([[3.0, 0, 4], [0, 0.5, 0], [0, 0, 0]])).tolist() == [
        [0.6, 0, 0.8],
        [0, 1, 0],
        [0, 0, 0],
    ]


def test_the_box_has_room_for_trees_turned_any_way() -> None:
    """The shape reaches 2 m to one side, so 2 x 1.414 m across a corner, and from 2 m to 3 m above."""
    shape = block((-2, 0, 2), (1, 1, 3))
    trees = Copies(shape, np.array([[100.0, 200, 10, 0.5, 4, 0], [150, 260, 20, 2, 3, 0]]))
    low, high = Scene([], [trees]).box()
    reach = 2 * np.sqrt(2)
    assert low == pytest.approx([100 - reach / 2, 200 - reach / 2, 18])
    assert high == pytest.approx([150 + 2 * reach, 260 + 2 * reach, 29])
    small = Copies(block((-0.1, 0, 0), (0.1, 0.1, 1)), np.array([[0.0, 0, 0, 1, 1, 0]]))
    assert Scene([], [small]).box()[1] == pytest.approx([0.1414, 0.1414, 1], abs=1e-3)
    nothing = Part(np.zeros((0, 3)), np.zeros((0, 3), int))
    assert Scene([nothing, CUBE]).box()[1].tolist() == [1, 2, 3]


def test_what_is_left_of_a_part_keeps_its_looks() -> None:
    corners = np.arange(12.0).reshape(4, 3)
    colors = np.arange(16.0).reshape(4, 4)
    part = Part(
        corners, np.array([[0, 1, 2], [3, 1, 0]]), normals=corners + 1, uvs=corners[:, :2], colors=colors
    )
    left = part.only(part.faces[1:])
    assert left.faces.tolist() == [[2, 1, 0]]
    kept = [0, 1, 3]
    assert left.positions.tolist() == corners[kept].tolist()
    assert left.normals is not None
    assert left.normals.tolist() == (corners[kept] + 1).tolist()
    assert left.uvs is not None
    assert left.uvs.tolist() == corners[kept, :2].tolist()
    assert left.colors is not None
    assert left.colors.tolist() == colors[kept].tolist()


def test_every_tree_counts_with_all_its_triangles() -> None:
    assert Scene([CUBE, triangle()], [Copies(CUBE, np.zeros((5, 6)))]).triangles() == 12 + 1 + 5 * 12


@pytest.mark.promise("T2")
def test_plain_parts_become_one_with_coloured_corners() -> None:
    red = triangle(Material(color=(1, 0, 0, 1)))
    painted = triangle(colors=np.full((3, 4), 0.5))
    smooth = triangle(normals=np.eye(3))
    nothing = Part(np.zeros((0, 3)), np.zeros((0, 3), int))
    joined, rounded = merge([red, nothing, painted, smooth, smooth])
    assert joined.positions.tolist() == np.tile(np.eye(3), (2, 1)).tolist()
    assert joined.faces.tolist() == [[0, 1, 2], [3, 4, 5]]
    assert joined.colors is not None
    assert joined.colors.tolist() == [[1, 0, 0, 1]] * 3 + [[0.5] * 4] * 3
    assert (joined.material, joined.normals, joined.uvs) == (Material(), None, None)
    assert rounded.normals is not None
    assert rounded.normals.tolist() == np.tile(np.eye(3), (2, 1)).tolist()


@pytest.mark.promise("T2")
def test_parts_with_the_same_picture_become_one() -> None:
    paper, other = Material(texture=picture(8)), Material(texture=picture(8))
    corners = np.array([[0, 0], [1, 0], [0, 1.0]])
    joined, single = merge([triangle(paper, uvs=corners), triangle(other), triangle(paper)])
    assert joined.material is paper
    assert single.material is other
    assert joined.uvs is not None
    assert joined.uvs.tolist() == [*corners.tolist(), *[[0, 0]] * 3]
    assert joined.colors is None


@pytest.mark.promise("T2")
def test_parts_that_differ_in_anything_stay_apart() -> None:
    glass = Material(transparent=True)
    looks = [
        glass,
        Material(),
        replace(glass, color=(1, 0, 0, 0.5)),
        replace(glass, cutout=True),
        replace(glass, lit=False),
        Material(lit=False),
    ]
    assert [part.material for part in merge([triangle(look) for look in looks])] == looks
