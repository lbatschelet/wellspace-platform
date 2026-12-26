"""The photos and recordings in a download, and the table that says which one belongs to which answer."""

from __future__ import annotations

from typing import TYPE_CHECKING

from wellspace.export import table
from wellspace.files import contract as files

if TYPE_CHECKING:
    from collections.abc import Iterator
    from uuid import UUID

    from wellspace.export.archive import Part
    from wellspace.files.contract import Stored
    from wellspace.questiontypes.contract import Cell

COLUMNS = ["id", "question_key", "kind", "number", "file", "state", "removed_at_utc"]
"""`id` is the submission, `number` the one that stands in the answer."""


def parts(name: str, submissions: list[UUID]) -> Iterator[Part]:
    """Asks the database at once, and opens the files one after the other while the download runs."""
    return _parts(f"{name}-files.csv", files.of(submissions))


def _parts(name: str, stored: list[Stored]) -> Iterator[Part]:
    rows: list[list[Cell]] = []
    for one in stored:
        there, content = "", _content(one)
        if one.path and content is not None:
            there = f"files/{one.submission}_{one.question}{one.path.suffix}"
            yield there, [content]
        at = one.removed_at.isoformat(timespec="seconds") if one.removed_at else ""
        rows.append([str(one.submission), one.question, one.kind, str(one.id), there, one.state, at])
    yield name, [table.write(COLUMNS, rows)]


def _content(one: Stored) -> bytes | None:
    """Nothing if there is none, or if somebody removed it while the download was running."""
    try:
        return one.path.read_bytes() if one.path else None
    except FileNotFoundError:
        return None
