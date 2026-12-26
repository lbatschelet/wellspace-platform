"""What the survey app uses. Open to everyone, so it says nothing about owners or other projects."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from django.http import HttpRequest
from ninja import Router, Status

from wellspace.answers import services as answers
from wellspace.common.geometry import Position, View
from wellspace.common.schema import RichText, Strict, Text
from wellspace.projects import contract as projects
from wellspace.questiontypes.contract import Question
from wellspace.surveys import services as surveys
from wellspace.surveys.document import Palette, SurveyDocument
from wellspace.web import guard
from wellspace.web.schemas import ProjectLook, place_url, position_of

if TYPE_CHECKING:
    from wellspace.surveys.models import SurveyVersion

router = Router(tags=["survey"])


class StationOut(Strict):
    key: str
    name: Text
    position: Position | None
    view: View | None


class ProjectForParticipants(ProjectLook):
    name: str


class SurveyForParticipants(Strict):
    version: int
    title: Text
    languages: list[str]
    default_language: str
    info: RichText
    consent: RichText
    place: str
    questions: list[Question]
    stations: list[StationOut]
    others_shown: bool
    others_need_approval: bool
    marker_question: str | None
    palette: Palette
    project: ProjectForParticipants


class VisitIn(Strict):
    language: str
    station: str | None = None
    consent: bool = False


class VisitOut(Strict):
    id: UUID
    version: int
    display: str
    shown: list[answers.Shown]


class SavedOut(Strict):
    id: UUID
    saved_at: datetime
    waits_for_approval: bool


class OthersAnswer(Strict):
    id: UUID
    position: Position
    # Only questions the owner chose to show, and the one that colours the markers.
    answers: dict[str, Any]


def _used(document: SurveyDocument) -> set[str]:
    active = [entry for entry in document.questionnaires if not entry.retired]
    return {key for entry in active for key in entry.questions()}


def _for_participants(version: SurveyVersion) -> SurveyForParticipants:
    document = surveys.read(version)
    used = _used(document)
    project = projects.find(version.survey.project_id)
    return SurveyForParticipants(
        version=version.number,
        title=document.title,
        languages=document.languages,
        default_language=document.default_language,
        info=document.info,
        consent=document.consent,
        place=place_url(version.place_version_id),
        questions=[question for question in document.questions if question.key in used],
        stations=[
            StationOut(key=s.key, name=s.name, position=s.position, view=s.view)
            for s in document.stations
            if not s.retired
        ],
        others_shown=document.others_answers.shown,
        others_need_approval=document.others_answers.approval,
        marker_question=document.marker_question,
        palette=document.palette,
        project=ProjectForParticipants(name=project.name, **asdict(project.look)),
    )


@router.get("/{key}", response=SurveyForParticipants)
def open_survey(request: HttpRequest, key: str) -> SurveyForParticipants:
    return _for_participants(surveys.for_participants(key))


@router.post("/{key}/visits", response={201: VisitOut})
def start_visit(request: HttpRequest, key: str, body: VisitIn) -> Status[VisitOut]:
    guard.limit(request, guard.VISITS)
    visit = answers.start_visit(key, language=body.language, station=body.station, consent=body.consent)
    questionnaire = surveys.read(visit.survey_version).questionnaire(visit.questionnaire)
    return Status(
        201,
        VisitOut(
            id=visit.pk,
            version=visit.survey_version.number,
            display=questionnaire.display if questionnaire else "scroll",
            shown=answers.shown_in(visit),
        ),
    )


@router.put("/{key}/submissions/{submission}", response=SavedOut)
def submit(request: HttpRequest, key: str, submission: UUID, body: answers.NewSubmission) -> SavedOut:
    guard.limit(request, guard.SUBMISSIONS)
    saved = answers.submit(key, submission, body)
    return SavedOut(id=saved.pk, saved_at=saved.created_at, waits_for_approval=saved.approval == "waiting")


@router.delete("/{key}/submissions/{submission}", response={204: None})
def withdraw(request: HttpRequest, key: str, submission: UUID, visit: UUID) -> Status[None]:
    guard.limit(request, guard.SUBMISSIONS)
    answers.withdraw(key, submission, visit)
    return Status(204, None)


@router.get("/{key}/answers", response=list[OthersAnswer])
def others_answers(request: HttpRequest, key: str) -> list[OthersAnswer]:
    document, submissions = answers.visible_to_participants(surveys.for_participants(key))
    visible = {*document.others_answers.questions, document.marker_question}
    return [
        OthersAnswer(
            id=submission.pk,
            position=position_of(submission),
            answers={
                a.question: a.value
                for a in submission.answers.all()
                if a.question in visible and a.state == "answered"
            },
        )
        for submission in submissions
    ]
