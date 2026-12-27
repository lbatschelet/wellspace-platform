"""Surveys: a draft that owners edit, and published versions that never change."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from django.db import IntegrityError, transaction
from django.db.models import Count
from django.utils import timezone

from wellspace.common.errors import ConflictError, NotFoundError, Problem, RefusedError, refuse
from wellspace.files import contract as files
from wellspace.places import contract as places
from wellspace.projects import contract as projects
from wellspace.surveys import checks, models
from wellspace.surveys.document import SurveyDocument
from wellspace.surveys.models import SurveyVersion
from wellspace.wording import contract as wording

if TYPE_CHECKING:
    from datetime import datetime
    from uuid import UUID

    from wellspace.projects.contract import Access


@dataclass(frozen=True, slots=True)
class Published:
    number: int
    at: datetime
    changed: bool
    place: UUID


@dataclass(frozen=True, slots=True)
class Survey:
    id: UUID
    key: str
    document: SurveyDocument
    revision: int
    open: bool
    published: list[Published]


@dataclass(frozen=True, slots=True)
class Summary:
    id: UUID
    key: str
    title: dict[str, str]
    open: bool
    published: int


def _survey(row: models.Survey) -> Survey:
    versions = SurveyVersion.objects.filter(survey=row).order_by("number")
    document = SurveyDocument.model_validate(row.draft)
    words = _spoken(document, wording.of_project(row.project_id))
    return Survey(
        id=row.pk,
        key=row.key,
        document=document,
        revision=row.revision,
        open=row.open,
        published=[
            Published(v.number, v.published_at, _changed(v, row.draft, words), v.place_version_id)
            for v in versions
        ],
    )


def _spoken(document: SurveyDocument, words: wording.Words) -> wording.Words:
    return wording.spoken(words, document.languages, document.default_language)


def _changed(version: SurveyVersion, draft: object, words: wording.Words) -> bool:
    """Whether publishing again would change something for participants. Texts that this version does not have
    are said as they are now."""
    return bool(version.document != draft or words | version.words != words)


def of_project(who: Access) -> list[Summary]:
    """Without the drafts, which can be large and which no list shows."""
    rows = models.Survey.objects.filter(project_id=who.project.id).order_by("created_at")
    fields = ("pk", "key", "draft__title", "open", "published")
    return [Summary(*row) for row in rows.annotate(published=Count("versions")).values_list(*fields)]


def get(who: Access, survey_id: UUID) -> Survey:
    survey = models.Survey.objects.filter(pk=survey_id, project_id=who.project.id).first()
    if survey is None:
        raise NotFoundError
    return _survey(survey)


@transaction.atomic
def create(who: Access, key: str, document: SurveyDocument) -> Survey:
    who.require_owner()
    try:
        with transaction.atomic():
            survey = models.Survey.objects.create(
                project_id=who.project.id, key=key, draft=document.model_dump(mode="json")
            )
    except IntegrityError as error:
        raise refuse("address_taken", "This web address is already in use.", "key") from error
    projects.record(who, "survey.created", key)
    return _survey(survey)


@transaction.atomic
def save_draft(who: Access, survey_id: UUID, revision: int, document: SurveyDocument) -> Survey:
    """Saves only if nobody else saved since `revision`."""
    who.require_owner()
    survey = _locked(who, survey_id)
    if survey.revision != revision:
        raise ConflictError
    lost = _lost(survey, document)
    if lost:
        raise RefusedError(lost)
    survey.draft = document.model_dump(mode="json")
    survey.revision += 1
    survey.save(update_fields=["draft", "revision"])
    projects.record(who, "survey.saved", survey.key, {"revision": survey.revision})
    return _survey(survey)


def _newest(survey: models.Survey) -> SurveyVersion | None:
    return SurveyVersion.objects.filter(survey=survey).order_by("number").last()


def _locked(who: Access, survey_id: UUID) -> models.Survey:
    survey = models.Survey.objects.select_for_update().filter(pk=survey_id, project_id=who.project.id).first()
    if survey is None:
        raise NotFoundError
    return survey


def _lost(survey: models.Survey, new: SurveyDocument) -> list[Problem]:
    """What was published before and would disappear or become something else. Answers may depend on it."""
    old = _newest(survey)
    if old is None:
        return []
    before = SurveyDocument.model_validate(old.document)
    found = []
    for name, entries, kept in (
        ("questions", before.questions, {q.key for q in new.questions}),
        ("stations", before.stations, {s.key for s in new.stations}),
        ("questionnaires", before.questionnaires, {q.key for q in new.questionnaires}),
    ):
        for entry in entries:
            if entry.key not in kept:
                message = f"“{entry.key}” was already published. Retire it instead of deleting it."
                found.append(Problem("already_published", message, f"{name}.{entry.key}"))
    types = {q.key: q.type for q in new.questions}
    for question in before.questions:
        if types.get(question.key, question.type) != question.type:
            message = f"“{question.key}” was already published as another type. Create a new question."
            found.append(Problem("type_changed", message, f"questions.{question.key}"))
    return found


def _place_version(who: Access, document: SurveyDocument) -> places.Version | None:
    return places.newest_ready(document.place, who.project.id) if document.place else None


def missing(who: Access, survey_id: UUID) -> list[Problem]:
    """What keeps the current draft from being published."""
    document = get(who, survey_id).document
    return checks.problems(document, _around(who, document, _place_version(who, document)))


def _around(who: Access, document: SurveyDocument, place: places.Version | None) -> checks.Around:
    return checks.Around(
        boundary=places.boundary(place.id) if place else None,
        words=wording.of_project(who.project.id),
        ready_pictures=files.ready_pictures(who.project.id, document.pictures()),
    )


@transaction.atomic
def publish(who: Access, survey_id: UUID, revision: int) -> Survey:
    """Freezes the draft as a new version and opens the survey."""
    who.require_owner()
    survey = _locked(who, survey_id)
    if survey.revision != revision:
        raise ConflictError
    document = SurveyDocument.model_validate(survey.draft)
    place = _place_version(who, document)
    around = _around(who, document, place)
    found = checks.problems(document, around)
    if found or place is None:
        raise RefusedError(found)
    newest = _newest(survey)
    number = newest.number + 1 if newest else 1
    SurveyVersion.objects.create(
        survey=survey,
        number=number,
        document=survey.draft,
        words=_spoken(document, around.words),
        place_version_id=place.id,
        published_by_id=who.person.id,
    )
    survey.open, survey.closed_at = True, None
    survey.save(update_fields=["open", "closed_at"])
    projects.record(who, "survey.published", survey.key, {"version": number})
    return _survey(survey)


@transaction.atomic
def set_open(who: Access, survey_id: UUID, *, is_open: bool) -> Survey:
    who.require_owner()
    survey = _locked(who, survey_id)
    if _newest(survey) is None:
        raise refuse("not_published", "Publish the survey first.")
    if survey.open != is_open:
        survey.open, survey.closed_at = is_open, None if is_open else timezone.now()
        survey.save(update_fields=["open", "closed_at"])
        projects.record(who, "survey.opened" if is_open else "survey.closed", survey.key)
    return _survey(survey)


def erase(project_id: UUID) -> None:
    """Removes a deleted project's surveys. Call inside `erasing()`."""
    models.Survey.objects.filter(project_id=project_id).delete()
