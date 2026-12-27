"""Versions of surveys: what participants see. They never change."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING

from django.db.models import TextField
from django.db.models.functions import Cast
from django.utils import timezone

from wellspace.common.errors import NotFoundError
from wellspace.common.lock import open_project_of
from wellspace.projects import contract as projects
from wellspace.surveys.document import SurveyDocument
from wellspace.surveys.models import SurveyVersion
from wellspace.wording import contract as wording

if TYPE_CHECKING:
    from datetime import datetime
    from uuid import UUID

    from django.db.models import QuerySet

    from wellspace.common.schema import Text
    from wellspace.projects.contract import Access
    from wellspace.surveys import models

# Someone may be in the middle of answering when the survey closes.
GRACE = timedelta(hours=1)


class ClosedError(NotFoundError):
    """The survey was published, but is over."""

    title: Text
    message: Text
    default_language: str

    def __init__(self, version: Version) -> None:
        super().__init__("closed")
        self.title = version.document.title
        self.message = words(version)["closed"]
        self.default_language = version.document.default_language


@dataclass(frozen=True, slots=True)
class Version:
    id: UUID
    survey: UUID
    key: str
    project: projects.Project
    number: int
    published_at: datetime
    document: SurveyDocument
    frozen_words: wording.Words
    place: UUID
    takes_answers: bool


def _takes_answers(survey: models.Survey) -> bool:
    return survey.open or (survey.closed_at is not None and survey.closed_at > timezone.now() - GRACE)


def _version(row: SurveyVersion, project: projects.Project) -> Version:
    return Version(
        id=row.pk,
        survey=row.survey_id,
        key=row.survey.key,
        project=project,
        number=row.number,
        published_at=row.published_at,
        document=SurveyDocument.model_validate(row.document),
        frozen_words=row.words,
        place=row.place_version_id,
        takes_answers=_takes_answers(row.survey),
    )


def words(version: Version) -> wording.Words:
    """What the survey app says, as it was when this version was published. Texts that only came with a later
    update of Wellspace are said as they are now."""
    document = version.document
    now = wording.of_project(version.project.id)
    return wording.spoken(now | version.frozen_words, document.languages, document.default_language)


def versions(who: Access, survey_id: UUID) -> list[Version]:
    rows = SurveyVersion.objects.filter(survey_id=survey_id, survey__project_id=who.project.id)
    return [_version(row, who.project) for row in rows.select_related("survey").order_by("number")]


def unlock(key: str) -> None:
    """Participants belong to no project. The address of a survey lets them into this one."""
    open_project_of("project_of_survey", key)


def for_participants(key: str) -> Version:
    """Unpublished, deleted and unknown surveys cannot be told apart."""
    unlock(key)
    rows = SurveyVersion.objects.select_related("survey").filter(survey__key=key)
    newest = rows.order_by("-number").first()
    if newest is None:
        raise NotFoundError
    found = _version(newest, projects.find(newest.survey.project_id))
    if not newest.survey.open:
        raise ClosedError(found)
    return found


def version(key: str, version_id: UUID) -> Version:
    """Call `unlock` first."""
    row = SurveyVersion.objects.select_related("survey").filter(survey__key=key, pk=version_id).first()
    if row is None:
        raise NotFoundError
    return _version(row, projects.find(row.survey.project_id))


def is_public(place_version_id: UUID) -> bool:
    """Whether a survey that participants can open, or could until a moment ago, shows this place."""
    return _somewhere(SurveyVersion.objects.filter(place_version_id=place_version_id))


def shows_picture(picture_id: UUID) -> bool:
    """The same for a picture. Its number is random, so it stands nowhere by chance."""
    texts = SurveyVersion.objects.annotate(text=Cast("document", TextField()))
    return _somewhere(texts.filter(text__contains=str(picture_id)))


def _somewhere(rows: QuerySet[SurveyVersion]) -> bool:
    surveys = [row.survey for row in rows.select_related("survey").defer("document", "survey__draft")]
    in_use = next((survey for survey in surveys if _takes_answers(survey)), None)
    if in_use is None:
        return False
    try:
        projects.find(in_use.project_id)
    except NotFoundError:
        return False
    return True


def version_ids(project_id: UUID) -> list[UUID]:
    rows = SurveyVersion.objects.filter(survey__project_id=project_id)
    return list(rows.values_list("pk", flat=True))
