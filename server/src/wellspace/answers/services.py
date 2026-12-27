"""Visits and answers of participants."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from django.db import IntegrityError, transaction
from django.utils import timezone
from pydantic import JsonValue

from wellspace.answers.models import ACTIVE_NOTES, Answer, Submission, Visit, position_of
from wellspace.common import geometry
from wellspace.common.database import erasing
from wellspace.common.errors import NotFoundError, Problem, RefusedError, refuse
from wellspace.common.geometry import Position
from wellspace.common.schema import Strict
from wellspace.files import contract as files
from wellspace.places import contract as places
from wellspace.questiontypes.contract import InvalidAnswerError
from wellspace.surveys import contract as surveys

if TYPE_CHECKING:
    from collections.abc import Collection
    from datetime import datetime

    from django.core.files.uploadedfile import UploadedFile

    from wellspace.questiontypes.contract import Question
    from wellspace.surveys.contract import Questionnaire, SurveyDocument, Version

_random = random.SystemRandom()
MOST_OTHERS = 5000


class Shown(Strict):
    question: str
    required: bool


@dataclass(frozen=True, slots=True)
class Begun:
    """A visit that just began."""

    id: UUID
    version: int
    shown: list[Shown]


class GivenAnswer(Strict):
    question: str
    state: Literal["answered", "skipped", "untouched"]
    value: JsonValue = None


@dataclass(frozen=True, slots=True)
class Saved:
    id: UUID
    at: datetime
    waits_for_approval: bool


@dataclass(frozen=True, slots=True)
class Other:
    """What participants see of somebody else's submission."""

    id: UUID
    position: Position
    floor: str
    answers: dict[str, JsonValue]


class NewSubmission(Strict):
    visit: UUID
    position: Position
    # Apps from before there were floors do not send it.
    floor: str = ""
    answers: list[GivenAnswer]


def start_visit(key: str, *, language: str, station: str | None, consent: bool) -> Begun:
    """Draws the questions once. They stay the same for the whole visit."""
    version = surveys.for_participants(key)
    document = version.document
    needs_consent = any(text.strip() for text in document.consent.values())
    if needs_consent and not consent:
        raise refuse("consent_missing", "Taking part needs your consent.", "consent")
    questionnaire = _questionnaire(document, station)
    shown = _place_first(document, _draw(questionnaire))
    visit = Visit.objects.create(
        survey_version_id=version.id,
        language=language if language in document.languages else document.default_language,
        station=station or "",
        questionnaire=questionnaire.key,
        shown=[entry.model_dump() for entry in shown],
        consented_at=timezone.now() if needs_consent else None,
    )
    return Begun(visit.pk, version.number, shown)


def _questionnaire(document: SurveyDocument, station_key: str | None) -> Questionnaire:
    """A station that is gone is an error: the default questionnaire is never shown in its place."""
    key = document.default_questionnaire
    if station_key:
        station = document.station(station_key)
        if station is None:
            raise NotFoundError
        key = station.questionnaire or key
    # Only surveys whose questionnaires exist can be published.
    return next(entry for entry in document.questionnaires if entry.key == key)


def _draw(questionnaire: Questionnaire) -> list[Shown]:
    shown = []
    for slot in questionnaire.slots:
        drawn = _random.sample(slot.choices(), slot.drawn())
        shown += [Shown(question=key, required=slot.required) for key in drawn]
    return shown


def _place_first(document: SurveyDocument, shown: list[Shown]) -> list[Shown]:
    """What is about the person comes last. Otherwise the order stays."""
    about_person = {question.key for question in document.questions if question.about_person}
    return sorted(shown, key=lambda entry: entry.question in about_person)


def _visit(key: str, visit_id: UUID) -> tuple[Visit, Version]:
    surveys.unlock(key)
    visit = Visit.objects.filter(pk=visit_id).first()
    if visit is None:
        raise NotFoundError
    return visit, surveys.version(key, visit.survey_version_id)


def receive(key: str, visit_id: UUID, question: str, number: UUID, upload: UploadedFile[bytes]) -> None:
    """Stores a file for a question of this visit. The answer that names it comes after it."""
    visit, version = _visit(key, visit_id)
    if not version.takes_answers:
        raise surveys.ClosedError(version)
    asked = version.document.question(question)
    if asked is None or asked.takes is None or question not in {entry["question"] for entry in visit.shown}:
        raise refuse("takes_no_file", "This question takes no file.", "question")
    files.receive(
        number, files.Purpose(version.project.id, visit.pk, question), files.Kind(asked.takes), upload
    )


def submit(key: str, submission_id: UUID, new: NewSubmission) -> Saved:
    """Saves everything or nothing. Sending the same submission again changes nothing."""
    visit, version = _visit(key, new.visit)
    saved = Submission.objects.filter(pk=submission_id, visit=visit).first()
    if saved:
        return _confirmed(saved)
    if not version.takes_answers:
        raise surveys.ClosedError(version)
    rows = _checked(visit, version, new)
    try:
        return _confirmed(_save(visit, version, submission_id, new, rows))
    except IntegrityError:
        # The same submission arrived twice at the same moment, and the other one was faster.
        twin = Submission.objects.filter(pk=submission_id, visit=visit).first()
        if twin is None:
            raise NotFoundError from None
        return _confirmed(twin)


def _confirmed(saved: Submission) -> Saved:
    return Saved(saved.pk, saved.created_at, saved.approval == Submission.Approval.WAITING)


@transaction.atomic
def _save(
    visit: Visit, version: Version, submission_id: UUID, new: NewSubmission, rows: list[Answer]
) -> Submission:
    submission = Submission.objects.create(
        id=submission_id,
        visit=visit,
        survey_id=version.survey,
        approval=Submission.Approval.WAITING
        if version.document.others_answers.approval
        else Submission.Approval.APPROVED,
        floor=new.floor,
        **new.position.model_dump(),
    )
    for row in rows:
        row.submission = submission
    Answer.objects.bulk_create(rows)
    for row in rows:
        if numbers := _files(version, row):
            files.claim(submission.pk, visit.pk, row.question, numbers)
    return submission


def _files(version: Version, answer: Answer) -> list[UUID]:
    question = version.document.question(answer.question)
    return question.files(answer.value) if question and answer.state == Answer.State.ANSWERED else []


def _checked(visit: Visit, version: Version, new: NewSubmission) -> list[Answer]:
    boundary = places.boundary(version.place)
    if _outside(boundary, [new.position]):
        raise refuse("outside", "This spot lies outside the area of the survey.", "position")
    # None of them only where the survey has none.
    if new.floor not in ({floor.key for floor in version.document.floors} or {""}):
        raise refuse("unknown_floor", "Choose one of the floors of this survey.", "floor")
    shown = {entry["question"]: entry["required"] for entry in visit.shown}
    given = {answer.question: answer for answer in new.answers}
    if len(given) != len(new.answers) or given.keys() - shown.keys():
        raise refuse("not_shown", "There are answers to questions that were not shown.", "answers")
    questions = {question.key: question for question in version.document.questions}
    rows, found = [], []
    for key, required in shown.items():
        answer = given.get(key, GivenAnswer(question=key, state="skipped"))
        try:
            row = _row(questions[key], answer, required=required)
        except InvalidAnswerError as error:
            found.append(Problem("invalid_answer", str(error), f"answers.{key}"))
            continue
        if row.state == Answer.State.ANSWERED and _outside(boundary, questions[key].spots(row.value)):
            found.append(Problem("outside", "A spot lies outside the area.", f"answers.{key}"))
        rows.append(row)
    if found:
        raise RefusedError(found)
    return rows


def _outside(boundary: list[geometry.Point], spots: list[Position]) -> bool:
    return not all(geometry.contains(boundary, (spot.e, spot.n)) for spot in spots)


def _row(question: Question, answer: GivenAnswer, *, required: bool) -> Answer:
    if answer.state == "answered":
        value = question.check(answer.value)
        if required and not question.complete(value):
            raise InvalidAnswerError(f"{answer.question}: every part needs an answer")
        return Answer(question=answer.question, state=answer.state, value=value)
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
            _empty([found.pk])


def withdrawn() -> list[UUID]:
    """For the list that goes into every backup."""
    return [row.pk for row in Submission.objects.exclude(withdrawn_at=None).order_by("pk")]


def withdraw_again(ids: Collection[UUID]) -> None:
    """After a backup was restored that is older than these withdrawals. It may not know all of them."""
    with erasing():
        _empty(ids)


def _empty(ids: Collection[UUID]) -> None:
    Answer.objects.filter(submission_id__in=ids).delete()
    Submission.objects.filter(pk__in=ids, withdrawn_at=None).update(
        withdrawn_at=timezone.now(), e=None, n=None, h=None, floor=""
    )
    files.forget(ids)


def others(version: Version) -> list[Other]:
    """The newest first, if the owner shows them at all.

    Of each only the chosen questions, and the one that colours the markers.
    """
    wishes = version.document.others_answers
    if not wishes.shown:
        return []
    visible = {*wishes.questions, version.document.marker_question}
    rows = Submission.objects.filter(
        survey_id=version.survey, approval=Submission.Approval.APPROVED, withdrawn_at=None
    ).exclude(set_aside__in=ACTIVE_NOTES)
    return [
        Other(
            id=row.pk,
            position=position_of(row),
            floor=row.floor,
            answers=_seen(version, [answer for answer in row.answers.all() if answer.question in visible]),
        )
        for row in rows.prefetch_related("answers").order_by("-created_at", "pk")[:MOST_OTHERS]
    ]


def _seen(version: Version, given: list[Answer]) -> dict[str, JsonValue]:
    questions = {question.key: question for question in version.document.questions}
    seen = {
        answer.question: questions[answer.question].for_others(answer.value)
        for answer in given
        if answer.state == Answer.State.ANSWERED
    }
    return {key: value for key, value in seen.items() if value is not None}


def erase(project_id: UUID) -> None:
    """Removes a deleted project's answers. Call inside `erasing()`."""
    versions = surveys.version_ids(project_id)
    Submission.objects.filter(visit__survey_version_id__in=versions).delete()
    Visit.objects.filter(survey_version_id__in=versions).delete()
