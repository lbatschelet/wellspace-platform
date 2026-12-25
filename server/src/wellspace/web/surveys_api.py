"""Surveys and answers in the studio."""

from __future__ import annotations

from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import Query, Router, Status

from wellspace.answers import review
from wellspace.answers.review import Shelf
from wellspace.answers.search import containing
from wellspace.export.download import download
from wellspace.surveys import services as surveys
from wellspace.web import guard
from wellspace.web import schemas as s

router = Router(tags=["surveys"], auth=guard.signed_in)
SURVEYS = "/projects/{project}/surveys"
SURVEY = SURVEYS + "/{survey}"


@router.get(SURVEYS, response=list[s.SurveySummaryOut])
def list_surveys(request: HttpRequest, project: UUID) -> list[s.SurveySummaryOut]:
    who = guard.enter(request, project)
    counts, nothing = review.counts(who), {"total": 0, "waiting": 0}
    return [
        s.SurveySummaryOut(
            id=survey.pk,
            key=survey.key,
            title=survey.draft["title"],
            open=survey.open,
            published=survey.published,
            answers=counts.get(survey.pk, nothing)["total"],
            waiting=counts.get(survey.pk, nothing)["waiting"],
        )
        for survey in surveys.of_project(who).annotate(published=surveys.PUBLISHED)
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
    return s.SurveyOut.of(surveys.publish(who, survey, body.revision).survey)


@router.put(SURVEY + "/open", response=s.SurveyOut)
def open_or_close(request: HttpRequest, project: UUID, survey: UUID, body: s.OpenIn) -> s.SurveyOut:
    return s.SurveyOut.of(surveys.set_open(guard.enter(request, project), survey, is_open=body.open))


@router.get(SURVEY + "/submissions", response=s.SubmissionsOut)
def list_submissions(
    request: HttpRequest, project: UUID, survey: UUID, page: Query[s.SubmissionsPage]
) -> s.SubmissionsOut:
    who = guard.enter(request, project)
    row = surveys.get(who, survey)
    found = containing(review.submissions(who, row, page.shelf), row, page.search)
    items = [s.SubmissionOut.of(submission) for submission in found[page.cut()]]
    return s.SubmissionsOut(total=found.count(), items=items)


@router.post(SURVEY + "/submissions/approval", response={204: None})
def decide(request: HttpRequest, project: UUID, survey: UUID, body: s.ApprovalIn) -> Status[None]:
    who = guard.enter(request, project)
    review.decide(who, surveys.get(who, survey), body.submissions, body.approval)
    return Status(204, None)


@router.post(SURVEY + "/submissions/set-aside", response={204: None})
def set_aside(request: HttpRequest, project: UUID, survey: UUID, body: s.SetAsideIn) -> Status[None]:
    who = guard.enter(request, project)
    review.set_aside(who, surveys.get(who, survey), body.submissions, body.reason)
    return Status(204, None)


@router.post(SURVEY + "/submissions/take-back", response={204: None})
def take_back(request: HttpRequest, project: UUID, survey: UUID, body: s.SelectionIn) -> Status[None]:
    who = guard.enter(request, project)
    review.take_back(who, surveys.get(who, survey), body.submissions)
    return Status(204, None)


@router.get(SURVEY + "/download")
def download_answers(request: HttpRequest, project: UUID, survey: UUID, shelf: Shelf = "all") -> HttpResponse:
    who = guard.enter(request, project)
    name, content = download(who, surveys.get(who, survey), shelf)
    return HttpResponse(
        content,
        content_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"},
    )
