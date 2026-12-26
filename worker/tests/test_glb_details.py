"""Small things in model files that are easily read a little wrong."""

from typing import Any

import numpy as np
import pytest

from tests.builders import as_glb, block
from tests.glbs import CORNERS, added, glb, square
from wellspace_worker import glb_read
from wellspace_worker.glb_read import read_glb
from wellspace_worker.problems import Refused
from wellspace_worker.scene import Copies, Material, Scene


def refused(data: bytes) -> str:
    with pytest.raises(Refused) as refusal:
        read_glb(data)
    return refusal.value.code


def indexed(indices: list[int], mode: int) -> bytes:
    """The square, drawn by a list of its corners."""
    document = square(mode=mode, primitive={"indices": 1})
    data = np.array(indices, dtype="<u2").tobytes()
    view, binary = added(document, CORNERS.tobytes(), data)
    document["accessors"].append(
        {"bufferView": view, "componentType": 5123, "type": "SCALAR", "count": len(indices)}
    )
    return glb(document, binary)


@pytest.mark.promise("R3")
def test_the_corner_right_after_the_last_one_does_not_exist() -> None:
    assert refused(indexed([0, 1, 4], 4)) == "unreadable_file"
    assert read_glb(indexed([0, 1, 3], 4))[0].part.faces.tolist() == [[0, 1, 3]]


@pytest.mark.promise("R3")
def test_an_unfinished_triangle_at_the_end_is_left_out() -> None:
    assert read_glb(indexed([0, 1, 2, 0, 2, 3, 1], 4))[0].part.faces.tolist() == [[0, 1, 2], [0, 2, 3]]


def test_every_second_triangle_of_a_strip_is_turned_so_that_all_face_the_same_way() -> None:
    faces = read_glb(indexed([0, 1, 2, 3, 0, 1], 5))[0].part.faces.tolist()
    assert faces == [[0, 1, 2], [3, 2, 1], [2, 3, 0], [1, 0, 3]]


@pytest.mark.promise("R4")
def test_limits_count_the_whole_file_and_allow_exactly_that_much(monkeypatch: pytest.MonkeyPatch) -> None:
    three = glb(square(nodes=[{"mesh": 0}] * 3), CORNERS.tobytes())
    monkeypatch.setattr(glb_read, "MOST_TRIANGLES", 6)
    assert len(read_glb(three)) == 3
    monkeypatch.setattr(glb_read, "MOST_TRIANGLES", 5)
    assert refused(three) == "model_too_detailed"


@pytest.mark.promise("R4")
def test_nodes_and_copies_count_together(monkeypatch: pytest.MonkeyPatch) -> None:
    trees = Scene([], [Copies(block((0, 0, 0), (1, 2, 3)), np.ones((3, 5)))] * 2)
    file = as_glb(trees)
    monkeypatch.setattr(glb_read, "MOST_NODES", 5)
    assert len(read_glb(file)) == 6
    monkeypatch.setattr(glb_read, "MOST_NODES", 4)
    assert refused(file) == "too_many_objects"


@pytest.mark.promise("R3")
@pytest.mark.parametrize(
    ("needed", "code"),
    [
        (["KHR_materials_ior", "KHR_materials_unlit"], None),
        (["KHR_materials_ior", "KHR_texture_basisu"], "unsupported_feature"),
        (["KHR_xmp"], "unsupported_feature"),
    ],
)
def test_only_what_changes_the_picture_beyond_reading_is_refused(needed: list[str], code: str | None) -> None:
    file = glb(square(extensionsRequired=needed), CORNERS.tobytes())
    if code is None:
        assert read_glb(file)
    else:
        assert refused(file) == code


def east(file: dict[str, Any]) -> list[float]:
    return [float(mesh.part.positions[:, 0].min()) for mesh in read_glb(glb(file, CORNERS.tobytes()))]


def test_only_the_scene_that_the_file_opens_with_is_read() -> None:
    nodes = [{"mesh": 0, "translation": [number * 10, 0, 0]} for number in range(3)]
    scenes = [{"nodes": [0]}, {"nodes": [2]}]
    assert east(square(nodes=nodes, scenes=scenes)) == [0]
    assert east(square(nodes=nodes, scenes=scenes, scene=1)) == [20]
    assert east(square(nodes=nodes)) == [20, 10, 0]
    assert refused(glb(square(nodes=nodes, scenes=[{}]), CORNERS.tobytes())) == "empty_model"
    without = square()
    del without["nodes"]
    assert refused(glb(without, CORNERS.tobytes())) == "empty_model"


def test_corner_colours_are_darkened_by_the_colour_of_the_material() -> None:
    document = square(
        primitive={"attributes": {"POSITION": 0, "COLOR_0": 1}, "material": 0},
        materials=[{"pbrMetallicRoughness": {"baseColorFactor": [0.5, 1, 1, 1]}}],
    )
    view, binary = added(document, CORNERS.tobytes(), np.full((4, 3), 0.5, dtype="<f4").tobytes())
    document["accessors"].append({"bufferView": view, "componentType": 5126, "type": "VEC3", "count": 4})
    colors = read_glb(glb(document, binary))[0].part.colors
    assert colors is not None
    assert colors[0].tolist() == [0.25, 0.5, 0.5, 1]


def test_a_file_that_ends_with_an_empty_part_is_read() -> None:
    assert refused(glb(square(), b"")) == "unreadable_file"
    assert read_glb(as_glb(Scene([block((0, 0, 0), (1, 1, 1), Material())])))
