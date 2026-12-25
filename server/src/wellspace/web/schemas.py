"""What the studio sends and receives, besides the survey document itself."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from typing import TYPE_CHECKING, Annotated, Any, Literal, Self
from uuid import UUID

from pydantic import Field, JsonValue, StringConstraints

from wellspace.answers import review
from wellspace.answers.review import Shelf
from wellspace.common.errors import Problem
from wellspace.common.geometry import Position
from wellspace.common.schema import Key, Strict
from wellspace.places import services as places
from wellspace.projects import services as projects
from wellspace.surveys import services as surveys
from wellspace.surveys.document import SurveyDocument

if TYPE_CHECKING:
    from wellspace.accounts.models import User
    from wellspace.answers.models import Submission
    from wellspace.places.models import Place, PlaceVersion
    from wellspace.projects.models import Change, Invitation, Membership
    from wellspace.projects.services import Access
    from wellspace.surveys.models import Survey

Name = Annotated[str, StringConstraints(min_length=1, max_length=200, strip_whitespace=True)]
Password = Annotated[str, StringConstraints(min_length=1, max_length=500)]
Email = Annotated[str, StringConstraints(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
Role = Literal["owner", "reviewer"]


class ImportProblemOut(Strict):
    code: str
    message: str


class ProblemOut(Strict):
    code: str
    message: str
    where: str


class ProblemsOut(Strict):
    """Everything that is wrong, not just the first thing."""

    problems: list[ProblemOut]


class PersonOut(Strict):
    id: UUID
    name: str
    email: str
    is_administrator: bool
    can_create_projects: bool

    @classmethod
    def of(cls, user: User) -> Self:
        return cls(
            id=user.pk,
            name=user.name,
            email=user.email,
            is_administrator=user.is_administrator,
            can_create_projects=user.can_create_projects,
        )


class SessionOut(Strict):
    person: PersonOut | None


class LoginIn(Strict):
    email: Email
    password: Password


class PasswordIn(Strict):
    old: Password
    new: Password


class AcceptIn(Strict):
    name: Annotated[str, StringConstraints(max_length=120, strip_whitespace=True)] = ""
    password: Password


class InvitedOut(Strict):
    """What someone sees who follows an invitation link."""

    email: str
    project: str | None
    invited_by: str | None
    has_account: bool


class ProjectIn(Strict):
    name: Name


Colour = Annotated[str, StringConstraints(pattern=r"^#[0-9a-f]{6}$")]


class ProjectLook(Strict):
    """How a project looks to participants."""

    # The beginning of the name that is set slanted, or empty.
    slanted: Annotated[str, StringConstraints(max_length=200)]
    # The question sheet, and what stands on it.
    field: Colour
    on_field: Colour


class ProjectChangeIn(ProjectIn):
    reviewers_may_download: bool
    look: ProjectLook


class ProjectOut(Strict):
    id: UUID
    name: str
    role: Role
    reviewers_may_download: bool
    may_download: bool
    look: ProjectLook

    @classmethod
    def of(cls, who: Access) -> Self:
        return cls(
            id=who.project.pk,
            name=who.project.name,
            role=who.role.value,
            reviewers_may_download=who.project.reviewers_may_download,
            may_download=who.may_download,
            look=ProjectLook(**asdict(projects.look_of(who.project))),
        )


class DeletedProjectOut(Strict):
    id: UUID
    name: str
    deleted_at: datetime


class MemberOut(Strict):
    id: UUID
    name: str
    email: str
    role: Role

    @classmethod
    def of(cls, member: Membership) -> Self:
        return cls(id=member.user.pk, name=member.user.name, email=member.user.email, role=member.role)


class RoleIn(Strict):
    role: Role


class InviteIn(Strict):
    email: Email


class InviteMemberIn(InviteIn):
    role: Role


class InvitationOut(Strict):
    id: UUID
    email: str
    role: Role
    expires_at: datetime

    @classmethod
    def of(cls, invitation: Invitation) -> Self:
        return cls(
            id=invitation.pk, email=invitation.email, role=invitation.role, expires_at=invitation.expires_at
        )


class IssuedOut(Strict):
    """The link is shown once. Nobody can look it up again."""

    link: str
    expires_at: datetime


class ChangeOut(Strict):
    at: datetime
    person: str
    action: str
    subject: str
    details: dict[str, JsonValue]

    @classmethod
    def of(cls, change: Change) -> Self:
        return cls(
            at=change.at,
            person=change.user.name if change.user else "",
            action=change.action,
            subject=change.subject,
            details=change.details,
        )


class ChangesOut(Strict):
    total: int
    items: list[ChangeOut]


class PlaceIn(Strict):
    name: Name


class PlaceChangeIn(PlaceIn):
    retired: bool


class ImportIn(Strict):
    task: Annotated[places.AreaTask | places.PlainTask, Field(discriminator="kind")]


class PlaceVersionOut(Strict):
    id: UUID
    number: int
    state: Literal["working", "ready", "refused", "failed"]
    kind: str
    url: str | None
    problems: list[ImportProblemOut]
    report: dict[str, JsonValue]
    created_at: datetime

    @classmethod
    def of(cls, version: PlaceVersion) -> Self:
        return cls(
            id=version.pk,
            number=version.number,
            state=version.state,
            kind=version.task["kind"],
            url=place_url(version.pk) if version.manifest else None,
            problems=version.problems,
            report=version.report,
            created_at=version.created_at,
        )


class PlaceOut(Strict):
    id: UUID
    name: str
    retired: bool
    versions: list[PlaceVersionOut]

    @classmethod
    def of(cls, place: Place) -> Self:
        versions = sorted(place.versions.all(), key=lambda version: version.number)
        return cls(
            id=place.pk,
            name=place.name,
            retired=place.retired,
            versions=[PlaceVersionOut.of(version) for version in versions],
        )


class SurveyIn(Strict):
    key: Key
    document: SurveyDocument


class DraftIn(Strict):
    revision: int
    document: SurveyDocument


class PublishIn(Strict):
    revision: int


class OpenIn(Strict):
    open: bool


class SurveySummaryOut(Strict):
    id: UUID
    key: str
    title: dict[str, str]
    open: bool
    published: int
    answers: int
    waiting: int


class SurveyOut(Strict):
    id: UUID
    key: str
    open: bool
    revision: int
    document: SurveyDocument
    published: list[PublishedOut]

    @classmethod
    def of(cls, survey: Survey) -> Self:
        return cls(
            id=survey.pk,
            key=survey.key,
            open=survey.open,
            revision=survey.revision,
            document=SurveyDocument.model_validate(survey.draft),
            published=[
                PublishedOut(number=v.number, at=v.published_at, changed=v.document != survey.draft)
                for v in surveys.versions(survey)
            ],
        )


class PublishedOut(Strict):
    number: int
    at: datetime
    # Whether the draft differs from this version.
    changed: bool


class AnswerOut(Strict):
    question: str
    state: Literal["answered", "skipped", "untouched"]
    value: Any


class SubmissionOut(Strict):
    id: UUID
    created_at: datetime
    position: Position
    survey_version: int
    language: str
    station: str
    approval: Literal["waiting", "approved", "rejected"]
    set_aside: str | None
    answers: list[AnswerOut]

    @classmethod
    def of(cls, submission: Submission) -> Self:
        note = review.note(submission)
        return cls(
            id=submission.pk,
            created_at=submission.created_at,
            position=position_of(submission),
            survey_version=submission.visit.survey_version.number,
            language=submission.visit.language,
            station=submission.visit.station,
            approval=submission.approval,
            set_aside=note.reason if note else None,
            answers=[
                AnswerOut(question=a.question, state=a.state, value=a.value) for a in submission.answers.all()
            ],
        )


class SubmissionsOut(Strict):
    total: int
    items: list[SubmissionOut]


class SelectionIn(Strict):
    submissions: Annotated[list[UUID], Field(min_length=1, max_length=1000)]


class ApprovalIn(SelectionIn):
    approval: Literal["waiting", "approved", "rejected"]


class SetAsideIn(SelectionIn):
    reason: Annotated[str, StringConstraints(max_length=500)]


def place_url(version: UUID) -> str:
    return f"/places/{version}/place.json"


def position_of(submission: Submission) -> Position:
    return Position.model_validate({"e": submission.e, "n": submission.n, "h": submission.h})


class Page(Strict):
    limit: Annotated[int, Field(ge=1, le=200)] = 50
    offset: Annotated[int, Field(ge=0)] = 0

    def cut(self) -> slice:
        return slice(self.offset, self.offset + self.limit)


class SubmissionsPage(Page):
    shelf: Shelf = "all"
    search: Annotated[str, Field(max_length=200)] = ""


def problems_out(problems: list[Problem]) -> ProblemsOut:
    return ProblemsOut(problems=[ProblemOut(code=p.code, message=p.message, where=p.where) for p in problems])
