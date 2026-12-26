"""Reading files as other programs write them."""

import io

import DracoPy
import meshoptimizer
import numpy as np
import pytest
from PIL import Image

from tests.builders import CUBE_FACES, as_glb, block, picture
from tests.glbs import CORNERS, added, glb, packed, square, with_picture
from wellspace_worker.glb_read import read_glb
from wellspace_worker.problems import Refused
from wellspace_worker.scene import Copies, Part, Scene


def surface(part: Part) -> float:
    a, b, c = np.moveaxis(part.positions[part.faces], 1, 0)
    return float(np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() / 2)


@pytest.mark.promise("R1")
def test_a_fan_covers_the_square() -> None:
    (mesh,) = read_glb(glb(square(mode=6), CORNERS.tobytes()))
    assert surface(mesh.part) == pytest.approx(1)


@pytest.mark.promise("R1")
def test_a_strip_covers_the_square() -> None:
    (mesh,) = read_glb(glb(square(), CORNERS[[0, 1, 3, 2]].tobytes()))
    assert surface(mesh.part) == pytest.approx(1)
    a, b, c = np.moveaxis(mesh.part.positions[mesh.part.faces], 1, 0)
    assert (np.cross(b - a, c - a)[:, 2] > 0).all()


@pytest.mark.promise("R1")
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


@pytest.mark.promise("R1")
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


@pytest.mark.promise("R1")
@pytest.mark.parametrize("indices", ["", "<u1", "<u2", "<u4", "sequence"])
def test_a_list_of_triangles_covers_the_square(indices: str) -> None:
    order = np.array([0, 1, 2, 0, 2, 3])
    binary = (CORNERS if indices else CORNERS[order]).tobytes()
    document = square(mode=4)
    document["bufferViews"][0]["byteLength"] = len(binary)
    document["accessors"][0]["count"] = len(binary) // 12
    if indices:
        extensions = {}
        data = b"" if indices == "sequence" else order.astype(indices).tobytes()
        if indices == "sequence":
            data = meshoptimizer.encode_index_sequence(order.astype(np.uint32), 6, 4)
            place = {"buffer": 0, "byteOffset": len(binary), "byteLength": len(data)}
            extensions = {
                "EXT_meshopt_compression": {**place, "byteStride": 2, "count": 6, "mode": "INDICES"}
            }
        view, binary = added(document, binary, data, extensions=extensions)
        kind = {"<u1": 5121, "<u4": 5125}.get(indices, 5123)
        accessor = {"bufferView": view, "componentType": kind, "type": "SCALAR", "count": 6}
        document["accessors"].append(accessor)
        document["meshes"][0]["primitives"][0]["indices"] = 1
    (mesh,) = read_glb(glb(document, binary))
    assert mesh.part.positions[mesh.part.faces].reshape(-1, 3) == pytest.approx(CORNERS[order])


@pytest.mark.promise("R1")
def test_columns_that_share_their_rows_are_told_apart() -> None:
    """Corner, colour and the number of the building stand side by side, as small whole numbers."""
    row = np.dtype([("place", "<i2", 4), ("color", "u1", 4), ("house", "<f4")])
    rows = np.zeros(4, row)
    rows["place"][:, :3] = CORNERS * 32767
    rows["color"] = [255, 0, 51, 255]
    rows["house"] = [7, 7, 8, 8]
    columns = ((5122, "VEC3", 0, True), (5121, "VEC4", 8, True), (5126, "SCALAR", 12, False))
    document = square(
        mode=6,
        primitive={"attributes": {"POSITION": 0, "COLOR_0": 1, "_BATCHID": 2}},
        bufferViews=[{"buffer": 0, "byteLength": rows.nbytes, "byteStride": row.itemsize}],
        accessors=[
            {"bufferView": 0, "byteOffset": start, "componentType": kind, "type": shape, "count": 4}
            | ({"normalized": True} if share else {})
            for kind, shape, start, share in columns
        ],
    )
    (mesh,) = read_glb(glb(document, rows.tobytes()))
    assert mesh.part.positions == pytest.approx(CORNERS)
    assert mesh.part.colors == pytest.approx(np.tile([1, 0, 0.2, 1], (4, 1)))
    assert mesh.batch is not None
    assert mesh.batch.tolist() == [7, 7, 8, 8]


@pytest.mark.promise("R1")
def test_copies_stand_where_the_file_puts_them() -> None:
    places = np.array([[0, 0, 0, 1, 1, 0], [10, 5, 1, 2, 3, np.pi / 2]])
    found = read_glb(as_glb(Scene([], [Copies(block((0, 0, 0), (1, 2, 3)), places)])))
    boxes = np.array([[m.part.positions.min(axis=0), m.part.positions.max(axis=0)] for m in found])
    # The file has y up: north is -z.
    expected = np.array([[[0, 0, -2], [1, 3, 0]], [[6, 1, -7], [10, 10, -5]]])
    assert boxes == pytest.approx(expected, abs=1e-5)


def test_an_object_without_size_is_left_out() -> None:
    nodes = [{"mesh": 0}, {"mesh": 0, "scale": [0, 0, 0]}]
    assert len(read_glb(glb(square(mode=6, nodes=nodes), CORNERS.tobytes()))) == 1


def test_a_material_says_how_its_picture_is_drawn() -> None:
    see_through = packed(Image.new("RGBA", (4, 4), (1, 2, 3, 0)), "WEBP")
    webp = {"extensions": {"EXT_texture_webp": {"source": 0}}}
    (mesh,) = read_glb(with_picture(see_through, webp, alphaMode="MASK"))
    material = mesh.part.material
    assert (material.cutout, material.transparent, material.lit) == (True, False, True)
    assert material.texture is not None
    assert material.texture.mode == "RGBA"
    (plain,) = read_glb(with_picture(b"", {}, alphaMode="BLEND"))
    assert plain.part.material.texture is None
    assert plain.part.material.transparent


def test_parts_with_the_same_picture_share_it() -> None:
    document = square(
        mode=6,
        materials=[
            {"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "baseColorFactor": [n, 1, 1, 1]}}
            for n in (0, 1)
        ],
        textures=[{"source": 0}],
        images=[{"bufferView": 1}],
    )
    (drawn,) = document["meshes"][0]["primitives"]
    document["meshes"][0]["primitives"] = [{**drawn, "material": 0}, {**drawn, "material": 1}]
    _, binary = added(document, CORNERS.tobytes(), packed(picture(8)))
    first, second = (mesh.part.material.texture for mesh in read_glb(glb(document, binary)))
    assert first is second is not None
