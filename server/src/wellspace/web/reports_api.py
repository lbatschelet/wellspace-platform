"""Problems and ideas: anybody tells them, administrators read them."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from typing import Self
from uuid import UUID

from django.http import HttpRequest
from ninja import Router, Status

from wellspace.common.schema import Strict
from wellspace.reports import contract as reports
from wellspace.web import guard

telling = Router(tags=["reports"])
router = Router(tags=["reports"], auth=guard.signed_in)


class ReportOut(Strict):
    id: UUID
    kind: str
    text: str
    contact: str
    details: reports.Details
    created_at: datetime
    done: bool

    @classmethod
    def of(cls, report: reports.Report) -> Self:
        return cls(**asdict(report))


class SettledIn(Strict):
    done: bool


@telling.post("/reports", response={204: None})
def report(request: HttpRequest, body: reports.NewReport) -> Status[None]:
    guard.limit(request, guard.REPORTS)
    reports.receive(body)
    return Status(204, None)


@router.get("/reports", response=list[ReportOut])
def list_reports(request: HttpRequest) -> list[ReportOut]:
    guard.administrator(request)
    return [ReportOut.of(found) for found in reports.everything()]


@router.put("/reports/{report}", response={204: None})
def settle_report(request: HttpRequest, report: UUID, body: SettledIn) -> Status[None]:
    guard.administrator(request)
    reports.settle(report, done=body.done)
    return Status(204, None)


@router.delete("/reports/{report}", response={204: None})
def delete_report(request: HttpRequest, report: UUID) -> Status[None]:
    guard.administrator(request)
    reports.delete(report)
    return Status(204, None)
