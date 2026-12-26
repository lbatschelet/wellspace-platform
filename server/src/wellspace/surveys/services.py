"""Surveys: a draft that owners edit, and published versions that never change."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

from django.db import IntegrityError, transaction
from django.db.models import Count, Max
from django.utils import timezone

from wellspace.common.errors import ConflictError, NotFoundError, Problem, RefusedError, refuse
from wellspace.common.lock import open_project_of
from wellspace.places import services as places
from wellspace.projects import contract as projects
from wellspace.surveys import checks
from wellspace.surveys.document import SurveyDocument
from wellspace.surveys.models import Survey, SurveyVersion

if TYPE_CHECKING:
    from uuid import UUID

    from django.db.models import QuerySet

    from wellspace.places.models import PlaceVersion
    from wellspace.projects.contract import Access

# Someone may be in the middle of answering when the survey closes.
GRACE = timedelta(hours=1)
# For lists: how many versions were published.
PUBLISHED = Count("versions")


class ClosedError(NotFoundError):
    """The survey was published, but is over."""

    def __init__(self, document: SurveyDocument) -> None:
        super().__init__("closed")
        self.title = document.title
        self.default_language = document.default_language


def of_project(who: Access) -> QuerySet[Survey]:
    return Survey.objects.filter(project_id=who.project.id).order_by("created_at")


def get(who: Access, survey_id: UUID) -> Survey:
    survey = of_project(who).filter(pk=survey_id).first()
    if survey is None:
        raise NotFoundError
    return survey


@transaction.atomic
def create(who: Access, key: str, document: SurveyDocument) -> Survey:
    who.require_owner()
    try:
        with transaction.atomic():
            survey = Survey.objects.create(
                project_id=who.project.id, key=key, draft=document.model_dump(mode="json")
            )
    except IntegrityError as error:
        raise refuse("address_taken", "This web address is already in use.", "key") from error
    projects.record(who, "survey.created", key)
    return survey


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
    return survey


def _locked(who: Access, survey_id: UUID) -> Survey:
    survey = Survey.objects.select_for_update().filter(pk=survey_id, project_id=who.project.id).first()
    if survey is None:
        raise NotFoundError
    return survey


def _lost(survey: Survey, new: SurveyDocument) -> list[Problem]:
    """What was published before and would disappear or become something else. Answers may depend on it."""
    old = latest(survey)
    if old is None:
        return []
    before = read(old)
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


def _place_version(who: Access, document: SurveyDocument) -> PlaceVersion | None:
    return places.newest_ready(document.place, who.project.id) if document.place else None


def missing(who: Access, survey_id: UUID) -> list[Problem]:
    """What keeps the current draft from being published."""
    document = SurveyDocument.model_validate(get(who, survey_id).draft)
    place = _place_version(who, document)
    return checks.problems(document, places.boundary(place) if place else None)


@transaction.atomic
def publish(who: Access, survey_id: UUID, revision: int) -> SurveyVersion:
    """Freezes the draft as a new version and opens the survey."""
    who.require_owner()
    survey = _locked(who, survey_id)
    if survey.revision != revision:
        raise ConflictError
    document = SurveyDocument.model_validate(survey.draft)
    place = _place_version(who, document)
    found = checks.problems(document, places.boundary(place) if place else None)
    if found or place is None:
        raise RefusedError(found)
    number = (survey.versions.aggregate(last=Max("number"))["last"] or 0) + 1
    version = SurveyVersion.objects.create(
        survey=survey,
        number=number,
        document=survey.draft,
        place_version=place,
        published_by_id=who.person.id,
    )
    survey.open, survey.closed_at = True, None
    survey.save(update_fields=["open", "closed_at"])
    projects.record(who, "survey.published", survey.key, {"version": number})
    return version


@transaction.atomic
def set_open(who: Access, survey_id: UUID, *, is_open: bool) -> Survey:
    who.require_owner()
    survey = _locked(who, survey_id)
    if latest(survey) is None:
        raise refuse("not_published", "Publish the survey first.")
    if survey.open != is_open:
        survey.open, survey.closed_at = is_open, None if is_open else timezone.now()
        survey.save(update_fields=["open", "closed_at"])
        projects.record(who, "survey.opened" if is_open else "survey.closed", survey.key)
    return survey


def versions(survey: Survey) -> QuerySet[SurveyVersion]:
    return SurveyVersion.objects.filter(survey=survey).select_related("place_version").order_by("number")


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
        SurveyVersion.objects.select_related("survey__project", "place_version")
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


def erase(project_id: UUID) -> None:
    """Removes a deleted project's surveys. Call inside `erasing()`."""
    Survey.objects.filter(project_id=project_id).delete()
