"""Files that participants add to their answers, from the moment they arrive."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from functools import partial
from typing import TYPE_CHECKING
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import Count, Sum
from django.utils import timezone

from wellspace.common.errors import NotFoundError, refuse
from wellspace.files import disk
from wellspace.files.models import File, Kind, Picture, State

if TYPE_CHECKING:
    from collections.abc import Iterable

    from django.core.files.uploadedfile import UploadedFile

MB = 1024 * 1024
GB = 1024 * MB
LARGEST = {Kind.PHOTO: 4 * MB, Kind.VOICE: 6 * MB}
# One visit may answer for many spots, but not fill the server.
MOST_PER_VISIT, MOST_BYTES_PER_VISIT = 30, 60 * MB
MOST_BYTES_WAITING = 2 * GB
MOST_BYTES_PER_PROJECT = 5 * GB
# The database needs room too, or no answer could be saved any more.
KEPT_FREE = 10 * GB
UNUSED = timedelta(hours=24)
ALL: tuple[type[File | Picture], ...] = (File, Picture)


@dataclass(frozen=True, slots=True)
class Purpose:
    """The question a file is meant for, and the visit that was shown it."""

    project: UUID
    visit: UUID
    question: str


def receive(number: UUID, purpose: Purpose, kind: Kind, upload: UploadedFile[bytes]) -> None:
    """Stores a file before its answer arrives. Sending it again changes nothing."""
    size, fingerprint = upload.size or 0, disk.fingerprint(upload)
    if _is_there(number, purpose, fingerprint):
        return
    _check_size(size, kind)
    _check_space(purpose, size)
    try:
        with transaction.atomic():
            File.objects.create(
                id=number,
                project_id=purpose.project,
                visit=purpose.visit,
                question=purpose.question,
                kind=kind,
                bytes=size,
                fingerprint=fingerprint,
            )
            disk.keep(number, kind, upload)
    except IntegrityError:
        # It arrived twice at the same moment, or the number belongs to somebody else.
        if not _is_there(number, purpose, fingerprint):
            raise NotFoundError from None


def _is_there(number: UUID, purpose: Purpose, fingerprint: str) -> bool:
    known = File.objects.filter(pk=number).first()
    if known is None:
        return False
    if known.visit != purpose.visit:
        raise NotFoundError
    if (known.question, known.fingerprint) != (purpose.question, fingerprint):
        raise refuse("another_file", "This number belongs to another file already.")
    return True


def _check_size(size: int, kind: Kind) -> None:
    if not 0 < size <= LARGEST[kind]:
        raise refuse("upload_too_large", f"The file must not be larger than {LARGEST[kind] // MB} MB.")


def _check_space(purpose: Purpose, size: int) -> None:
    of_visit = File.objects.filter(visit=purpose.visit).aggregate(
        count=Count("pk"), bytes=Sum("bytes", default=0)
    )
    if of_visit["count"] >= MOST_PER_VISIT or of_visit["bytes"] + size > MOST_BYTES_PER_VISIT:
        raise refuse("too_many_files", "No more files fit into this visit. The answers can still be sent.")
    if no_room(purpose.project, size):
        raise refuse("no_space", "There is no room for files at the moment. The answers can still be sent.")


def no_room(project: UUID, size: int) -> bool:
    return (
        _bytes(project) + size > MOST_BYTES_PER_PROJECT
        or disk.waiting() + size > MOST_BYTES_WAITING
        or disk.free() - size < KEPT_FREE
    )


def _bytes(project: UUID) -> int:
    total = 0
    for model in ALL:
        total += model.objects.filter(project_id=project).aggregate(bytes=Sum("bytes", default=0))["bytes"]
    return total


def claim(submission: UUID, visit: UUID, question: str, numbers: Iterable[UUID]) -> None:
    """Ties files to the answer that names them. Call it in the transaction that saves the answer."""
    wanted = set(numbers)
    waiting = File.objects.filter(pk__in=wanted, visit=visit, question=question, submission=None)
    if waiting.update(submission=submission) != len(wanted):
        raise refuse("file_missing", "Send the file again, then the answer.", f"answers.{question}")


def forget(submissions: Iterable[UUID]) -> None:
    """Deletes the files of answers that were taken back."""
    _delete(File, submission__in=list(submissions))


def erase(project: UUID) -> None:
    """Removes the files and pictures of a deleted project."""
    for model in ALL:
        _delete(model, project_id=project)


def sweep() -> None:
    """Deletes files whose answer never came, and what a crash left on the disk."""
    limit = timezone.now() - UNUSED
    _delete(File, submission=None, created_at__lt=limit)
    known = {str(row.pk) for model in ALL for row in model.objects.exclude(state=State.REMOVED)}
    for path in disk.older_than(limit.timestamp()):
        if path.stem not in known or path.suffix == ".part":
            path.unlink()
    # The disk failed, or a backup was restored: it never holds what was not cleaned yet.
    for model in ALL:
        waiting = model.objects.filter(state=State.ARRIVED, created_at__lt=limit)
        lost = [row.pk for row in waiting if not disk.arrived(row.pk, row.kind).exists()]
        model.objects.filter(pk__in=lost).update(state=State.UNREADABLE, bytes=0)


@transaction.atomic
def _delete(model: type[File | Picture], **which: object) -> None:
    rows = model.objects.select_for_update().filter(**which)
    gone = [row.pk for row in rows]
    model.objects.filter(pk__in=gone).delete()
    # The files go last: if the database changes its mind, they are still needed.
    for number in gone:
        transaction.on_commit(partial(disk.delete, number))
