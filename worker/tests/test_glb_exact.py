"""The file that phones load, part by part, against the format's own words."""

import io
import json
import struct
from dataclasses import replace
from typing import Any

import numpy as np
import pytest
from PIL import Image

from tests.builders import as_glb, block, picture
from wellspace_worker.scene import Material, Part, Scene

MESHOPT = "EXT_meshopt_compression"
CORNERS = np.array([[0, 0, 0], [2, 0, 0], [2, 4, 0], [0, 4, 1.0]])
PLATE = Part(CORNERS, np.array([[0, 1, 2], [0, 2, 3]]), uvs=CORNERS[:, :2] / 4)


def opened(scene: Scene) -> tuple[dict[str, Any], bytes]:
    data = as_glb(scene)
    assert struct.unpack_from("<4sII", data) == (b"glTF", 2, len(data))
    (length, kind) = struct.unpack_from("<I4s", data, 12)
    (rest, second) = struct.unpack_from("<I4s", data, 20 + length)
    assert (kind, second, len(data)) == (b"JSON", b"BIN\0", 28 + length + rest)
    assert (length % 4, rest % 4) == (0, 0)
    return json.loads(data[20 : 20 + length]), data[28 + length :]


def papered(image: Image.Image) -> Part:
    return replace(PLATE, material=Material(texture=image, lit=False))


@pytest.mark.promise("R5")
def test_pictures_are_stored_once_and_found_by_every_part() -> None:
    first, second = picture(16), picture(32)
    document, data = opened(Scene([papered(first), papered(second), papered(first)]))
    assert document["images"] == [
        {"bufferView": views, "mimeType": "image/webp"} for views in _views_of_pictures(document)
    ]
    assert document["samplers"] == [{}]
    assert document["textures"] == [
        {"sampler": 0, "extensions": {"EXT_texture_webp": {"source": number}}} for number in (0, 1)
    ]
    used = [each["pbrMetallicRoughness"]["baseColorTexture"]["index"] for each in document["materials"]]
    assert used == [0, 1, 0]
    for view, image in zip(_views_of_pictures(document), (first, second), strict=True):
        place = document["bufferViews"][view]
        assert (place["buffer"], place["byteOffset"] % 4) == (0, 0)
        stored = data[place["byteOffset"] :][: place["byteLength"]]
        file = io.BytesIO()
        image.save(file, "WEBP", quality=78, method=4)
        assert stored == file.getvalue()


def _views_of_pictures(document: dict[str, Any]) -> list[int]:
    return [number for number, view in enumerate(document["bufferViews"]) if "target" not in view]


@pytest.mark.promise("R5")
def test_every_number_says_how_it_is_stored() -> None:
    colors = np.tile([[1, 0.5, 0, 1.0]], (4, 1))
    painted = replace(PLATE, normals=np.tile([0, 0, 1.0], (4, 1)), colors=colors, uvs=None)
    document, _ = opened(Scene([painted]))
    assert document["accessors"] == [
        # y is up in the file, and z points to the south.
        {
            "bufferView": 0,
            "componentType": 5123,
            "type": "VEC3",
            "count": 4,
            "min": [0, 0, 0],
            "max": [32768, 16384, 65535],
        },
        {"bufferView": 1, "componentType": 5120, "type": "VEC3", "count": 4, "normalized": True},
        {"bufferView": 2, "componentType": 5121, "type": "VEC4", "count": 4, "normalized": True},
        {"bufferView": 3, "componentType": 5123, "type": "SCALAR", "count": 6},
    ]
    assert document["nodes"] == [{"mesh": 0, "translation": [0, 0, -4], "scale": [4 / 65535] * 3}]
    assert document["meshes"] == [
        {
            "primitives": [
                {"attributes": {"POSITION": 0, "NORMAL": 1, "COLOR_0": 2}, "indices": 3, "material": 0}
            ]
        }
    ]
    assert document["materials"] == [
        {
            "pbrMetallicRoughness": {"metallicFactor": 0, "baseColorFactor": [1, 1, 1, 1]},
            "doubleSided": True,
        }
    ]
    needed = ["EXT_meshopt_compression", "KHR_mesh_quantization"]
    assert (document["extensionsUsed"], document["extensionsRequired"]) == (needed, needed)
    assert (document["asset"], document["scene"]) == ({"version": "2.0", "generator": "Wellspace"}, 0)
    assert document["scenes"] == [{"nodes": [0]}]


@pytest.mark.promise("R5")
def test_the_parts_of_a_file_lie_one_after_the_other() -> None:
    document, data = opened(Scene([papered(picture(8)), block((0, 0, 0), (1, 1, 1))]))
    views = [view for view in document["bufferViews"] if "target" in view]
    strides = [(8, 4, 34962), (8, 4, 34962), (2, 6, 34963), (8, 8, 34962), (2, 36, 34963)]
    assert len(views) == len(strides)
    start = 0
    for view, (stride, count, target) in zip(views, strides, strict=True):
        packed = view["extensions"][MESHOPT]
        assert packed["buffer"] == packed["byteOffset"] % 4 == 0
        assert (packed["byteStride"], packed["count"]) == (stride, count)
        assert packed["mode"] == ("TRIANGLES" if target == 34963 else "ATTRIBUTES")
        assert view["target"] == target
        assert view.get("byteStride") == (None if target == 34963 else stride)
        assert (view["buffer"], view["byteOffset"], view["byteLength"]) == (1, start, stride * count)
        start += stride * count
    assert document["buffers"] == [
        {"byteLength": len(data)},
        {"byteLength": start, "extensions": {MESHOPT: {"fallback": True}}},
    ]
    spots = document["accessors"][1]
    assert spots == {
        "bufferView": 1,
        "componentType": 5126,
        "type": "VEC2",
        "count": 4,
        "min": [0, 0],
        "max": [0.5, 1],
    }


@pytest.mark.promise("R5")
def test_an_empty_scene_is_still_a_file() -> None:
    document, data = opened(Scene([]))
    assert document == {
        "asset": {"version": "2.0", "generator": "Wellspace"},
        "scene": 0,
        "scenes": [{"nodes": []}],
        "buffers": [{"byteLength": 0}],
    }
    assert data == b""
