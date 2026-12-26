"""Where files of participants lie.

incoming/<id>  as they came, never in a backup
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

from django.conf import settings

if TYPE_CHECKING:
    from collections.abc import Iterator

    from django.core.files.uploadedfile import UploadedFile


def incoming() -> Path:
    return Path(settings.DATA, "incoming")


def keep(number: UUID, upload: UploadedFile[bytes]) -> None:
    """Under its name only once it is whole."""
    target = incoming() / str(number)
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    with partial.open("wb") as file:
        for chunk in upload.chunks():
            file.write(chunk)
    partial.replace(target)


def fingerprint(upload: UploadedFile[bytes]) -> str:
    digest = hashlib.sha256()
    for chunk in upload.chunks():
        digest.update(chunk)
    return digest.hexdigest()


def delete(number: UUID) -> None:
    (incoming() / str(number)).unlink(missing_ok=True)


def older_than(seconds: float) -> Iterator[Path]:
    """Everything that came before this time, also what was never finished."""
    yield from (path for path in incoming().glob("*") if path.stat().st_mtime < seconds)


def waiting() -> int:
    """Bytes of all projects. The database would count only the one that is open."""
    return sum(path.stat().st_size for path in incoming().glob("*"))


def free() -> int:
    Path(settings.DATA).mkdir(parents=True, exist_ok=True)
    return shutil.disk_usage(settings.DATA).free
