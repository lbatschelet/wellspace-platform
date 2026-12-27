"""Problems and ideas that people tell those who run this Wellspace."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, StringConstraints

from wellspace.common.errors import NotFoundError
from wellspace.common.schema import ShortText, Strict
from wellspace.reports.models import StoredReport


def _storable(text: str) -> str:
    """The database takes every character but this one."""
    return text.replace("\x00", "")


Kind = Literal["problem", "idea", "other"]
Detail = Annotated[ShortText, AfterValidator(_storable)]
Told = Annotated[
    str,
    StringConstraints(min_length=1, max_length=5000, strip_whitespace=True),
    AfterValidator(_storable),
]


class Details(Strict):
    page: Detail
    browser: Detail
    screen: Detail
    language: Detail
    version: Detail


class NewReport(Strict):
    kind: Kind
    text: Told
    contact: Detail = ""
    details: Details
    # Hidden in the form. Programs that fill in every field give themselves away.
    website: ShortText = ""


@dataclass(frozen=True, slots=True)
class Report:
    id: UUID
    kind: str
    text: str
    contact: str
    details: Details
    created_at: datetime
    done: bool


def receive(report: NewReport) -> None:
    if not report.website:
        StoredReport.objects.create(**report.model_dump(exclude={"website"}))


def everything() -> list[Report]:
    """What is still to be dealt with comes first, and the newest on top."""
    return [
        Report(
            row.pk,
            row.kind,
            row.text,
            row.contact,
            Details.model_validate(row.details),
            row.created_at,
            row.done,
        )
        for row in StoredReport.objects.order_by("done", "-created_at")
    ]


def settle(report: UUID, *, done: bool) -> None:
    if not StoredReport.objects.filter(pk=report).update(done=done):
        raise NotFoundError


def delete(report: UUID) -> None:
    StoredReport.objects.filter(pk=report).delete()
