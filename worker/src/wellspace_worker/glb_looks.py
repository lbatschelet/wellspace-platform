"""How the surfaces of a GLB file look: colours, and one picture per material."""

import io
from collections.abc import Callable
from typing import Any

import numpy as np
from PIL import Image

from wellspace_worker.glb_container import Container, outside
from wellspace_worker.problems import Refused
from wellspace_worker.scene import Floats, Material

MOST_PIXELS = 8192 * 8192


class Looks:
    def __init__(self, file: Container) -> None:
        self._file = file
        self._pictures: dict[int, Image.Image] = {}

    def material(self, number: int | None) -> tuple[Material, Callable[[Floats], Floats]]:
        document = {} if number is None else self._file.json["materials"][number]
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
        texture = self._file.json["textures"][number]
        webp = texture.get("extensions", {}).get("EXT_texture_webp", {})
        source = webp.get("source", texture.get("source"))
        if source is None:
            return None
        if source not in self._pictures:
            self._pictures[source] = self._picture(self._file.json["images"][source])
        return self._pictures[source]

    def _picture(self, image: dict[str, Any]) -> Image.Image:
        if "uri" in image:
            raise outside()
        packed = io.BytesIO(self._file.view(image["bufferView"]))
        too_large = Refused(
            "picture_too_large", "A picture in the model is larger than 8192 by 8192 pixels. Make it smaller."
        )
        try:
            picture = Image.open(packed, formats=("JPEG", "PNG", "WEBP"))
        except Image.DecompressionBombError as error:
            raise too_large from error
        if picture.width * picture.height > MOST_PIXELS:
            raise too_large
        return picture.convert("RGBA" if picture.has_transparency_data else "RGB")


def _texture_transform(reference: dict[str, Any]) -> Callable[[Floats], Floats]:
    transform = reference.get("extensions", {}).get("KHR_texture_transform", {})
    offset, scale = np.array(transform.get("offset", (0, 0))), np.array(transform.get("scale", (1, 1)))
    turn = transform.get("rotation", 0)
    rotation = np.array([[np.cos(turn), -np.sin(turn)], [np.sin(turn), np.cos(turn)]])

    def apply(uvs: Floats) -> Floats:
        return np.asarray((uvs * scale) @ rotation + offset)

    return apply
