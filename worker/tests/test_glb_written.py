"""What is written has to come back the same."""

import json
from dataclasses import replace

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.builders import as_glb, block, bumpy, picture
from wellspace_worker.glb_read import FROM_Y_UP, read_glb
from wellspace_worker.scene import Copies, Floats, Material, Part, Scene, unit


def back(scene: Scene) -> list[Part]:
    """Written, read, and turned back to x east, y north, z up."""
    return [mesh.part.moved(FROM_Y_UP) for mesh in read_glb(as_glb(scene))]


def corners(part: Part) -> Floats:
    """The triangles by their corners, in an order that does not depend on how they are stored."""
    triangles = part.positions[part.faces]
    first = np.lexsort(np.moveaxis(triangles.round(1), 2, 0)[::-1], axis=1)[:, 0]
    turned = np.array([np.roll(t, -n, axis=0) for t, n in zip(triangles, first, strict=True)])
    order = np.lexsort(turned.reshape(-1, 9).round(1).T)
    return np.asarray(turned[order])


@pytest.mark.promise("R5")
@settings(max_examples=25, deadline=None)
@given(st.floats(0.01, 100), st.floats(-1e4, 1e4))
def test_every_corner_comes_back_within_a_hundred_thousandth(size: float, shift: float) -> None:
    ground = bumpy(6)
    part = replace(ground, positions=ground.positions * size / 100 + shift)
    (read,) = back(Scene([part]))
    assert read.positions == pytest.approx(part.positions, abs=size * 1e-5 + 1e-9)
    assert {tuple(face) for face in np.sort(read.faces).tolist()} == {
        tuple(face) for face in np.sort(part.faces).tolist()
    }


@pytest.mark.promise("R5")
def test_the_front_of_a_triangle_stays_its_front() -> None:
    cube = block((0, 0, 0), (1, 2, 3))
    (read,) = back(Scene([cube]))
    assert corners(read) == pytest.approx(corners(cube), abs=1e-4)


@pytest.mark.promise("R5")
def test_colours_directions_and_pictures_come_back() -> None:
    cube = block((0, 0, 0), (1, 2, 3))
    directions = unit(cube.positions - [0.5, 1, 1.5])
    painted = replace(cube, normals=directions, colors=np.linspace(0, 1, 32).reshape(8, 4))
    uvs = np.random.default_rng(5).random((8, 2))
    papered = replace(cube, uvs=uvs, material=Material(texture=picture(32), lit=False))
    second, first = back(Scene([painted, papered]))
    assert first.normals == pytest.approx(directions, abs=0.01)
    assert first.colors == pytest.approx(painted.colors, abs=0.003)
    assert second.uvs == pytest.approx(uvs, abs=0.001)
    assert second.material.texture is not None
    assert not second.material.lit
    shown, given = (np.asarray(p.convert("L").resize((4, 4))) for p in (second.material.texture, picture(32)))
    assert shown == pytest.approx(given, abs=25)


@pytest.mark.promise("R5")
@pytest.mark.parametrize(
    "material",
    [
        Material(color=(0.5, 0.25, 1, 1)),
        Material(color=(0.5, 0.25, 1, 0.5), transparent=True),
        Material(cutout=True),
        Material(lit=False),
    ],
)
def test_a_plain_material_comes_back(material: Material) -> None:
    (read,) = back(Scene([block((0, 0, 0), (1, 1, 1), material)]))
    assert read.material == material


def test_corners_keep_their_colours_beside_a_picture() -> None:
    """The colours of the corners take the place of the material's, its picture stays. We draw our own leaves
    that way, but do not read it from uploads."""
    papered = Material(color=(0.5, 0.5, 0.5, 1), texture=picture(16), cutout=True)
    part = replace(block((0, 0, 0), (1, 1, 1), papered), uvs=np.zeros((8, 2)), colors=np.ones((8, 4)))
    data = as_glb(Scene([part]))
    written = json.loads(data[20 : 20 + int.from_bytes(data[12:16], "little")])
    (mesh,), (material,) = written["meshes"], written["materials"]
    assert "COLOR_0" in mesh["primitives"][0]["attributes"]
    assert material["alphaMode"] == "MASK"
    assert material["pbrMetallicRoughness"]["baseColorTexture"] == {"index": 0}
    assert material["pbrMetallicRoughness"]["baseColorFactor"] == [1, 1, 1, 1]


@pytest.mark.promise("R5")
def test_large_meshes_and_what_is_empty_come_back() -> None:
    """Above 65,535 corners the numbers of the corners need more room."""
    large = bumpy(260)
    nothing = Part(np.zeros((0, 3)), np.zeros((0, 3), int))
    empty = Copies(block((0, 0, 0), (1, 1, 1)), np.zeros((0, 6)))
    (read,) = back(Scene([large, nothing], [empty]))
    assert len(read.positions) == len(large.positions) > 65_535
    assert np.sort(read.faces).sum(axis=0).tolist() == np.sort(large.faces).sum(axis=0).tolist()


@pytest.mark.promise("R6")
def test_the_same_scene_gives_the_same_bytes() -> None:
    def scene() -> Scene:
        cube = block((0, 0, 0), (1, 2, 3), Material(texture=picture(16)))
        papered = replace(cube, uvs=np.zeros((8, 2)))
        return Scene([papered, block((5, 5, 0), (6, 6, 1))], [Copies(cube, np.ones((3, 6)))])

    assert as_glb(scene()) == as_glb(scene())
