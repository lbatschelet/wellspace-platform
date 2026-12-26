"""Versions of surveys: what participants see. They never change."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

from django.utils import timezone

from wellspace.common.errors import NotFoundError
from wellspace.common.lock import open_project_of
from wellspace.surveys.document import SurveyDocument
from wellspace.surveys.models import SurveyVersion

if TYPE_CHECKING:
    from uuid import UUID

    from django.db.models import QuerySet

    from wellspace.surveys.models import Survey

# Someone may be in the middle of answering when the survey closes.
GRACE = timedelta(hours=1)


class ClosedError(NotFoundError):
    """The survey was published, but is over."""

    def __init__(self, document: SurveyDocument) -> None:
        super().__init__("closed")
        self.title = document.title
        self.default_language = document.default_language


def versions(survey: Survey) -> QuerySet[SurveyVersion]:
    return SurveyVersion.objects.filter(survey=survey).order_by("number")


def latest(survey: Survey) -> SurveyVersion | None:
    return versions(survey).last()


def read(version: SurveyVersion) -> SurveyDocument:
    return SurveyDocument.model_validate(version.document)


def unlock(key: str) -> None:
    """Participants belong to no project. The address of a survey lets them into this one."""
    open_project_of("project_of_survey", key)


def for_participants(key: str) -> SurveyVersion:
    """The version a new visitor gets. Unpublished and unknown surveys cannot be told apart."""
    unlock(key)
    version = (
        SurveyVersion.objects.select_related("survey__project")
        .filter(survey__key=key, survey__project__deleted_at=None)
        .order_by("-number")
        .first()
    )
    if version is None:
        raise NotFoundError
    if not version.survey.open:
        raise ClosedError(read(version))
    return version


def accepts_answers(survey: Survey) -> bool:
    return survey.open or (survey.closed_at is not None and survey.closed_at > timezone.now() - GRACE)


def is_public(place_version_id: UUID) -> bool:
    """Whether a survey that participants can open, or could until a moment ago, shows this place."""
    shown = SurveyVersion.objects.select_related("survey").filter(
        place_version_id=place_version_id, survey__project__deleted_at=None
    )
    return any(accepts_answers(version.survey) for version in shown)
