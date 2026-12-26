"""GLB files as other programs write them, put together by hand."""

import io
import json
import struct
from typing import Any

import numpy as np
from PIL import Image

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


def added(document: dict[str, Any], binary: bytes, data: bytes, **view: Any) -> tuple[int, bytes]:
    """Puts more bytes into the file. Returns the number of their view, and all bytes."""
    document["bufferViews"].append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(data), **view})
    return len(document["bufferViews"]) - 1, binary + data


def with_picture(image: bytes, texture: dict[str, Any], **material: Any) -> bytes:
    document = square(
        mode=6,
        primitive={"material": 0},
        materials=[{"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}, **material}],
        textures=[texture],
        images=[{"bufferView": 1}],
    )
    _, binary = added(document, CORNERS.tobytes(), image)
    return glb(document, binary)


def packed(image: Image.Image, form: str = "PNG") -> bytes:
    file = io.BytesIO()
    image.save(file, form)
    return file.getvalue()
