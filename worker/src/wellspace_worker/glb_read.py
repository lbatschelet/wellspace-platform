"""Reads GLB files: triangles, plain colours, one picture per material. Everything else is left out.

Files come from strangers. A file may not point to anything outside itself.
"""

import struct
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import DracoPy
import numpy as np

from wellspace_worker.glb_container import Container
from wellspace_worker.glb_looks import Looks
from wellspace_worker.problems import Refused
from wellspace_worker.scene import Floats, Ints, Material, Part, unit

__all__ = ["FROM_Y_UP", "Mesh", "read_glb"]

FROM_Y_UP = np.array([[1.0, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]])
MOST_TRIANGLES = 5_000_000
MOST_NODES = 200_000
TRIANGLES, STRIP, FAN = 4, 5, 6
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

UNREADABLE_IF = (
    *(AttributeError, KeyError, IndexError, TypeError, ValueError),
    *(FloatingPointError, OSError, RuntimeError, struct.error),
)
"""What Python and the libraries say about files that do not follow the format."""
UNREADABLE = "The file could not be read. Export it again as GLB (binary glTF 2.0) and upload it once more."


@dataclass(frozen=True)
class Mesh:
    """A part together with the extra column a map source uses to say which building a corner belongs to."""

    part: Part
    batch: Ints | None = None


def read_glb(data: bytes) -> list[Mesh]:
    """All triangles of the file, where the file's own nodes put them, in the file's own axes."""
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            return _File(data).meshes()
    except UNREADABLE_IF as error:
        raise Refused("unreadable_file", UNREADABLE) from error


class _File:
    def __init__(self, data: bytes) -> None:
        self.file = Container(data)
        self.json = self.file.json
        self._check_extensions()
        self.looks = Looks(self.file)
        self.triangles = 0

    def meshes(self) -> list[Mesh]:
        found = [
            Mesh(mesh.part.moved(matrix), mesh.batch)
            for number, matrix in self._placed_meshes()
            if np.linalg.det(matrix)  # Some programs hide an object by giving it no size.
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
                raise _too_many()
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
        columns = {name.lower(): self.file.numbers(number).tolist() for name, number in attributes}
        count = max(len(column) for column in columns.values())
        if count > MOST_NODES:
            raise _too_many()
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
        material, transform = self.looks.material(primitive.get("material"))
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
        columns = {name: self.file.numbers(number) for name, number in primitive["attributes"].items()}
        indices = primitive.get("indices")
        return columns, None if indices is None else self.file.numbers(indices)

    def _draco(self, extension: dict[str, Any]) -> tuple[dict[str, Any], Any]:
        mesh = DracoPy.decode(bytes(self.file.view(extension["bufferView"])))
        values = {attribute["unique_id"]: attribute["data"] for attribute in mesh.attributes}
        columns = {name: np.asarray(values[number]) for name, number in extension["attributes"].items()}
        corners = len(columns["POSITION"])
        return {name: column.reshape(corners, -1) for name, column in columns.items()}, np.asarray(mesh.faces)


def _too_many() -> Refused:
    return Refused("too_many_objects", "The model has too many separate objects. Join them and try again.")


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
