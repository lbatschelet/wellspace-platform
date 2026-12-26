"""Reading and changing the texts of the survey app in the studio."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from django.db import connection, transaction
from django.utils import timezone

from wellspace.common.errors import ConflictError, NotAllowedError, Problem, RefusedError
from wellspace.common.schema import Language, ShortText, Strict, Text
from wellspace.projects import contract as projects
from wellspace.wording import words
from wellspace.wording.models import ProjectText, StandardText
from wellspace.wording.start import START

if TYPE_CHECKING:
    from uuid import UUID

    from wellspace.accounts.contract import Person
    from wellspace.projects.contract import Access


@dataclass(frozen=True, slots=True)
class Entry:
    """`usual` is what counts where `own` says nothing."""

    key: str
    usual: Text
    own: Text


class NewText(Strict):
    """An empty text brings the usual one back. `before` is what stood there when somebody began to write."""

    key: str
    language: Language
    before: ShortText
    text: ShortText


def for_all(person: Person) -> list[Entry]:
    _require_administrator(person)
    own = words.written_for_all()
    return [Entry(key, texts, own[key]) for key, texts in START.items()]


@transaction.atomic
def change_for_all(person: Person, changes: list[NewText]) -> None:
    _require_administrator(person)
    _lock(StandardText)
    _check(changes, words.written_for_all())
    for change in changes:
        new = {"own": change.text.strip(), "changed_by": person.id, "changed_at": timezone.now()}
        StandardText.objects.update_or_create(key=change.key, language=change.language, defaults=new)


def for_project(who: Access) -> list[Entry]:
    own = words.written_for(who.project.id)
    return [Entry(key, texts, own[key]) for key, texts in words.standard().items()]


@transaction.atomic
def change_for_project(who: Access, changes: list[NewText]) -> None:
    who.require_owner()
    project = who.project.id
    _lock(ProjectText)
    _check(changes, words.written_for(project))
    for change in changes:
        row: dict[str, Any] = {"project_id": project, "key": change.key, "language": change.language}
        if text := change.text.strip():
            ProjectText.objects.update_or_create(**row, defaults={"own": text})
        else:
            ProjectText.objects.filter(**row).delete()
    before = {f"{change.key}.{change.language}": change.before for change in changes}
    projects.record(who, "words.changed", details={"before": before})


def erase(project_id: UUID) -> None:
    """Removes the texts of a deleted project."""
    ProjectText.objects.filter(project_id=project_id).delete()


def _require_administrator(person: Person) -> None:
    if not person.is_administrator:
        raise NotAllowedError


def _lock(table: type[StandardText | ProjectText]) -> None:
    """Nobody else writes until this change is done. A text may not have a row yet that could be locked."""
    with connection.cursor() as cursor:
        cursor.execute(f"LOCK TABLE {table._meta.db_table} IN SHARE ROW EXCLUSIVE MODE")


def _check(changes: list[NewText], now: words.Words) -> None:
    problems = [problem for change in changes if (problem := _problem(change))]
    if problems:
        raise RefusedError(problems)
    if any(now[change.key].get(change.language, "") != change.before for change in changes):
        raise ConflictError


def _problem(change: NewText) -> Problem | None:
    where = f"{change.key}.{change.language}"
    if change.key not in START:
        return Problem("text_unknown", f"There is no text “{change.key}”.", where)
    gaps = _gaps(START[change.key]["en"])
    if change.text.strip() and _gaps(change.text) != gaps:
        return Problem("gaps_changed", f"The text needs exactly these gaps: “{' '.join(gaps)}”.", where)
    return None


def _gaps(text: str) -> list[str]:
    """Where the app puts in numbers, such as {n}."""
    return sorted(re.findall(r"\{\w*\}", text))
