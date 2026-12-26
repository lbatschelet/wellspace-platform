"""Where a model file leaves something out, or ends exactly at a limit."""

import struct

import numpy as np
import pytest
from PIL import Image

from tests.builders import as_glb, block
from tests.glbs import CORNERS, added, glb, packed, square, with_picture
from wellspace_worker import glb_looks, glb_read
from wellspace_worker.glb_container import Container
from wellspace_worker.glb_looks import _texture_transform
from wellspace_worker.glb_read import read_glb
from wellspace_worker.problems import Refused
from wellspace_worker.scene import Copies, Material, Scene


def refusal(data: bytes) -> Refused:
    with pytest.raises(Refused) as found:
        read_glb(data)
    return found.value


@pytest.mark.promise("R1")
def test_whole_numbers_become_shares_between_minus_one_and_one() -> None:
    document = square(
        accessors=[{"bufferView": 0, "componentType": 5120, "type": "SCALAR", "count": 4, "normalized": True}]
    )
    values = Container(glb(document, struct.pack("4b", -128, -127, 0, 127) + bytes(44))).numbers(0)
    assert values.tolist() == [[-1], [-1], [0], [1]]


@pytest.mark.promise("R1")
def test_an_empty_list_of_numbers_is_no_mistake() -> None:
    document = square()
    view, binary = added(document, CORNERS.tobytes(), b"")
    document["accessors"].append({"bufferView": view, "componentType": 5126, "type": "VEC3", "count": 0})
    assert Container(glb(document, binary)).numbers(1).shape == (0, 3)


@pytest.mark.promise("R3")
def test_numbers_may_not_start_before_the_file() -> None:
    document = square(bufferViews=[{"buffer": 0, "byteOffset": -100, "byteLength": 148}])
    assert refusal(glb(document, CORNERS.tobytes())).code == "unreadable_file"


@pytest.mark.promise("R3")
def test_what_follows_after_the_numbers_does_not_belong_to_them() -> None:
    document = square(bufferViews=[{"buffer": 0, "byteLength": 52}])
    data = glb(document, CORNERS.tobytes()) + b"more"
    assert refusal(data).code == "unreadable_file"
    only_words = glb({"nodes": []})[:-8]
    for ending in (b"", b"1234567"):
        assert Container(only_words + ending).json["nodes"] == []


def test_a_material_without_a_colour_is_white() -> None:
    document = square(primitive={"material": 0}, materials=[{}])
    assert read_glb(glb(document, CORNERS.tobytes()))[0].part.material == Material()


@pytest.mark.parametrize(
    ("mode", "becomes"), [("RGB", "RGB"), ("L", "RGB"), ("RGBA", "RGBA"), ("LA", "RGBA")]
)
def test_pictures_have_three_colours_and_only_if_needed_transparency(mode: str, becomes: str) -> None:
    file = with_picture(packed(Image.new(mode, (4, 4))), {"source": 0})
    texture = read_glb(file)[0].part.material.texture
    assert texture is not None
    assert texture.mode == becomes


@pytest.mark.promise("R3")
def test_only_the_kinds_of_pictures_that_the_format_allows_are_opened() -> None:
    assert (
        refusal(with_picture(packed(Image.new("RGB", (4, 4)), "GIF"), {"source": 0})).code
        == "unreadable_file"
    )


@pytest.mark.promise("R4")
def test_a_picture_may_have_exactly_the_most_dots(monkeypatch: pytest.MonkeyPatch) -> None:
    file = with_picture(packed(Image.new("RGB", (4, 5))), {"source": 0})
    monkeypatch.setattr(glb_looks, "MOST_PIXELS", 20)
    assert read_glb(file)
    monkeypatch.setattr(glb_looks, "MOST_PIXELS", 19)
    assert refusal(file).code == "picture_too_large"


def test_a_picture_is_turned_the_way_the_format_says() -> None:
    """A quarter turn, after stretching and before moving."""
    transform = {"rotation": np.pi / 2, "scale": [2, 3], "offset": [10, 20]}
    apply = _texture_transform({"extensions": {"KHR_texture_transform": transform}})
    assert apply(np.array([[1.0, 0], [0, 1]])) == pytest.approx(np.array([[10, 18], [13, 20]]))


@pytest.mark.promise("R3")
def test_an_object_moved_beyond_all_numbers_is_refused() -> None:
    nodes = [{"children": [1], "scale": [1e200] * 3}, {"mesh": 0, "scale": [1e200] * 3}]
    assert (
        refusal(glb(square(nodes=nodes, scenes=[{"nodes": [0]}]), CORNERS.tobytes())).code
        == "unreadable_file"
    )


@pytest.mark.promise("R4")
def test_a_refusal_says_what_to_do(monkeypatch: pytest.MonkeyPatch) -> None:
    needed = refusal(glb(square(extensionsRequired=["KHR_b", "KHR_a"]), CORNERS.tobytes()))
    assert needed.message.startswith("The file uses KHR_a, KHR_b, which Wellspace cannot read. Switch it off")
    monkeypatch.setattr(glb_read, "MOST_TRIANGLES", 1)
    assert "Reduce it in your 3D program" in refusal(glb(square(), CORNERS.tobytes())).message
    three = as_glb(Scene([], [Copies(block((0, 0, 0), (1, 1, 1)), np.ones((3, 5)))]))
    monkeypatch.setattr(glb_read, "MOST_TRIANGLES", 99)
    monkeypatch.setattr(glb_read, "MOST_NODES", 3)
    assert len(read_glb(three)) == 3
    monkeypatch.setattr(glb_read, "MOST_NODES", 2)
    assert refusal(three).message.endswith("Join them and try again.")
