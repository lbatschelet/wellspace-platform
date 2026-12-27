"""What the survey app uses. Open to everyone, so it says nothing about owners or other projects."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from django.http import HttpRequest
from ninja import File, Path, Router, Status, UploadedFile

from wellspace.answers import contract as answers
from wellspace.common.geometry import Position, View
from wellspace.common.schema import RichText, Strict, Text
from wellspace.questiontypes.contract import Question
from wellspace.surveys import contract as surveys
from wellspace.surveys.contract import Floor, Palette
from wellspace.web import guard
from wellspace.web.schemas import AppWords, ProjectLook, picture_url, place_url

if TYPE_CHECKING:
    from wellspace.surveys.contract import SurveyDocument, Version

router = Router(tags=["survey"])


class StationOut(Strict):
    key: str
    name: Text
    position: Position | None
    view: View | None


class LogoOut(Strict):
    url: str
    name: Text


class ProjectForParticipants(ProjectLook):
    name: str


class SurveyForParticipants(Strict):
    version: int
    title: Text
    languages: list[str]
    default_language: str
    info: RichText
    logos: list[LogoOut]
    consent: RichText
    place: str
    questions: list[Question]
    stations: list[StationOut]
    floors: list[Floor]
    others_shown: bool
    others_need_approval: bool
    marker_question: str | None
    palette: Palette
    project: ProjectForParticipants
    # What the app itself says, in the languages of the survey.
    words: AppWords


class VisitIn(Strict):
    language: str
    station: str | None = None
    consent: bool = False


class VisitOut(Strict):
    id: UUID
    version: int
    shown: list[answers.Shown]


class FileAddress(Strict):
    key: str
    visit: UUID
    question: str
    number: UUID


class SavedOut(Strict):
    id: UUID
    saved_at: datetime
    waits_for_approval: bool


class OthersAnswer(Strict):
    id: UUID
    position: Position
    floor: str
    # Only questions the owner chose to show, and the one that colours the markers.
    answers: dict[str, Any]


def _used(document: SurveyDocument) -> set[str]:
    active = [entry for entry in document.questionnaires if not entry.retired]
    return {key for entry in active for key in entry.questions()}


def _for_participants(version: Version) -> SurveyForParticipants:
    document = version.document
    used = _used(document)
    return SurveyForParticipants(
        version=version.number,
        title=document.title,
        languages=document.languages,
        default_language=document.default_language,
        info=document.info,
        logos=[LogoOut(url=picture_url(logo.picture), name=logo.name) for logo in document.logos],
        consent=document.consent,
        place=place_url(version.place),
        questions=[question for question in document.questions if question.key in used],
        stations=[
            StationOut(key=s.key, name=s.name, position=s.position, view=s.view)
            for s in document.stations
            if not s.retired
        ],
        floors=document.floors,
        others_shown=document.others_answers.shown,
        others_need_approval=document.others_answers.approval,
        marker_question=document.marker_question,
        palette=document.palette,
        project=ProjectForParticipants(name=version.project.name, **asdict(version.project.look)),
        words=surveys.words(version),
    )


@router.get("/{key}", response=SurveyForParticipants)
def open_survey(request: HttpRequest, key: str) -> SurveyForParticipants:
    return _for_participants(surveys.for_participants(key))


@router.post("/{key}/visits", response={201: VisitOut})
def start_visit(request: HttpRequest, key: str, body: VisitIn) -> Status[VisitOut]:
    guard.limit(request, guard.VISITS)
    visit = answers.start_visit(key, language=body.language, station=body.station, consent=body.consent)
    return Status(
        201,
        VisitOut(
            id=visit.id,
            version=visit.version,
            shown=visit.shown,
        ),
    )


@router.post("/{key}/visits/{visit}/questions/{question}/files/{number}", response={204: None})
def send_file(request: HttpRequest, to: Path[FileAddress], file: File[UploadedFile]) -> Status[None]:
    """Before the answer that names it. The phone chooses the number, so it can send the file again."""
    guard.limit(request, guard.FILES)
    answers.receive(to.key, to.visit, to.question, to.number, file)
    return Status(204, None)


@router.put("/{key}/submissions/{submission}", response=SavedOut)
def submit(request: HttpRequest, key: str, submission: UUID, body: answers.NewSubmission) -> SavedOut:
    guard.limit(request, guard.SUBMISSIONS)
    saved = answers.submit(key, submission, body)
    return SavedOut(id=saved.id, saved_at=saved.at, waits_for_approval=saved.waits_for_approval)


@router.delete("/{key}/submissions/{submission}", response={204: None})
def withdraw(request: HttpRequest, key: str, submission: UUID, visit: UUID) -> Status[None]:
    guard.limit(request, guard.SUBMISSIONS)
    answers.withdraw(key, submission, visit)
    return Status(204, None)


@router.get("/{key}/answers", response=list[OthersAnswer])
def others_answers(request: HttpRequest, key: str) -> list[OthersAnswer]:
    found = answers.others(surveys.for_participants(key))
    return [OthersAnswer(**asdict(other)) for other in found]
