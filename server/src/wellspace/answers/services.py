"""Visits and answers of participants."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from django.db import IntegrityError, transaction
from django.utils import timezone
from pydantic import JsonValue

from wellspace.answers.models import Answer, SetAside, Submission, Visit
from wellspace.common import geometry
from wellspace.common.database import erasing
from wellspace.common.errors import NotFoundError, Problem, RefusedError, refuse
from wellspace.common.geometry import Position
from wellspace.common.schema import Strict
from wellspace.places import contract as places
from wellspace.questiontypes.contract import InvalidAnswerError
from wellspace.surveys import published as surveys

if TYPE_CHECKING:
    from django.db.models import QuerySet

    from wellspace.surveys.document import Questionnaire, SurveyDocument
    from wellspace.surveys.published import Version

_random = random.SystemRandom()


class Shown(Strict):
    question: str
    required: bool


@dataclass(frozen=True, slots=True)
class Begun:
    """A visit that just began."""

    id: UUID
    version: int
    display: str
    shown: list[Shown]


class GivenAnswer(Strict):
    question: str
    state: Literal["answered", "skipped", "untouched"]
    value: JsonValue = None


class NewSubmission(Strict):
    visit: UUID
    position: Position
    answers: list[GivenAnswer]


def start_visit(key: str, *, language: str, station: str | None, consent: bool) -> Begun:
    """Draws the questions once. They stay the same for the whole visit."""
    version = surveys.for_participants(key)
    document = version.document
    needs_consent = any(text.strip() for text in document.consent.values())
    if needs_consent and not consent:
        raise refuse("consent_missing", "Taking part needs your consent.", "consent")
    questionnaire = _questionnaire(document, station)
    shown = _draw(questionnaire)
    visit = Visit.objects.create(
        survey_version_id=version.id,
        language=language if language in document.languages else document.default_language,
        station=station or "",
        questionnaire=questionnaire.key,
        shown=[entry.model_dump() for entry in shown],
        consented_at=timezone.now() if needs_consent else None,
    )
    return Begun(visit.pk, version.number, questionnaire.display, shown)


def _questionnaire(document: SurveyDocument, station_key: str | None) -> Questionnaire:
    """A station that is gone is an error: the default questionnaire is never shown in its place."""
    key = document.default_questionnaire
    if station_key:
        station = document.station(station_key)
        if station is None:
            raise NotFoundError
        key = station.questionnaire or key
    questionnaire = document.questionnaire(key)
    if questionnaire is None:
        raise NotFoundError
    return questionnaire


def _draw(questionnaire: Questionnaire) -> list[Shown]:
    shown = []
    for slot in questionnaire.slots:
        drawn = _random.sample(slot.choices(), slot.drawn())
        shown += [Shown(question=key, required=slot.required) for key in drawn]
    return shown


def shown_in(visit: Visit) -> list[Shown]:
    return [Shown.model_validate(entry) for entry in visit.shown]


def _visit(key: str, visit_id: UUID) -> tuple[Visit, Version]:
    surveys.unlock(key)
    visit = Visit.objects.filter(pk=visit_id).first()
    if visit is None:
        raise NotFoundError
    return visit, surveys.version(key, visit.survey_version_id)


def submit(key: str, submission_id: UUID, new: NewSubmission) -> Submission:
    """Saves everything or nothing. Sending the same submission again changes nothing."""
    visit, version = _visit(key, new.visit)
    saved = Submission.objects.filter(pk=submission_id, visit=visit).first()
    if saved:
        return saved
    if not version.takes_answers:
        raise surveys.ClosedError(version.document)
    rows = _checked(visit, version, new)
    try:
        return _save(visit, version, submission_id, new.position, rows)
    except IntegrityError:
        # The same submission arrived twice at the same moment, and the other one was faster.
        twin = Submission.objects.filter(pk=submission_id, visit=visit).first()
        if twin is None:
            raise NotFoundError from None
        return twin


@transaction.atomic
def _save(
    visit: Visit, version: Version, submission_id: UUID, position: Position, rows: list[Answer]
) -> Submission:
    submission = Submission.objects.create(
        id=submission_id,
        visit=visit,
        survey_id=version.survey,
        approval=Submission.Approval.WAITING
        if version.document.others_answers.approval
        else Submission.Approval.APPROVED,
        **position.model_dump(),
    )
    for row in rows:
        row.submission = submission
    Answer.objects.bulk_create(rows)
    return submission


def _checked(visit: Visit, version: Version, new: NewSubmission) -> list[Answer]:
    boundary = places.boundary(version.place)
    if not geometry.contains(boundary, (new.position.e, new.position.n)):
        raise refuse("outside", "This spot lies outside the area of the survey.", "position")
    shown = {entry.question: entry.required for entry in shown_in(visit)}
    given = {answer.question: answer for answer in new.answers}
    if len(given) != len(new.answers) or given.keys() - shown.keys():
        raise refuse("not_shown", "There are answers to questions that were not shown.", "answers")
    rows, found = [], []
    for key, required in shown.items():
        answer = given.get(key, GivenAnswer(question=key, state="skipped"))
        try:
            rows.append(_row(version.document, answer, required=required))
        except InvalidAnswerError as error:
            found.append(Problem("invalid_answer", str(error), f"answers.{key}"))
    if found:
        raise RefusedError(found)
    return rows


def _row(document: SurveyDocument, answer: GivenAnswer, *, required: bool) -> Answer:
    question = document.question(answer.question)
    if question is None:
        raise InvalidAnswerError(f"{answer.question}: unknown question")
    if answer.state == "answered":
        return Answer(question=answer.question, state=answer.state, value=question.check(answer.value))
    if required:
        raise InvalidAnswerError(f"{answer.question}: an answer is required")
    if answer.value is not None or (answer.state == "untouched" and not question.can_stay_untouched):
        raise InvalidAnswerError(f"{answer.question}: contradicts itself")
    return Answer(question=answer.question, state=answer.state)


def withdraw(key: str, submission_id: UUID, visit_id: UUID) -> None:
    """The participant takes the answer back: its content goes, only the fact remains."""
    visit, _ = _visit(key, visit_id)
    with erasing():
        found = Submission.objects.select_for_update().filter(pk=submission_id, visit=visit).first()
        if found is None:
            raise NotFoundError
        if found.withdrawn_at is None:
            Answer.objects.filter(submission=found).delete()
            Submission.objects.filter(pk=found.pk).update(withdrawn_at=timezone.now(), e=None, n=None, h=None)


def visible_to_participants(
    version: Version, limit: int = 5000
) -> tuple[SurveyDocument, QuerySet[Submission]]:
    """Approved answers, newest first, if the owner shows them at all."""
    document = version.document
    submissions = Submission.objects.filter(
        survey_id=version.survey, approval=Submission.Approval.APPROVED, withdrawn_at=None
    ).exclude(set_aside__in=SetAside.objects.filter(undone_at=None))
    if not document.others_answers.shown:
        submissions = submissions.none()
    return document, submissions.prefetch_related("answers").order_by("-created_at")[:limit]


def erase(project_id: UUID) -> None:
    """Removes a deleted project's answers. Call inside `erasing()`."""
    Submission.objects.filter(survey__project_id=project_id).delete()
    Visit.objects.filter(survey_version__survey__project_id=project_id).delete()
