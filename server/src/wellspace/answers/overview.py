"""What came in for one survey, by day and by station."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

from django.db.models import Count, Q
from django.db.models.functions import TruncDate

from wellspace.answers.models import Visit
from wellspace.answers.shelves import Shelf, given_to, sizes
from wellspace.surveys import contract as surveys

if TYPE_CHECKING:
    from datetime import date
    from uuid import UUID

    from django.db.models import QuerySet

    from wellspace.answers.models import Submission
    from wellspace.projects.contract import Access

SWISS_TIME = ZoneInfo("Europe/Zurich")


@dataclass(frozen=True, slots=True)
class Numbers:
    begun: int
    # Of these visits, how many sent something that was not taken back.
    sent: int
    answers: int


@dataclass(frozen=True, slots=True)
class Overview:
    shelves: dict[Shelf, int]
    # Only days on which something happened, the first one first.
    days: dict[date, Numbers]
    # Empty for visits that began at no station.
    stations: dict[str, Numbers]


def overview(who: Access, survey_id: UUID) -> Overview:
    given = given_to([surveys.get(who, survey_id).id])
    visits = Visit.objects.filter(survey_version__in=[one.id for one in surveys.versions(who, survey_id)])
    return Overview(
        shelves=sizes(given),
        # A visit may go on after midnight, so its answers are counted by their own day.
        days=_numbers(visits, _swiss_day("started_at"), given, _swiss_day("created_at")),
        stations=_numbers(visits, "station", given, "visit__station"),
    )


def _swiss_day(field: str) -> TruncDate:
    return TruncDate(field, tzinfo=SWISS_TIME)


def _numbers(
    visits: QuerySet[Visit], visits_by: Any, given: QuerySet[Submission], given_by: Any
) -> dict[Any, Numbers]:
    sent = Q(submissions__isnull=False, submissions__withdrawn_at=None)
    begun = dict[Any, tuple[int, int]]()
    for key, *numbers in visits.values_list(visits_by).annotate(
        begun=Count("pk", distinct=True), sent=Count("pk", distinct=True, filter=sent)
    ):
        begun[key] = (numbers[0], numbers[1])
    answers = dict(given.values_list(given_by).annotate(Count("pk")))
    return {
        key: Numbers(*begun.get(key, (0, 0)), answers.get(key, 0)) for key in sorted(begun.keys() | answers)
    }
