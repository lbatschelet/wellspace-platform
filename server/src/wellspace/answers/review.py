"""What project members do with answers. The answers themselves stay as they were given."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from typing import TYPE_CHECKING, Literal, cast, get_args
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Prefetch, Q
from django.utils import timezone

from wellspace.answers import models
from wellspace.answers.models import ACTIVE_NOTES, SetAside, position_of
from wellspace.answers.search import containing
from wellspace.answers.services import Shown
from wellspace.common.errors import NotFoundError, refuse
from wellspace.projects import contract as projects
from wellspace.surveys import contract as surveys

if TYPE_CHECKING:
    from uuid import UUID

    from django.db.models import QuerySet
    from pydantic import JsonValue

    from wellspace.common.geometry import Position
    from wellspace.projects.contract import Access
    from wellspace.surveys.contract import Survey

State = Literal["answered", "skipped", "untouched"]
Approval = Literal["waiting", "approved", "rejected"]
Shelf = Literal["all", "waiting", "approved", "rejected", "set_aside"]


SWISS_TIME = ZoneInfo("Europe/Zurich")


@dataclass(frozen=True, slots=True)
class Wanted:
    """Which submissions of a survey somebody asks for. Without anything: all, the newest first."""

    shelf: Shelf = "all"
    search: str = ""
    # Empty means those that began at no station.
    station: str | None = None
    first_day: date | None = None
    last_day: date | None = None
    oldest_first: bool = False


@dataclass(frozen=True, slots=True)
class Answer:
    question: str
    state: State
    value: JsonValue


@dataclass(frozen=True, slots=True)
class Submission:
    id: UUID
    visit: UUID
    version: UUID
    language: str
    station: str
    questionnaire: str
    shown: list[Shown]
    position: Position
    created_at: datetime
    approval: Approval
    set_aside: str | None
    answers: list[Answer]


@dataclass(frozen=True, slots=True)
class Counts:
    total: int = 0
    waiting: int = 0


def _of(survey: Survey) -> QuerySet[models.Submission]:
    return models.Submission.objects.filter(survey_id=survey.id, withdrawn_at=None)


def _on(shelf: Shelf) -> Q:
    aside = Q(Exists(ACTIVE_NOTES.filter(submission=OuterRef("pk"))))
    if shelf == "all":
        return Q()
    return aside if shelf == "set_aside" else Q(approval=shelf) & ~aside


def _matching(survey: Survey, wanted: Wanted) -> QuerySet[models.Submission]:
    """On any shelf."""
    found = containing(_of(survey), survey.document, wanted.search)
    if wanted.station is not None:
        found = found.filter(visit__station=wanted.station)
    if wanted.first_day:
        found = found.filter(created_at__gte=datetime.combine(wanted.first_day, time.min, SWISS_TIME))
    if wanted.last_day:
        found = found.filter(created_at__lte=datetime.combine(wanted.last_day, time.max, SWISS_TIME))
    return found


def _read(rows: QuerySet[models.Submission]) -> list[Submission]:
    notes = Prefetch("set_aside", ACTIVE_NOTES, to_attr="active_notes")
    return [_submission(row) for row in rows.select_related("visit").prefetch_related("answers", notes)]


def _submission(row: models.Submission) -> Submission:
    notes: list[SetAside] = vars(row)["active_notes"]
    return Submission(
        id=row.pk,
        visit=row.visit_id,
        version=row.visit.survey_version_id,
        language=row.visit.language,
        station=row.visit.station,
        questionnaire=row.visit.questionnaire,
        shown=[Shown.model_validate(entry) for entry in row.visit.shown],
        position=position_of(row),
        created_at=row.created_at,
        approval=cast("Approval", row.approval),
        set_aside=notes[0].reason if notes else None,
        answers=[Answer(a.question, cast("State", a.state), a.value) for a in row.answers.all()],
    )


def submissions(who: Access, survey_id: UUID, shelf: Shelf = "all") -> list[Submission]:
    return _read(_of(surveys.get(who, survey_id)).filter(_on(shelf)).order_by("created_at", "pk"))


def page(
    who: Access, survey_id: UUID, wanted: Wanted, cut: slice
) -> tuple[list[Submission], dict[Shelf, int]]:
    """Also says how many of what was asked for are on each shelf."""
    found = _matching(surveys.get(who, survey_id), wanted)
    order = ("created_at", "pk") if wanted.oldest_first else ("-created_at", "pk")
    shelves: tuple[Shelf, ...] = get_args(Shelf)
    counts = found.aggregate(**{f"on_{shelf}": Count("pk", filter=_on(shelf)) for shelf in shelves})
    return (
        _read(found.filter(_on(wanted.shelf)).order_by(*order)[cut]),
        {shelf: counts[f"on_{shelf}"] for shelf in shelves},
    )


def counts(who: Access) -> dict[UUID, Counts]:
    """For every survey of the project, also for those without answers."""
    ids = [survey.id for survey in surveys.of_project(who)]
    rows = (
        models.Submission.objects.filter(survey_id__in=ids, withdrawn_at=None)
        .values_list("survey_id")
        .annotate(total=Count("pk"), waiting=Count("pk", filter=Q(approval="waiting")))
    )
    return dict.fromkeys(ids, Counts()) | {survey: Counts(*numbers) for survey, *numbers in rows}


def _selected(who: Access, survey: Survey, ids: list[UUID]) -> QuerySet[models.Submission]:
    who.require_owner()
    found = models.Submission.objects.filter(survey_id=survey.id, withdrawn_at=None, pk__in=ids)
    if found.count() != len(set(ids)):
        raise NotFoundError
    return found


@transaction.atomic
def decide(who: Access, survey_id: UUID, ids: list[UUID], approval: Approval) -> None:
    """Whether other participants may see these answers. Has no effect on the download."""
    survey = surveys.get(who, survey_id)
    _selected(who, survey, ids).update(
        approval=approval, approval_by_id=who.person.id, approval_at=timezone.now()
    )
    projects.record(who, f"answers.{approval}", survey.key, {"answers": [str(pk) for pk in ids]})


@transaction.atomic
def set_aside(who: Access, survey_id: UUID, ids: list[UUID], reason: str) -> None:
    survey, reason = surveys.get(who, survey_id), reason.strip()
    if not reason:
        raise refuse("reason_missing", "Say why these answers are set aside.", "reason")
    notes = [
        SetAside(submission=row, reason=reason, by_id=who.person.id) for row in _selected(who, survey, ids)
    ]
    # The database keeps one reason at a time: the first one, also if two people do this at the same moment.
    SetAside.objects.bulk_create(notes, ignore_conflicts=True)
    projects.record(
        who, "answers.set_aside", survey.key, {"answers": [str(p) for p in ids], "reason": reason}
    )


@transaction.atomic
def take_back(who: Access, survey_id: UUID, ids: list[UUID]) -> None:
    """Undoes `set_aside`."""
    survey = surveys.get(who, survey_id)
    notes = ACTIVE_NOTES.filter(submission__in=_selected(who, survey, ids))
    notes.update(undone_at=timezone.now(), undone_by_id=who.person.id)
    projects.record(who, "answers.taken_back", survey.key, {"answers": [str(p) for p in ids]})
