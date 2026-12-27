"""Pictures that a project shows to participants. They take the same way through the helper as photos do."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from django.db import transaction

from wellspace.common.errors import NotFoundError, refuse
from wellspace.common.lock import open_project_of
from wellspace.files import disk, models
from wellspace.files.models import State
from wellspace.files.services import MB, no_room
from wellspace.projects import contract as projects

if TYPE_CHECKING:
    from collections.abc import Collection
    from pathlib import Path
    from uuid import UUID

    from django.core.files.uploadedfile import UploadedFile

    from wellspace.projects.contract import Access

LARGEST = 20 * MB


@dataclass(frozen=True, slots=True)
class Picture:
    id: UUID
    state: str


@transaction.atomic
def add_picture(who: Access, upload: UploadedFile[bytes]) -> Picture:
    who.require_owner()
    size = upload.size or 0
    if not 0 < size <= LARGEST:
        raise refuse("upload_too_large", f"The file must not be larger than {LARGEST // MB} MB.", "file")
    if no_room(who.project.id, size):
        raise refuse("no_space_for_picture", "There is no room for more pictures at the moment.", "file")
    row = models.Picture.objects.create(project_id=who.project.id, bytes=size)
    projects.record(who, "picture.added", str(row.pk))
    disk.keep(row.pk, row.kind, upload)
    return Picture(row.pk, row.state)


def picture(who: Access, number: UUID) -> Picture:
    row = models.Picture.objects.filter(pk=number, project_id=who.project.id).first()
    if row is None:
        raise NotFoundError
    return Picture(row.pk, row.state)


def ready_pictures(project: UUID, numbers: Collection[UUID]) -> set[UUID]:
    ready = models.Picture.objects.filter(pk__in=numbers, project_id=project, state=State.READY)
    return {row.pk for row in ready}


def unlock_picture(number: UUID) -> UUID:
    """Opens the project of a picture somebody asks for. Whether they may have it is decided afterwards."""
    open_project_of("project_of_picture", number)
    row = models.Picture.objects.filter(pk=number).first()
    if row is None:
        raise NotFoundError
    return row.project_id


def locate_picture(number: UUID) -> Path:
    path = disk.kept(number, models.Picture.kind)
    if not path.exists():
        raise NotFoundError
    return path
