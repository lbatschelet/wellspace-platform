"""What the studio sends and receives, besides the survey document itself."""

from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime
from typing import TYPE_CHECKING, Annotated, Any, Literal, Self
from uuid import UUID

from pydantic import Field, JsonValue, StringConstraints, WithJsonSchema

from wellspace.answers.contract import Approval, Shelf, Wanted
from wellspace.common.errors import Problem
from wellspace.common.geometry import Position
from wellspace.common.schema import Key, Strict
from wellspace.places import contract as places
from wellspace.surveys.contract import SurveyDocument
from wellspace.wording import contract as wording

if TYPE_CHECKING:
    from collections.abc import Mapping

    from wellspace.answers.contract import Submission
    from wellspace.files.contract import Picture, Stored
    from wellspace.projects.contract import Access, Change, Invitation, Member
    from wellspace.surveys.contract import Survey

Name = Annotated[str, StringConstraints(min_length=1, max_length=200, strip_whitespace=True)]
Email = Annotated[str, StringConstraints(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
Role = Literal["owner", "reviewer"]


_A_TEXT = {"type": "object", "additionalProperties": {"type": "string"}}
# Names every text, so that the compiler of the web apps notices one that does not exist.
AppWords = Annotated[
    wording.Words,
    WithJsonSchema(
        {
            "type": "object",
            "properties": dict.fromkeys(wording.START, _A_TEXT),
            "required": list(wording.START),
        }
    ),
]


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
            id=who.project.id,
            name=who.project.name,
            role=who.role.value,
            reviewers_may_download=who.project.reviewers_may_download,
            may_download=who.may_download,
            look=ProjectLook(**asdict(who.project.look)),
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
    def of(cls, member: Member) -> Self:
        person = member.person
        return cls(id=person.id, name=person.name, email=person.email, role=member.role.value)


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
            id=invitation.id,
            email=invitation.email,
            role=invitation.role.value,
            expires_at=invitation.expires_at,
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
        return cls(**asdict(change))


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
    def of(cls, version: places.Version) -> Self:
        return cls(
            id=version.id,
            number=version.number,
            state=version.state.value,
            kind=version.kind,
            url=place_url(version.id) if version.state is places.State.READY else None,
            problems=[ImportProblemOut(code=p.code, message=p.message) for p in version.problems],
            report=version.report,
            created_at=version.created_at,
        )


class PlaceOut(Strict):
    id: UUID
    name: str
    retired: bool
    versions: list[PlaceVersionOut]

    @classmethod
    def of(cls, place: places.Place) -> Self:
        return cls(
            id=place.id,
            name=place.name,
            retired=place.retired,
            versions=[PlaceVersionOut.of(version) for version in place.versions],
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
            id=survey.id,
            key=survey.key,
            open=survey.open,
            revision=survey.revision,
            document=survey.document,
            published=[
                PublishedOut(number=p.number, at=p.at, changed=p.changed, place=place_url(p.place))
                for p in survey.published
            ],
        )


class PublishedOut(Strict):
    number: int
    at: datetime
    # Whether the draft differs from this version.
    changed: bool
    # The address of the place it shows.
    place: str


class AnswerOut(Strict):
    question: str
    state: Literal["answered", "skipped", "untouched"]
    value: Any


class FileOut(Strict):
    """What became of the photo or the recording of an answer."""

    id: UUID
    question: str
    kind: Literal["photo", "voice"]
    state: Literal["arrived", "ready", "unreadable", "removed"]
    removed_at: datetime | None
    removed_by: str | None
    reason: str | None


class RemoveIn(Strict):
    reason: Annotated[str, StringConstraints(max_length=500)]


class SubmissionOut(Strict):
    id: UUID
    created_at: datetime
    position: Position
    floor: str
    survey_version: int
    language: str
    station: str
    approval: Approval
    set_aside: str | None
    answers: list[AnswerOut]
    files: list[FileOut]

    @classmethod
    def of(cls, submission: Submission, numbers: Mapping[UUID, int], files: list[Stored]) -> Self:
        """`numbers` says which publication each version is."""
        return cls(
            id=submission.id,
            created_at=submission.created_at,
            position=submission.position,
            floor=submission.floor,
            survey_version=numbers[submission.version],
            language=submission.language,
            station=submission.station,
            approval=submission.approval,
            set_aside=submission.set_aside,
            answers=[AnswerOut(**asdict(answer)) for answer in submission.answers],
            files=[
                FileOut.model_validate({name: getattr(file, name) for name in FileOut.model_fields})
                for file in files
                if file.submission == submission.id
            ],
        )


class ShelvesOut(Strict):
    """How many of what was asked for are on each shelf."""

    all: int
    waiting: int
    approved: int
    rejected: int
    set_aside: int


class SubmissionsOut(Strict):
    # On the shelf that was asked for.
    total: int
    shelves: ShelvesOut
    items: list[SubmissionOut]


class SelectionIn(Strict):
    submissions: Annotated[list[UUID], Field(min_length=1, max_length=1000)]


class ApprovalIn(SelectionIn):
    approval: Approval


class SetAsideIn(SelectionIn):
    reason: Annotated[str, StringConstraints(max_length=500)]


class PictureOut(Strict):
    id: UUID
    state: Literal["arrived", "ready", "unreadable"]
    # Works once it is ready.
    url: str

    @classmethod
    def of(cls, picture: Picture) -> Self:
        return cls.model_validate({"id": picture.id, "state": picture.state, "url": picture_url(picture.id)})


def picture_url(picture: UUID) -> str:
    return f"/pictures/{picture}"


def place_url(version: UUID) -> str:
    return f"/places/{version}/place.json"


class Page(Strict):
    limit: Annotated[int, Field(ge=1, le=200)] = 50
    offset: Annotated[int, Field(ge=0)] = 0

    def cut(self) -> slice:
        return slice(self.offset, self.offset + self.limit)


Day = Annotated[date, Field(ge=date(2000, 1, 1), le=date(2100, 1, 1))]


class SubmissionsPage(Page):
    shelf: Shelf = "all"
    search: Annotated[str, Field(max_length=200)] = ""
    station: Annotated[str, Field(max_length=64)] | None = None
    first_day: Day | None = None
    last_day: Day | None = None
    oldest_first: bool = False

    def wanted(self) -> Wanted:
        return Wanted(**self.model_dump(exclude={"limit", "offset"}))


def problems_out(problems: list[Problem]) -> ProblemsOut:
    return ProblemsOut(problems=[ProblemOut(code=p.code, message=p.message, where=p.where) for p in problems])
