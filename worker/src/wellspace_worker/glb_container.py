"""A GLB file as a container: its description, and the numbers and pictures packed behind it.

Files come from strangers. A file may not point to anything outside itself.
"""

import json
import struct
from typing import Any

import meshoptimizer
import numpy as np

from wellspace_worker.problems import Refused

VERSION = 2
HEADER, CHUNK_HEADER = 12, 8
SHAPES = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
KINDS: dict[int, type[np.number[Any]]] = {
    5120: np.int8,
    5121: np.uint8,
    5122: np.int16,
    5123: np.uint16,
    5125: np.uint32,
    5126: np.float32,
}


class Container:
    def __init__(self, data: bytes) -> None:
        self.json, self._binary = _chunks(data)

    def numbers(self, number: int) -> Any:
        accessor = self.json["accessors"][number]
        if "sparse" in accessor:
            raise ValueError("Sparse accessors are not supported")
        width, kind = SHAPES[accessor["type"]], np.dtype(KINDS[accessor["componentType"]])
        view = self.json["bufferViews"][accessor["bufferView"]]
        stride = view.get("byteStride", width * kind.itemsize)
        values = np.ndarray(
            (accessor["count"], width),
            kind.newbyteorder("<"),
            self.view(accessor["bufferView"]),
            accessor.get("byteOffset", 0),
            (stride, kind.itemsize),
        )
        if accessor.get("normalized"):
            return np.maximum(values / float(np.iinfo(kind).max), -1)
        return values

    def view(self, number: int) -> bytes:
        view = self.json["bufferViews"][number]
        packed = view.get("extensions", {}).get("EXT_meshopt_compression")
        if packed is None:
            return self._slice(view)
        return _unpack(packed, self._slice(packed))

    def _slice(self, view: dict[str, Any]) -> bytes:
        start, length = view.get("byteOffset", 0), view["byteLength"]
        if "uri" in self.json["buffers"][view["buffer"]] or view["buffer"] != 0:
            raise outside()
        if start < 0 or length < 0 or start + length > len(self._binary):
            raise ValueError("The file is shorter than it says")
        return self._binary[start : start + length]


def outside() -> Refused:
    return Refused(
        "files_missing",
        "The model refers to files that are not part of it. "
        "Export it as one single GLB file, with pictures included.",
    )


def _chunks(data: bytes) -> tuple[dict[str, Any], bytes]:
    magic, version, _ = struct.unpack_from("<4sII", data)
    if magic != b"glTF" or version != VERSION:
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
