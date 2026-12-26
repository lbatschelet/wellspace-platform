"""Files that are damaged, too large, or point outside themselves."""

import copy
import json
import struct
from collections.abc import Iterator
from contextlib import suppress
from dataclasses import replace
from typing import Any

import numpy as np
import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st
from PIL import Image

from tests.builders import as_glb, block, picture
from tests.glbs import CORNERS, glb, packed, square, with_picture
from wellspace_worker import glb_looks, glb_read
from wellspace_worker.glb_container import CHUNK_HEADER
from wellspace_worker.glb_read import read_glb
from wellspace_worker.problems import Refused
from wellspace_worker.scene import Copies, Material, Scene

OUTSIDE = [
    square(buffers=[{"byteLength": 48, "uri": "https://example.com/spy.bin"}]),
    square(
        primitive={"material": 0},
        materials=[{"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}}],
        textures=[{"source": 0}],
        images=[{"uri": "file:///etc/passwd"}],
    ),
]


@pytest.mark.promise("R2", "C3", "C6")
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


@pytest.mark.promise("R3")
@pytest.mark.parametrize("name", BROKEN)
def test_a_damaged_file_is_refused_and_never_crashes(name: str) -> None:
    with pytest.raises(Refused, match="could not be read"):
        read_glb(glb(BROKEN[name], CORNERS.tobytes()))


@pytest.mark.promise("R3")
def test_a_corner_that_does_not_exist_is_refused() -> None:
    document = square(mode=4, primitive={"indices": 1})
    document["accessors"].append({"bufferView": 1, "componentType": 5123, "type": "SCALAR", "count": 3})
    document["bufferViews"].append({"buffer": 0, "byteOffset": 48, "byteLength": 6})
    binary = CORNERS.tobytes() + np.array([0, 1, 99, 0], dtype="<u2").tobytes()
    with pytest.raises(Refused, match="could not be read"):
        read_glb(glb(document, binary))


@pytest.mark.promise("R3")
@pytest.mark.parametrize("cut", [0, 10, 20, 200, 900])
def test_a_file_cut_short_is_refused(cut: int) -> None:
    whole = as_glb(Scene([block((0, 0, 0), (1, 1, 1), Material(texture=None))]))
    with pytest.raises(Refused):
        read_glb(whole[:cut])


def refused(data: bytes) -> str:
    with pytest.raises(Refused) as refusal:
        read_glb(data)
    return refusal.value.code


@pytest.mark.promise("R4")
def test_too_much_is_refused_with_its_own_advice(monkeypatch: pytest.MonkeyPatch) -> None:
    endless = square(nodes=[{"children": [0]}], scenes=[{"nodes": [0]}])
    assert refused(glb(endless, CORNERS.tobytes())) == "too_many_objects"
    assert (
        refused(with_picture(packed(Image.new("1", (20_000, 10_000))), {"source": 0})) == "picture_too_large"
    )
    monkeypatch.setattr(glb_looks, "MOST_PIXELS", 15)
    assert refused(with_picture(packed(Image.new("RGB", (4, 4))), {"source": 0})) == "picture_too_large"
    monkeypatch.setattr(glb_read, "MOST_TRIANGLES", 1)
    assert refused(glb(square(), CORNERS.tobytes())) == "model_too_detailed"
    monkeypatch.setattr(glb_read, "MOST_NODES", 1)
    many = Scene([], [Copies(block((0, 0, 0), (1, 2, 3)), np.ones((2, 5)))])
    assert refused(as_glb(many)) == "too_many_objects"


@pytest.mark.promise("R3")
def test_other_containers_and_ways_of_packing_are_refused() -> None:
    good = glb(square(), CORNERS.tobytes())
    assert refused(good.replace(b"glTF\x02", b"glTF\x01")) == "unreadable_file"
    assert refused(good.replace(b"JSON", b"NOSJ")) == "unreadable_file"
    packing = {"filter": "OCTAHEDRAL", "buffer": 0, "byteLength": 48}
    view = {"buffer": 0, "byteLength": 48, "extensions": {"EXT_meshopt_compression": packing}}
    assert refused(glb(square(bufferViews=[view]), CORNERS.tobytes())) == "unsupported_feature"
    only_described = glb(square())[:-CHUNK_HEADER]
    assert refused(only_described) == "unreadable_file"
    nowhere = CORNERS.copy()
    nowhere[0, 0] = np.nan
    assert refused(glb(square(), nowhere.tobytes())) == "unreadable_file"


def ways(value: Any, way: tuple[Any, ...] = ()) -> Iterator[tuple[Any, ...]]:
    """The way to everything inside a description."""
    inside = value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ()
    for key, below in inside:
        yield (*way, key)
        yield from ways(below, (*way, key))


def with_everything() -> tuple[dict[str, Any], bytes]:
    """A file with a picture, directions and copies: its description, and the rest."""
    cube = block((0, 0, 0), (1, 1, 1), Material(texture=picture(8)))
    whole = replace(cube, normals=np.eye(3)[np.zeros(8, int)], uvs=np.zeros((8, 2)))
    data = as_glb(Scene([whole], [Copies(block((0, 0, 0), (1, 1, 1)), np.ones((2, 5)))]))
    (length,) = struct.unpack_from("<I", data, 12)
    return json.loads(data[20 : 20 + length]), data[28 + length :]


WHOLE, REST = with_everything()
ODD: list[Any] = [None, -1, 0, 3, 1e400, 10**30, 1.5, "x", [], {}, [1], True]


@pytest.mark.promise("R3")
@settings(max_examples=300, deadline=None)
@given(st.sampled_from(list(ways(WHOLE))), st.sampled_from(ODD))
@example(("bufferViews", 0), None)
@example(("nodes", 0, "scale", 0), 1e400)
def test_a_file_with_any_part_replaced_is_read_or_refused(way: tuple[Any, ...], odd: Any) -> None:
    document = copy.deepcopy(WHOLE)
    around = document
    for key in way[:-1]:
        around = around[key]
    around[way[-1]] = odd
    with suppress(Refused):
        read_glb(glb(document, REST))
