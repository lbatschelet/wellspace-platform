"""The photos in a download, and the table that says which photo belongs to which answer."""

from __future__ import annotations

from datetime import UTC
from typing import TYPE_CHECKING

from wellspace.export import table
from wellspace.files import contract as files

if TYPE_CHECKING:
    from collections.abc import Iterator
    from uuid import UUID

    from wellspace.export.archive import Part
    from wellspace.files.contract import Stored
    from wellspace.questiontypes.contract import Cell

COLUMNS = ["id", "question_key", "photo", "file", "state", "removed_at_utc"]
"""`id` is the submission, `photo` the number that stands in the answer."""


def parts(name: str, submissions: list[UUID]) -> Iterator[Part]:
    """Asks the database at once, and opens the photos one after the other while the download runs."""
    return _parts(f"{name}-photos.csv", files.of(submissions))


def _parts(name: str, photos: list[Stored]) -> Iterator[Part]:
    rows: list[list[Cell]] = []
    for photo in photos:
        file = f"photos/{photo.submission}_{photo.question}.jpg"
        content = _content(photo)
        if content is not None:
            yield file, [content]
        at = photo.removed_at.astimezone(UTC).isoformat(timespec="seconds") if photo.removed_at else ""
        there = file if content is not None else ""
        rows.append([str(photo.submission), photo.question, str(photo.id), there, photo.state, at])
    yield name, [table.write(COLUMNS, rows)]


def _content(photo: Stored) -> bytes | None:
    """Nothing if there is none, or if somebody removed it while the download was running."""
    try:
        return photo.path.read_bytes() if photo.path else None
    except FileNotFoundError:
        return None
