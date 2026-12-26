"""Writes a scene as one small GLB: rounded to a grid, compressed with meshoptimizer, pictures as WebP.

glTF wants y up, so x east, y north, z up becomes x, z, -y. A 3D Tiles viewer turns it back.
"""

import io
import json
import struct
from dataclasses import replace
from typing import Any

import meshoptimizer
import numpy as np
from PIL import Image

from wellspace_worker.scene import WHITE, Copies, Floats, Ints, Material, Part, Scene

__all__ = ["write_glb"]

UNSIGNED_SHORT, UNSIGNED_INT, FLOAT = 5123, 5125, 5126
BYTE, UNSIGNED_BYTE = 5120, 5121
ARRAY_BUFFER, ELEMENT_ARRAY_BUFFER = 34962, 34963
SHORT_MAX, BYTE_MAX, COLOR_MAX = 65535, 127, 255
MESHOPT = "EXT_meshopt_compression"
SMALL_MESH = 65535
WEBP_QUALITY = 78
UV_STEPS = 4096
"""Round numbers compress better, and no picture is finer than this."""


def y_up(vectors: Floats) -> Floats:
    return np.column_stack([vectors[:, 0], vectors[:, 2], -vectors[:, 1]])


def write_glb(scene: Scene) -> bytes:
    writer = _Writer()
    for part in scene.parts:
        writer.add_part(part)
    for copies in scene.copies:
        writer.add_copies(copies)
    return writer.finish()


def _look(part: Part) -> Material:
    """Where the corners have colours, these take the place of the material's own."""
    return part.material if part.colors is None else replace(part.material, color=WHITE)


class _Writer:
    def __init__(self) -> None:
        self.data = bytearray()
        self.unpacked = 0
        self.extensions: set[str] = set()
        self.pictures: dict[int, int] = {}
        self.json: dict[str, Any] = {
            key: [] for key in ("nodes", "meshes", "materials", "accessors", "bufferViews")
        }

    def add_part(self, part: Part) -> None:
        if len(part.faces):
            self.json["nodes"].append(self._node(part))

    def add_copies(self, copies: Copies) -> None:
        if not len(copies.places):
            return
        x, y, z, width, height, turn = copies.places.T
        zeros = np.zeros_like(turn)
        rotation = np.column_stack([zeros, np.sin(turn / 2), zeros, np.cos(turn / 2)])
        attributes = {
            "TRANSLATION": self._floats(y_up(np.column_stack([x, y, z])), "VEC3"),
            "ROTATION": self._floats(rotation, "VEC4"),
            "SCALE": self._floats(np.column_stack([width, height, width]), "VEC3"),
        }
        self._use("EXT_mesh_gpu_instancing")
        # Not rounded to a grid: the grid would be part of the node, which here belongs to the copies.
        self.json["nodes"].append(
            {
                "mesh": self._mesh(copies.shape, self._floats(y_up(copies.shape.positions), "VEC3")),
                "extensions": {"EXT_mesh_gpu_instancing": {"attributes": attributes}},
            }
        )

    def finish(self) -> bytes:
        document: dict[str, Any] = {"asset": {"version": "2.0", "generator": "Wellspace"}, "scene": 0}
        document |= {key: value for key, value in self.json.items() if value}
        document["scenes"] = [{"nodes": list(range(len(self.json["nodes"])))}]
        document["buffers"] = [{"byteLength": len(self.data)}]
        if self.unpacked:
            document["buffers"].append(
                {"byteLength": self.unpacked, "extensions": {MESHOPT: {"fallback": True}}}
            )
        document["extensionsUsed"] = sorted(self.extensions)
        document["extensionsRequired"] = sorted(self.extensions - {"KHR_materials_unlit"})
        document = {key: value for key, value in document.items() if value != []}
        text = json.dumps(document, separators=(",", ":"), sort_keys=True).encode()
        text += b" " * (-len(text) % 4)
        self._align()
        length = 12 + 8 + len(text) + 8 + len(self.data)
        return b"".join(
            [
                struct.pack("<4sII", b"glTF", 2, length),
                struct.pack("<I4s", len(text), b"JSON"),
                text,
                struct.pack("<I4s", len(self.data), b"BIN\0"),
                bytes(self.data),
            ]
        )

    def _use(self, extension: str) -> None:
        self.extensions.add(extension)

    def _align(self) -> None:
        self.data += b"\0" * (-len(self.data) % 4)

    def _node(self, part: Part) -> dict[str, Any]:
        """Positions become whole steps of a grid; the node says where the grid starts and how wide it is."""
        positions = y_up(part.positions)
        low = positions.min(axis=0)
        step = max(float((positions - low).max()), 1e-6) / SHORT_MAX
        grid = np.rint((positions - low) / step).astype(np.uint16)
        self._use("KHR_mesh_quantization")
        padded = np.column_stack([grid, np.zeros(len(grid), np.uint16)])
        accessor = self._packed(padded, UNSIGNED_SHORT, "VEC3", ends=grid)
        return {"mesh": self._mesh(part, accessor), "translation": low.tolist(), "scale": [step] * 3}

    def _mesh(self, part: Part, position: int) -> int:
        attributes = {"POSITION": position}
        if part.normals is not None:
            rounded = np.rint(y_up(part.normals) * BYTE_MAX).astype(np.int8)
            padded = np.column_stack([rounded, np.zeros(len(rounded), np.int8)])
            attributes["NORMAL"] = self._packed(padded, BYTE, "VEC3", normalized=True)
            self._use("KHR_mesh_quantization")
        if part.colors is not None:
            colors = np.rint(np.clip(part.colors, 0, 1) * COLOR_MAX).astype(np.uint8)
            attributes["COLOR_0"] = self._packed(colors, UNSIGNED_BYTE, "VEC4", normalized=True)
        if part.uvs is not None and part.material.texture is not None:
            attributes["TEXCOORD_0"] = self._floats((part.uvs * UV_STEPS).round() / UV_STEPS, "VEC2")
        primitive = {
            "attributes": attributes,
            "indices": self._indices(part.faces, len(part.positions)),
            "material": self._material(_look(part)),
        }
        self.json["meshes"].append({"primitives": [primitive]})
        return len(self.json["meshes"]) - 1

    def _packed(self, values: Any, kind: int, shape: str, **more: Any) -> int:
        """One row per corner, compressed. Rows are a multiple of four bytes long, as the format demands."""
        ends = more.pop("ends", None)
        if ends is not None:
            more |= {"min": ends.min(axis=0).tolist(), "max": ends.max(axis=0).tolist()}
        rows = np.ascontiguousarray(values)
        stride = rows.itemsize * rows.shape[1]
        meshoptimizer.encode_vertex_version(0)
        packed = meshoptimizer.encode_vertex_buffer(rows, len(rows), stride)
        view = self._compressed_view(packed, len(rows), stride, "ATTRIBUTES")
        return self._accessor(view, kind, shape, len(rows), **more)

    def _floats(self, values: Floats, shape: str) -> int:
        single = values.astype(np.float32)
        return self._packed(single, FLOAT, shape, ends=single)

    def _indices(self, faces: Ints, corners: int) -> int:
        indices = np.ascontiguousarray(faces, dtype=np.uint32).reshape(-1)
        ordered = np.zeros_like(indices)
        meshoptimizer.optimize_vertex_cache(ordered, indices, len(indices), corners)
        packed = meshoptimizer.encode_index_buffer(ordered, len(ordered), corners)
        small = corners <= SMALL_MESH
        view = self._compressed_view(packed, len(ordered), 2 if small else 4, "TRIANGLES")
        return self._accessor(view, UNSIGNED_SHORT if small else UNSIGNED_INT, "SCALAR", len(ordered))

    def _compressed_view(self, packed: bytes, count: int, stride: int, mode: str) -> int:
        self._use(MESHOPT)
        self._align()
        compression = {
            "buffer": 0,
            "byteOffset": len(self.data),
            "byteLength": len(packed),
            "byteStride": stride,
            "count": count,
            "mode": mode,
        }
        self.data += packed
        view: dict[str, Any] = {
            "buffer": 1,
            "byteOffset": self.unpacked,
            "byteLength": count * stride,
            "target": ELEMENT_ARRAY_BUFFER if mode == "TRIANGLES" else ARRAY_BUFFER,
            "extensions": {MESHOPT: compression},
        }
        if mode == "ATTRIBUTES":
            view["byteStride"] = stride
        self.unpacked += count * stride + (-count * stride % 4)
        self.json["bufferViews"].append(view)
        return len(self.json["bufferViews"]) - 1

    def _accessor(self, view: int, kind: int, shape: str, count: int, **more: Any) -> int:
        accessor = {"bufferView": view, "componentType": kind, "type": shape, "count": count, **more}
        self.json["accessors"].append(accessor)
        return len(self.json["accessors"]) - 1

    def _material(self, material: Material) -> int:
        surface: dict[str, Any] = {"metallicFactor": 0, "baseColorFactor": list(material.color)}
        if material.texture is not None:
            surface["baseColorTexture"] = {"index": self._texture(material.texture)}
        document: dict[str, Any] = {"pbrMetallicRoughness": surface, "doubleSided": True}
        if material.transparent:
            document["alphaMode"] = "BLEND"
        elif material.cutout:
            document["alphaMode"] = "MASK"
        if not material.lit:
            self._use("KHR_materials_unlit")
            document["extensions"] = {"KHR_materials_unlit": {}}
        self.json["materials"].append(document)
        return len(self.json["materials"]) - 1

    def _texture(self, picture: Image.Image) -> int:
        if id(picture) not in self.pictures:
            self.pictures[id(picture)] = self._add_picture(picture)
        return self.pictures[id(picture)]

    def _add_picture(self, picture: Image.Image) -> int:
        self._use("EXT_texture_webp")
        file = io.BytesIO()
        picture.save(file, "WEBP", quality=WEBP_QUALITY, method=4)
        self._align()
        view = {"buffer": 0, "byteOffset": len(self.data), "byteLength": len(file.getvalue())}
        self.data += file.getvalue()
        self.json["bufferViews"].append(view)
        images = self.json.setdefault("images", [])
        images.append({"bufferView": len(self.json["bufferViews"]) - 1, "mimeType": "image/webp"})
        self.json.setdefault("samplers", [{}])
        textures = self.json.setdefault("textures", [])
        extension = {"EXT_texture_webp": {"source": len(images) - 1}}
        textures.append({"sampler": 0, "extensions": extension})
        return len(textures) - 1
