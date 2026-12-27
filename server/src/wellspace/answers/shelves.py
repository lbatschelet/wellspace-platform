"""Where a submission stands: every survey sorts its submissions onto the same shelves."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, get_args

from django.db.models import Count, Exists, OuterRef, Q

from wellspace.answers.models import ACTIVE_NOTES, Submission

if TYPE_CHECKING:
    from collections.abc import Iterable
    from uuid import UUID

    from django.db.models import QuerySet

Shelf = Literal["all", "waiting", "approved", "rejected", "set_aside"]


def given_to(surveys: Iterable[UUID]) -> QuerySet[Submission]:
    """Without what was taken back."""
    return Submission.objects.filter(survey_id__in=surveys, withdrawn_at=None)


def on(shelf: Shelf) -> Q:
    aside = Q(Exists(ACTIVE_NOTES.filter(submission=OuterRef("pk"))))
    if shelf == "all":
        return Q()
    return aside if shelf == "set_aside" else Q(approval=shelf) & ~aside


def sizes(found: QuerySet[Submission]) -> dict[Shelf, int]:
    """How many of these are on each shelf."""
    shelves: tuple[Shelf, ...] = get_args(Shelf)
    counts = found.aggregate(**{f"on_{shelf}": Count("pk", filter=on(shelf)) for shelf in shelves})
    return {shelf: counts[f"on_{shelf}"] for shelf in shelves}
