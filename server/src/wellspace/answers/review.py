"""What project members do with answers. The answers themselves stay as they were given."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.utils import timezone

from wellspace.answers.models import SetAside, Submission
from wellspace.common.errors import NotFoundError, refuse
from wellspace.projects import contract as projects
from wellspace.surveys import contract as surveys

if TYPE_CHECKING:
    from uuid import UUID

    from django.db.models import QuerySet

    from wellspace.projects.contract import Access
    from wellspace.surveys.contract import Survey

Shelf = Literal["all", "waiting", "approved", "rejected", "set_aside"]

Approval = Literal["waiting", "approved", "rejected"]

ACTIVE_NOTES = SetAside.objects.filter(undone_at=None)


def submissions(who: Access, survey_id: UUID, shelf: Shelf = "all") -> QuerySet[Submission]:
    """Newest first, everything loaded that a list or a download needs."""
    found = Submission.objects.filter(survey_id=surveys.get(who, survey_id).id, withdrawn_at=None)
    if shelf == "set_aside":
        found = found.filter(set_aside__in=ACTIVE_NOTES)
    elif shelf != "all":
        found = found.filter(approval=shelf).exclude(set_aside__in=ACTIVE_NOTES)
    notes = Prefetch("set_aside", ACTIVE_NOTES.select_related("by"), to_attr="active_notes")
    return (
        found.select_related("visit__survey_version", "approval_by")
        .prefetch_related("answers", notes)
        .order_by("-created_at", "pk")
    )


def note(submission: Submission) -> SetAside | None:
    """Why the submission is set aside, if it is. Only for rows from `submissions`."""
    notes: list[SetAside] = getattr(submission, "active_notes", [])
    return notes[0] if notes else None


def counts(who: Access) -> dict[UUID, dict[str, int]]:
    """Per survey: how many answers there are, and how many wait for approval."""
    rows = (
        Submission.objects.filter(survey__project_id=who.project.id, withdrawn_at=None)
        .values("survey")
        .annotate(total=Count("pk"), waiting=Count("pk", filter=Q(approval="waiting")))
    )
    return {row["survey"]: {"total": row["total"], "waiting": row["waiting"]} for row in rows}


def _selected(who: Access, survey: Survey, ids: list[UUID]) -> QuerySet[Submission]:
    who.require_owner()
    found = Submission.objects.filter(survey_id=survey.id, withdrawn_at=None, pk__in=ids)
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
    for submission in _selected(who, survey, ids).exclude(set_aside__in=ACTIVE_NOTES):
        SetAside.objects.create(submission=submission, reason=reason, by_id=who.person.id)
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
