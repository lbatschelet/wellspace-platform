"""Surveys and answers in the studio."""

from __future__ import annotations

from uuid import UUID

from django.http import FileResponse, HttpRequest, StreamingHttpResponse
from ninja import Query, Router, Status

from wellspace.answers import contract as answers
from wellspace.answers.contract import Shelf
from wellspace.export import contract as export
from wellspace.files import contract as files
from wellspace.surveys import contract as surveys
from wellspace.web import guard
from wellspace.web import schemas as s
from wellspace.web.overview_schemas import OverviewOut

router = Router(tags=["surveys"], auth=guard.signed_in)
SURVEYS = "/projects/{project}/surveys"
FILE = "/projects/{project}/files/{file}"
COPIES = {".jpg": "image/jpeg", ".m4a": "audio/mp4"}
SURVEY = SURVEYS + "/{survey}"


@router.get(SURVEYS, response=list[s.SurveySummaryOut])
def list_surveys(request: HttpRequest, project: UUID) -> list[s.SurveySummaryOut]:
    who = guard.enter(request, project)
    counts = answers.counts(who)
    return [
        s.SurveySummaryOut(
            id=survey.id,
            key=survey.key,
            title=survey.title,
            open=survey.open,
            published=survey.published,
            answers=counts[survey.id].total,
            waiting=counts[survey.id].waiting,
        )
        for survey in surveys.of_project(who)
    ]


@router.post(SURVEYS, response={201: s.SurveyOut})
def create_survey(request: HttpRequest, project: UUID, body: s.SurveyIn) -> Status[s.SurveyOut]:
    return Status(201, s.SurveyOut.of(surveys.create(guard.enter(request, project), body.key, body.document)))


@router.get(SURVEY, response=s.SurveyOut)
def get_survey(request: HttpRequest, project: UUID, survey: UUID) -> s.SurveyOut:
    return s.SurveyOut.of(surveys.get(guard.enter(request, project), survey))


@router.put(SURVEY + "/draft", response=s.SurveyOut)
def save_draft(request: HttpRequest, project: UUID, survey: UUID, body: s.DraftIn) -> s.SurveyOut:
    who = guard.enter(request, project)
    return s.SurveyOut.of(surveys.save_draft(who, survey, body.revision, body.document))


@router.get(SURVEY + "/problems", response=s.ProblemsOut)
def list_problems(request: HttpRequest, project: UUID, survey: UUID) -> s.ProblemsOut:
    return s.problems_out(surveys.missing(guard.enter(request, project), survey))


@router.post(SURVEY + "/publish", response=s.SurveyOut)
def publish_survey(request: HttpRequest, project: UUID, survey: UUID, body: s.PublishIn) -> s.SurveyOut:
    who = guard.enter(request, project)
    return s.SurveyOut.of(surveys.publish(who, survey, body.revision))


@router.put(SURVEY + "/open", response=s.SurveyOut)
def open_or_close(request: HttpRequest, project: UUID, survey: UUID, body: s.OpenIn) -> s.SurveyOut:
    return s.SurveyOut.of(surveys.set_open(guard.enter(request, project), survey, is_open=body.open))


@router.get(SURVEY + "/overview", response=OverviewOut)
def see_overview(request: HttpRequest, project: UUID, survey: UUID) -> OverviewOut:
    return OverviewOut.of(answers.overview(guard.enter(request, project), survey))


@router.get(SURVEY + "/submissions", response=s.SubmissionsOut)
def list_submissions(
    request: HttpRequest, project: UUID, survey: UUID, page: Query[s.SubmissionsPage]
) -> s.SubmissionsOut:
    who = guard.enter(request, project)
    found, shelves = answers.page(who, survey, page.wanted(), page.cut())
    numbers = {version.id: version.number for version in surveys.versions(who, survey)}
    stored = files.of([entry.id for entry in found])
    return s.SubmissionsOut(
        total=shelves[page.shelf],
        shelves=s.ShelvesOut(**shelves),
        items=[s.SubmissionOut.of(entry, numbers, stored) for entry in found],
    )


@router.post(SURVEY + "/submissions/approval", response={204: None})
def decide(request: HttpRequest, project: UUID, survey: UUID, body: s.ApprovalIn) -> Status[None]:
    who = guard.enter(request, project)
    answers.decide(who, survey, body.submissions, body.approval)
    return Status(204, None)


@router.post(SURVEY + "/submissions/set-aside", response={204: None})
def set_aside(request: HttpRequest, project: UUID, survey: UUID, body: s.SetAsideIn) -> Status[None]:
    who = guard.enter(request, project)
    answers.set_aside(who, survey, body.submissions, body.reason)
    return Status(204, None)


@router.post(SURVEY + "/submissions/take-back", response={204: None})
def take_back(request: HttpRequest, project: UUID, survey: UUID, body: s.SelectionIn) -> Status[None]:
    who = guard.enter(request, project)
    answers.take_back(who, survey, body.submissions)
    return Status(204, None)


@router.get(FILE)
def see_file(request: HttpRequest, project: UUID, file: UUID) -> FileResponse:
    path = files.locate(guard.enter(request, project), file)
    # Never kept by the browser: an owner may remove it at any time.
    headers = {"Cache-Control": "no-store"}
    return FileResponse(path.open("rb"), content_type=COPIES[path.suffix], headers=headers)


@router.post(FILE + "/removal", response={204: None})
def remove_file(request: HttpRequest, project: UUID, file: UUID, body: s.RemoveIn) -> Status[None]:
    files.remove(guard.enter(request, project), file, body.reason)
    return Status(204, None)


@router.get(SURVEY + "/download")
def download_answers(
    request: HttpRequest, project: UUID, survey: UUID, shelf: Shelf = "all", *, files: bool = False
) -> StreamingHttpResponse:
    who = guard.enter(request, project)
    file = export.download(who, survey, shelf, with_files=files)
    return StreamingHttpResponse(
        file.content,
        content_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{file.name}"', "Cache-Control": "no-store"},
    )
