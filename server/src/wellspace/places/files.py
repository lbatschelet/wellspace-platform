"""Where the files of places live.

jobs/<version>/       shared with the worker: job.json, input/, output/, result.json
originals/<version>/  uploads as they came
places/<version>/     finished places, exactly as shown
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING

from django.conf import settings

from wellspace.common.errors import NotFoundError

if TYPE_CHECKING:
    from uuid import UUID

    from django.core.files.uploadedfile import UploadedFile
    from pydantic import JsonValue

MODEL = "model.glb"


def job(version: UUID) -> Path:
    return Path(settings.DATA, "jobs", str(version))


def original(version: UUID) -> Path:
    return Path(settings.DATA, "originals", str(version))


def finished(version: UUID) -> Path:
    return Path(settings.DATA, "places", str(version))


def write_json(path: Path, document: object) -> None:
    """Never half written: other programs may read at any moment."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".part")
    temporary.write_text(json.dumps(document, ensure_ascii=False))
    temporary.replace(path)


def keep_original(version: UUID, upload: UploadedFile[bytes]) -> None:
    target = original(version) / MODEL
    target.parent.mkdir(parents=True)
    with target.open("wb") as file:
        for chunk in upload.chunks():
            file.write(chunk)


def hand_over(version: UUID, document: dict[str, JsonValue]) -> None:
    """Gives the job to the worker. job.json comes last: it is the sign to start."""
    folder = job(version)
    (folder / "input").mkdir(parents=True, exist_ok=True)
    if original(version).exists():
        shutil.copyfile(original(version) / MODEL, folder / "input" / MODEL)
    write_json(folder / "job.json", document)


def read_result(version: UUID) -> str | None:
    path = job(version) / "result.json"
    return path.read_text() if path.exists() else None


def read_manifest(version: UUID) -> JsonValue:
    path = job(version) / "output" / "place.json"
    try:
        document: JsonValue = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return document


def has_links(version: UUID) -> bool:
    """A link could point anywhere on the server, so a place must not contain any."""
    return any(path.is_symlink() for path in (job(version) / "output").rglob("*"))


def adopt(version: UUID) -> None:
    """Moves the worker's output to the finished places."""
    target = finished(version)
    if target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    shutil.rmtree(partial, ignore_errors=True)
    shutil.copytree(job(version) / "output", partial)
    partial.replace(target)


def clear_job(version: UUID) -> None:
    shutil.rmtree(job(version), ignore_errors=True)


def erase(version: UUID) -> None:
    for folder in (job(version), original(version), finished(version)):
        shutil.rmtree(folder, ignore_errors=True)


def locate(version: UUID, name: str) -> Path:
    """The file of a finished place. Names that try to leave the folder do not exist."""
    parts = PurePosixPath(name).parts
    if not parts or any(part in {"..", "/"} or part.startswith(".") for part in parts):
        raise NotFoundError
    path = finished(version).joinpath(*parts)
    if not path.is_file():
        raise NotFoundError
    return path
