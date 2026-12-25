"""Reading files as other programs write them."""

import io
import json
import struct
from typing import Any

import DracoPy
import numpy as np
import pytest

from tests.builders import CUBE_FACES, as_glb, block, picture
from wellspace_worker.glb_read import read_glb
from wellspace_worker.problems import Refused
from wellspace_worker.scene import Material, Part, Scene

CORNERS = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], dtype="<f4")


def glb(document: dict[str, Any], binary: bytes = b"") -> bytes:
    text = json.dumps({"asset": {"version": "2.0"}, **document}).encode()
    text += b" " * (-len(text) % 4)
    chunks = (
        struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(binary), b"BIN\0") + binary
    )
    return struct.pack("<4sII", b"glTF", 2, 12 + len(chunks)) + chunks


def square(**changes: Any) -> dict[str, Any]:
    """A square of four corners, drawn as asked."""
    primitive = {"attributes": {"POSITION": 0}, "mode": changes.pop("mode", 5)}
    primitive |= changes.pop("primitive", {})
    return {
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [primitive]}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "type": "VEC3", "count": 4}],
        "bufferViews": [{"buffer": 0, "byteLength": 48}],
        "buffers": [{"byteLength": 48}],
        **changes,
    }


def surface(part: Part) -> float:
    a, b, c = np.moveaxis(part.positions[part.faces], 1, 0)
    return float(np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() / 2)


def test_a_fan_covers_the_square() -> None:
    (mesh,) = read_glb(glb(square(mode=6), CORNERS.tobytes()))
    assert surface(mesh.part) == pytest.approx(1)


def test_a_strip_covers_the_square() -> None:
    (mesh,) = read_glb(glb(square(), CORNERS[[0, 1, 3, 2]].tobytes()))
    assert surface(mesh.part) == pytest.approx(1)
    a, b, c = np.moveaxis(mesh.part.positions[mesh.part.faces], 1, 0)
    assert (np.cross(b - a, c - a)[:, 2] > 0).all()


def test_nodes_move_turn_and_stretch_what_is_inside_them() -> None:
    half = np.sqrt(0.5)
    nodes = [
        {"children": [1], "translation": [10, 0, 0]},
        {"mesh": 0, "rotation": [0, 0, half, half], "scale": [2, 2, 2]},
        {"mesh": 0, "matrix": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 5, 1]},
    ]
    document = square(mode=6, nodes=nodes, scenes=[{"nodes": [0, 2]}])
    lifted, moved = sorted(
        read_glb(glb(document, CORNERS.tobytes())), key=lambda m: -m.part.positions[:, 2].max()
    )
    assert moved.part.positions == pytest.approx(np.array([[10, 0, 0], [10, 2, 0], [8, 2, 0], [8, 0, 0]]))
    assert lifted.part.positions[:, 2] == pytest.approx(5)


def test_lines_are_left_out() -> None:
    with pytest.raises(Refused, match="no surfaces"):
        read_glb(glb(square(mode=1), CORNERS.tobytes()))


def test_draco_files_are_read() -> None:
    points = block((0, 0, 0), (2, 3, 4)).positions.astype(np.float32)
    packed = DracoPy.encode(points, np.array(CUBE_FACES, dtype=np.uint32), quantization_bits=16)
    draco = {"KHR_draco_mesh_compression": {"bufferView": 0, "attributes": {"POSITION": 0}}}
    document = square(mode=4, primitive={"extensions": draco, "indices": 0})
    document["bufferViews"] = [{"buffer": 0, "byteLength": len(packed)}]
    (mesh,) = read_glb(glb(document, packed))
    assert surface(mesh.part) == pytest.approx(52, rel=1e-3)


def test_corner_colours_multiply_with_the_material() -> None:
    colors = np.tile([0.5, 1.0, 1.0, 1.0], (8, 1))
    part = block((0, 0, 0), (1, 1, 1))
    painted = Part(part.positions, part.faces, colors=colors)
    (mesh,) = read_glb(as_glb(Scene([painted])))
    assert mesh.part.colors is not None
    assert mesh.part.colors[0] == pytest.approx([0.5, 1, 1, 1], abs=0.01)


def test_a_moved_picture_ends_up_where_the_file_says() -> None:
    file = io.BytesIO()
    picture(8).save(file, "PNG")
    image = file.getvalue()
    uvs = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], dtype="<f4")
    binary = CORNERS.tobytes() + uvs.tobytes() + image
    move = {"KHR_texture_transform": {"offset": [0.5, 0], "scale": [2, 2]}}
    document = square(
        mode=6,
        primitive={"attributes": {"POSITION": 0, "TEXCOORD_0": 1}, "material": 0},
        materials=[{"pbrMetallicRoughness": {"baseColorTexture": {"index": 0, "extensions": move}}}],
        textures=[{"source": 0}],
        images=[{"bufferView": 2, "mimeType": "image/png"}],
    )
    document["accessors"].append({"bufferView": 1, "componentType": 5126, "type": "VEC2", "count": 4})
    document["bufferViews"] += [
        {"buffer": 0, "byteOffset": 48, "byteLength": 32},
        {"buffer": 0, "byteOffset": 80, "byteLength": len(image)},
    ]
    (mesh,) = read_glb(glb(document, binary))
    assert mesh.part.uvs == pytest.approx(np.array([[0.5, 0], [2.5, 0], [2.5, 2], [0.5, 2]]))
    assert mesh.part.material.texture is not None
    assert mesh.part.material.texture.size == (8, 8)


OUTSIDE = [
    square(buffers=[{"byteLength": 48, "uri": "https://example.com/spy.bin"}]),
    square(
        primitive={"material": 0},
        materials=[{"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}}],
        textures=[{"source": 0}],
        images=[{"uri": "file:///etc/passwd"}],
    ),
]


@pytest.mark.promise("C3", "C6")
@pytest.mark.parametrize("document", OUTSIDE, ids=["shape", "picture"])
def test_a_file_may_not_point_outside_itself(document: dict[str, Any]) -> None:
    with pytest.raises(Refused, match="one single GLB file") as refusal:
        read_glb(glb(document, CORNERS.tobytes()))
    assert refusal.value.code == "files_missing"


BROKEN = {
    "too short": square(bufferViews=[{"buffer": 0, "byteLength": 4800}]),
    "missing corner": square(primitive={"indices": 1}, mode=4),
    "wrong kind": square(accessors=[{"bufferView": 0, "componentType": 1, "type": "VEC3", "count": 4}]),
    "too many corners": square(
        accessors=[{"bufferView": 0, "componentType": 5126, "type": "VEC3", "count": 9}]
    ),
    "sparse": square(accessors=[{"componentType": 5126, "type": "VEC3", "count": 4, "sparse": {}}]),
}


@pytest.mark.parametrize("name", BROKEN)
def test_a_damaged_file_is_refused_and_never_crashes(name: str) -> None:
    with pytest.raises(Refused, match="could not be read"):
        read_glb(glb(BROKEN[name], CORNERS.tobytes()))


def test_a_corner_that_does_not_exist_is_refused() -> None:
    document = square(mode=4, primitive={"indices": 1})
    document["accessors"].append({"bufferView": 1, "componentType": 5123, "type": "SCALAR", "count": 3})
    document["bufferViews"].append({"buffer": 0, "byteOffset": 48, "byteLength": 6})
    binary = CORNERS.tobytes() + np.array([0, 1, 99, 0], dtype="<u2").tobytes()
    with pytest.raises(Refused, match="could not be read"):
        read_glb(glb(document, binary))


@pytest.mark.parametrize("cut", [0, 10, 20, 200, 900])
def test_a_file_cut_short_is_refused(cut: int) -> None:
    whole = as_glb(Scene([block((0, 0, 0), (1, 1, 1), Material(texture=None))]))
    with pytest.raises(Refused):
        read_glb(whole[:cut])
