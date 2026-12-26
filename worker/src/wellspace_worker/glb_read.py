"""Reads GLB files: triangles, plain colours, one picture per material. Everything else is left out.

Files come from strangers. A file may not point to anything outside itself.
"""

import io
import json
import struct
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

import DracoPy
import meshoptimizer
import numpy as np
from PIL import Image

from wellspace_worker.problems import Refused
from wellspace_worker.scene import Floats, Ints, Material, Part, unit

HEADER, CHUNK_HEADER = 12, 8
MOST_TRIANGLES = 5_000_000
MOST_NODES = 200_000
MOST_PIXELS = 8192 * 8192
TRIANGLES, STRIP, FAN = 4, 5, 6
SHAPES = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
KINDS: dict[int, type[np.number[Any]]] = {
    5120: np.int8,
    5121: np.uint8,
    5122: np.int16,
    5123: np.uint16,
    5125: np.uint32,
    5126: np.float32,
}
INSTANCING = "EXT_mesh_gpu_instancing"
UNDERSTOOD = {
    INSTANCING,
    "EXT_meshopt_compression",
    "EXT_texture_webp",
    "KHR_draco_mesh_compression",
    "KHR_materials_unlit",
    "KHR_mesh_quantization",
    "KHR_texture_transform",
}
HARMLESS = ("KHR_materials_",)

UNREADABLE = "The file could not be read. Export it again as GLB (binary glTF 2.0) and upload it once more."


@dataclass(frozen=True)
class Mesh:
    """A part together with the extra column a map source uses to say which building a corner belongs to."""

    part: Part
    batch: Ints | None = None


def read_glb(data: bytes) -> list[Mesh]:
    """All triangles of the file, where the file's own nodes put them, in the file's own axes."""
    try:
        return _File(data).meshes()
    except (KeyError, IndexError, ValueError, TypeError, struct.error, OSError, RuntimeError) as error:
        raise Refused("unreadable_file", UNREADABLE) from error


class _File:
    def __init__(self, data: bytes) -> None:
        self.json, self.binary = _chunks(data)
        self._check_extensions()
        self.pictures: dict[int, Image.Image] = {}
        self.triangles = 0

    def meshes(self) -> list[Mesh]:
        found = [
            Mesh(mesh.part.moved(matrix), mesh.batch)
            for number, matrix in self._placed_meshes()
            for primitive in self.json["meshes"][number]["primitives"]
            if (mesh := self._primitive(primitive)) is not None
        ]
        if not found:
            raise Refused(
                "empty_model", "The file contains no surfaces. Check what you selected for the export."
            )
        return found

    def _check_extensions(self) -> None:
        missing = [
            name
            for name in self.json.get("extensionsRequired", [])
            if name not in UNDERSTOOD and not name.startswith(HARMLESS)
        ]
        if missing:
            raise Refused(
                "unsupported_feature",
                f"The file uses {', '.join(sorted(missing))}, which Wellspace cannot read. "
                "Switch it off in the export settings and upload the file again.",
            )

    # Nodes

    def _placed_meshes(self) -> Iterator[tuple[int, Floats]]:
        nodes = self.json.get("nodes", [])
        scenes = self.json.get("scenes")
        roots = scenes[self.json.get("scene", 0)].get("nodes", []) if scenes else range(len(nodes))
        waiting = [(number, np.eye(4)) for number in roots]
        visited = 0
        while waiting:
            visited += 1
            if visited > MOST_NODES:
                raise Refused(
                    "too_many_objects", "The model has too many separate objects. Join them and try again."
                )
            number, above = waiting.pop()
            node = nodes[number]
            matrix = above @ _node_matrix(node)
            if "mesh" in node:
                copies = self._copies(node.get("extensions", {}).get(INSTANCING))
                visited += len(copies)
                yield from ((node["mesh"], matrix @ copy) for copy in copies)
            waiting += [(child, matrix) for child in node.get("children", [])]

    def _copies(self, extension: dict[str, Any] | None) -> list[Floats]:
        """Where the copies of a mesh stand that is drawn many times. Otherwise once, in place."""
        if extension is None:
            return [np.eye(4)]
        attributes = extension["attributes"].items()
        columns = {name.lower(): self._accessor(number).tolist() for name, number in attributes}
        count = max(len(column) for column in columns.values())
        if count > MOST_NODES:
            raise ValueError("Too many copies")
        return [_node_matrix({name: column[i] for name, column in columns.items()}) for i in range(count)]

    # Triangles

    def _primitive(self, primitive: dict[str, Any]) -> Mesh | None:
        mode = primitive.get("mode", TRIANGLES)
        if mode not in {TRIANGLES, STRIP, FAN}:
            return None
        columns, indices = self._columns(primitive)
        positions = columns["POSITION"].astype(np.float64)
        if indices is None:
            indices = np.arange(len(positions))
        faces = _as_triangles(indices.astype(np.int64).reshape(-1), mode)
        self._count(faces, positions)
        material, transform = self._material(primitive.get("material"))
        uvs = columns.get("TEXCOORD_0")
        normals = columns.get("NORMAL")
        part = Part(
            positions=positions,
            faces=faces,
            material=material,
            normals=None if normals is None else unit(normals.astype(np.float64)),
            uvs=None if uvs is None or material.texture is None else transform(uvs.astype(np.float64)),
            colors=_colors(columns.get("COLOR_0"), material),
        )
        batch = columns.get("_BATCHID")
        return Mesh(part, None if batch is None else np.rint(batch).astype(np.int64).reshape(-1))

    def _count(self, faces: Ints, positions: Floats) -> None:
        self.triangles += len(faces)
        if self.triangles > MOST_TRIANGLES:
            raise Refused(
                "model_too_detailed",
                f"The model has more than {MOST_TRIANGLES // 1_000_000} million triangles. "
                "Reduce it in your 3D program (often called decimate) and upload it again.",
            )
        if len(faces) and (faces.min() < 0 or faces.max() >= len(positions)):
            raise ValueError("A triangle uses a corner that does not exist")
        if not np.isfinite(positions).all():
            raise ValueError("A corner has no position")

    def _columns(self, primitive: dict[str, Any]) -> tuple[dict[str, Any], Any]:
        draco = primitive.get("extensions", {}).get("KHR_draco_mesh_compression")
        if draco is not None:
            return self._draco(draco)
        columns = {name: self._accessor(number) for name, number in primitive["attributes"].items()}
        indices = primitive.get("indices")
        return columns, None if indices is None else self._accessor(indices)

    def _draco(self, extension: dict[str, Any]) -> tuple[dict[str, Any], Any]:
        mesh = DracoPy.decode(bytes(self._view(extension["bufferView"])))
        values = {attribute["unique_id"]: attribute["data"] for attribute in mesh.attributes}
        columns = {name: np.asarray(values[number]) for name, number in extension["attributes"].items()}
        corners = len(columns["POSITION"])
        return {name: column.reshape(corners, -1) for name, column in columns.items()}, np.asarray(mesh.faces)

    # Numbers

    def _accessor(self, number: int) -> Any:
        accessor = self.json["accessors"][number]
        if "sparse" in accessor:
            raise ValueError("Sparse accessors are not supported")
        width, kind = SHAPES[accessor["type"]], np.dtype(KINDS[accessor["componentType"]])
        view = self.json["bufferViews"][accessor["bufferView"]]
        stride = view.get("byteStride", width * kind.itemsize)
        values = np.ndarray(
            (accessor["count"], width),
            kind.newbyteorder("<"),
            self._view(accessor["bufferView"]),
            accessor.get("byteOffset", 0),
            (stride, kind.itemsize),
        )
        if accessor.get("normalized"):
            return np.maximum(values / float(np.iinfo(kind).max), -1)
        return values

    def _view(self, number: int) -> bytes:
        view = self.json["bufferViews"][number]
        packed = view.get("extensions", {}).get("EXT_meshopt_compression")
        if packed is None:
            return self._slice(view)
        return _unpack(packed, self._slice(packed))

    def _slice(self, view: dict[str, Any]) -> bytes:
        start, length = view.get("byteOffset", 0), view["byteLength"]
        if "uri" in self.json["buffers"][view["buffer"]] or view["buffer"] != 0:
            raise _outside()
        if start < 0 or length < 0 or start + length > len(self.binary):
            raise ValueError("The file is shorter than it says")
        return self.binary[start : start + length]

    # Looks

    def _material(self, number: int | None) -> tuple[Material, Callable[[Floats], Floats]]:
        document = {} if number is None else self.json["materials"][number]
        surface = document.get("pbrMetallicRoughness", {})
        reference = surface.get("baseColorTexture")
        r, g, b, a = surface.get("baseColorFactor", (1, 1, 1, 1))
        material = Material(
            color=(r, g, b, a),
            texture=None if reference is None else self._texture(reference["index"]),
            transparent=document.get("alphaMode") == "BLEND",
            cutout=document.get("alphaMode") == "MASK",
            lit="KHR_materials_unlit" not in document.get("extensions", {}),
        )
        return material, _texture_transform(reference or {})

    def _texture(self, number: int) -> Image.Image | None:
        texture = self.json["textures"][number]
        webp = texture.get("extensions", {}).get("EXT_texture_webp", {})
        source = webp.get("source", texture.get("source"))
        if source is None:
            return None
        if source not in self.pictures:
            self.pictures[source] = self._picture(self.json["images"][source])
        return self.pictures[source]

    def _picture(self, image: dict[str, Any]) -> Image.Image:
        if "uri" in image:
            raise _outside()
        picture = Image.open(io.BytesIO(self._view(image["bufferView"])), formats=("JPEG", "PNG", "WEBP"))
        if picture.width * picture.height > MOST_PIXELS:
            raise Refused(
                "picture_too_large",
                "A picture in the model is larger than 8192 by 8192 pixels. Make it smaller.",
            )
        return picture.convert("RGBA" if picture.has_transparency_data else "RGB")


def _outside() -> Refused:
    return Refused(
        "files_missing",
        "The model refers to files that are not part of it. "
        "Export it as one single GLB file, with pictures included.",
    )


def _chunks(data: bytes) -> tuple[dict[str, Any], bytes]:
    magic, version, _ = struct.unpack_from("<4sII", data)
    if magic != b"glTF" or version != 2:  # noqa: PLR2004 - the format's only version
        raise ValueError("Not a GLB file of version 2")
    length, kind = struct.unpack_from("<I4s", data, HEADER)
    start = HEADER + CHUNK_HEADER
    if kind != b"JSON":
        raise ValueError("The description is missing")
    document = json.loads(data[start : start + length])
    rest = start + length
    if rest + CHUNK_HEADER > len(data):
        return document, b""
    size, _ = struct.unpack_from("<I4s", data, rest)
    return document, data[rest + CHUNK_HEADER : rest + CHUNK_HEADER + size]


def _unpack(packed: dict[str, Any], data: bytes) -> bytes:
    if packed.get("filter", "NONE") != "NONE":
        raise Refused(
            "unsupported_feature",
            "The model is compressed in a way Wellspace cannot read. Export it uncompressed.",
        )
    count, stride = packed["count"], packed["byteStride"]
    if packed["mode"] == "ATTRIBUTES":
        # The decoder fills one item of this type per corner, so the type has to be as wide as the row.
        row = np.dtype((np.void, stride))
        return bytes(meshoptimizer.decode_vertex_buffer(count, stride, data, row).tobytes())
    triangles = packed["mode"] == "TRIANGLES"
    decode = meshoptimizer.decode_index_buffer if triangles else meshoptimizer.decode_index_sequence
    indices = decode(count, np.dtype(np.uint32).itemsize, data)
    return bytes(indices.astype(f"<u{stride}").tobytes())


def _node_matrix(node: dict[str, Any]) -> Floats:
    if "matrix" in node:
        return np.array(node["matrix"], dtype=np.float64).reshape(4, 4).T
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    matrix = np.eye(4)
    matrix[:3, :3] = [
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ]
    matrix[:3, :3] *= np.array(node.get("scale", (1, 1, 1)))
    matrix[:3, 3] = node.get("translation", (0, 0, 0))
    return matrix


def _as_triangles(indices: Ints, mode: int) -> Ints:
    if mode == TRIANGLES:
        return indices[: len(indices) // 3 * 3].reshape(-1, 3)
    if mode == FAN:
        return np.column_stack([np.full(len(indices) - 2, indices[0]), indices[1:-1], indices[2:]])
    faces = np.column_stack([indices[:-2], indices[1:-1], indices[2:]])
    faces[1::2] = faces[1::2, ::-1]
    return faces


def _colors(corners: Any, material: Material) -> Floats | None:
    if corners is None or not material.plain():
        return None
    colors = np.ones((len(corners), 4))
    colors[:, : corners.shape[1]] = corners
    return np.asarray(colors * material.color)


def _texture_transform(reference: dict[str, Any]) -> Callable[[Floats], Floats]:
    transform = reference.get("extensions", {}).get("KHR_texture_transform", {})
    offset, scale = np.array(transform.get("offset", (0, 0))), np.array(transform.get("scale", (1, 1)))
    turn = transform.get("rotation", 0)
    rotation = np.array([[np.cos(turn), -np.sin(turn)], [np.sin(turn), np.cos(turn)]])

    def apply(uvs: Floats) -> Floats:
        return np.asarray((uvs * scale) @ rotation + offset)

    return apply
