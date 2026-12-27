"""What becomes of a file: the helper cleans it, members of the project see it, owners may remove it."""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from wellspace.accounts import contract as accounts
from wellspace.common.errors import NotFoundError, refuse
from wellspace.files import disk
from wellspace.files.models import File, State
from wellspace.files.services import ALL
from wellspace.projects import contract as projects

if TYPE_CHECKING:
    from collections.abc import Collection
    from datetime import datetime
    from pathlib import Path

    from wellspace.projects.contract import Access

LARGEST_COPY = 20 * 1024 * 1024
"""A clean copy may be larger than what came, but not without end."""


@dataclass(frozen=True, slots=True)
class Stored:
    id: UUID
    submission: UUID | None
    question: str
    kind: str
    state: str
    removed_at: datetime | None
    removed_by: str | None
    reason: str | None
    # Only of a clean copy.
    path: Path | None


def collect_results() -> None:
    """Takes over what the helper finished. What had arrived is deleted right after."""
    for result in disk.results():
        try:
            number = UUID(result.stem)
        except ValueError:
            result.unlink()
            continue
        _collect(result, number)
        # Only now: if anything stops before, the next round does it again.
        disk.clear_exchange(number)


@transaction.atomic
def _collect(result: Path, number: UUID) -> None:
    arrived = (
        model.objects.select_for_update().filter(pk=number, state=State.ARRIVED).first() for model in ALL
    )
    row = next(filter(None, arrived), None)
    if row is None:
        # Removed, taken back or erased meanwhile.
        return
    if result.suffix == disk.COPIES[row.kind] and disk.is_plain(result, LARGEST_COPY):
        row.state, row.bytes = State.READY, disk.take_over(result, disk.kept(number, row.kind))
    else:
        row.state, row.bytes = State.UNREADABLE, 0
    row.save(update_fields=["state", "bytes"])


def of(submissions: Collection[UUID]) -> list[Stored]:
    rows = list(File.objects.filter(submission__in=submissions).order_by("created_at", "pk"))
    people = accounts.people({row.removed_by for row in rows if row.removed_by})
    names = {number: person.name for number, person in people.items()}
    return [
        Stored(
            id=row.pk,
            submission=row.submission,
            question=row.question,
            kind=row.kind,
            state=row.state,
            removed_at=row.removed_at,
            removed_by=names.get(row.removed_by) if row.removed_by else None,
            reason=row.reason or None,
            path=disk.kept(row.pk, row.kind) if row.state == State.READY else None,
        )
        for row in rows
    ]


def locate(who: Access, number: UUID) -> Path:
    ready = File.objects.filter(pk=number, project_id=who.project.id, state=State.READY)
    row = ready.exclude(submission=None).first()
    if row is None or not (path := disk.kept(number, row.kind)).exists():
        raise NotFoundError
    return path


@transaction.atomic
def remove(who: Access, number: UUID, reason: str) -> None:
    """For good: neither the owner nor we can bring it back."""
    who.require_owner()
    if not reason.strip():
        raise refuse("reason_missing", "Say why the file has to go.", "reason")
    mine = File.objects.select_for_update().filter(pk=number, project_id=who.project.id)
    row = mine.exclude(submission=None).first()
    if row is None:
        raise NotFoundError
    if row.state == State.REMOVED:
        return
    row.state, row.bytes = State.REMOVED, 0
    row.removed_at, row.removed_by, row.reason = timezone.now(), who.person.id, reason.strip()
    row.save(update_fields=["state", "bytes", "removed_at", "removed_by", "reason"])
    projects.record(who, "file.removed", str(number), {"reason": row.reason})
    transaction.on_commit(partial(disk.delete, number))


def removed() -> list[UUID]:
    """For the list that goes into every backup."""
    return [row.pk for row in File.objects.filter(state=State.REMOVED).order_by("pk")]


@transaction.atomic
def remove_again(numbers: Collection[UUID]) -> None:
    """After a backup was restored that is older than these removals. It may not know all of them."""
    again = File.objects.select_for_update().filter(pk__in=numbers).exclude(state=State.REMOVED)
    for row in again:
        transaction.on_commit(partial(disk.delete, row.pk))
    File.objects.filter(pk__in=[row.pk for row in again]).update(
        state=State.REMOVED, bytes=0, removed_at=timezone.now()
    )
