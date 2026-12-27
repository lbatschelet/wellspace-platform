"""What can be imported, and what is refused before any work starts."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Annotated, Literal

from django.conf import settings
from pydantic import Field, StringConstraints

from wellspace.common import geometry
from wellspace.common.errors import refuse
from wellspace.common.geometry import Position, Ring
from wellspace.common.schema import Strict

if TYPE_CHECKING:
    from django.core.files.uploadedfile import UploadedFile

LARGEST_AREA_M2 = 4_000_000
Credit = Annotated[str, StringConstraints(min_length=1, max_length=300, strip_whitespace=True)]


class ReferencePoint(Strict):
    """The same spot in the model and in Switzerland."""

    model: tuple[float, float, float]
    position: Position


class ModelTask(Strict):
    """Turn an uploaded model into a place."""

    kind: Literal["model"]
    up_axis: Literal["y", "z"] = "y"
    reference_points: Annotated[list[ReferencePoint], Field(min_length=3, max_length=50)]
    boundary: Ring | None = None
    credit: Credit


class AreaTask(Strict):
    """Cut an area out of an official map."""

    kind: Literal["area"]
    source: Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]+$", max_length=60)]
    boundary: Ring


class PlainTask(Strict):
    """Only a boundary, without a 3D model."""

    kind: Literal["plain"]
    boundary: Ring
    height: geometry.Height = 0
    credit: Credit


Task = Annotated[ModelTask | AreaTask | PlainTask, Field(discriminator="kind")]


def check_boundary(boundary: Ring | None) -> None:
    if boundary is None:
        return
    if not geometry.is_simple(boundary):
        raise refuse("crossing_boundary", "The boundary crosses itself. Move the corners apart.", "boundary")
    if not 1 <= geometry.area(boundary) <= LARGEST_AREA_M2:
        raise refuse("area_size", "The area must be between 1 m² and 4 km².", "boundary")


def check_model(upload: UploadedFile[bytes] | None) -> str:
    if upload is None or upload.size is None:
        raise refuse("model_missing", "Choose a model file.", "file")
    if upload.size > settings.MAX_MODEL_BYTES:
        most = settings.MAX_MODEL_BYTES // 1_000_000
        raise refuse(
            "model_too_large", f"The model is larger than {most} MB. Export it with fewer details.", "file"
        )
    digest, first = hashlib.sha256(), b""
    for chunk in upload.chunks():
        first = first or chunk[:4]
        digest.update(chunk)
    if first != b"glTF":
        raise refuse("not_glb", "This is not a GLB file. Export the model as “glTF binary (.glb)”.", "file")
    return digest.hexdigest()
