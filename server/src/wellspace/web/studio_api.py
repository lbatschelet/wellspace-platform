"""Projects and places in the studio."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from django.http import HttpRequest
from ninja import File, Form, Query, Router, Status, UploadedFile
from pydantic import ValidationError

from wellspace.common.errors import Problem, RefusedError
from wellspace.files import contract as files
from wellspace.places import contract as places
from wellspace.projects import contract as projects
from wellspace.web import guard, links
from wellspace.web import schemas as s

if TYPE_CHECKING:
    from wellspace.projects.contract import Issued

router = Router(tags=["studio"], auth=guard.signed_in)


def _issued(issued: Issued) -> s.IssuedOut:
    return s.IssuedOut(link=links.invitation(issued.secret), expires_at=issued.expires_at)


@router.post("/invitations", response={201: s.IssuedOut})
def invite_to_platform(request: HttpRequest, body: s.InviteIn) -> Status[s.IssuedOut]:
    return Status(201, _issued(projects.invite_to_platform(guard.person(request), body.email)))


@router.get("/projects", response=list[s.ProjectOut])
def list_projects(request: HttpRequest) -> list[s.ProjectOut]:
    return [s.ProjectOut.of(who) for who in projects.of(guard.person(request))]


@router.post("/projects", response={201: s.ProjectOut})
def create_project(request: HttpRequest, body: s.ProjectIn) -> Status[s.ProjectOut]:
    return Status(201, s.ProjectOut.of(projects.create(guard.person(request), body.name)))


@router.get("/deleted-projects", response=list[s.DeletedProjectOut])
def deleted_projects(request: HttpRequest) -> list[s.DeletedProjectOut]:
    gone = projects.deleted(guard.person(request))
    return [s.DeletedProjectOut(id=p.id, name=p.name, deleted_at=p.at) for p in gone]


@router.post("/deleted-projects/{project}/restore", response=s.ProjectOut)
def restore_project(request: HttpRequest, project: UUID) -> s.ProjectOut:
    return s.ProjectOut.of(projects.restore(guard.person(request), project))


@router.get("/projects/{project}", response=s.ProjectOut)
def get_project(request: HttpRequest, project: UUID) -> s.ProjectOut:
    return s.ProjectOut.of(guard.enter(request, project))


@router.put("/projects/{project}", response=s.ProjectOut)
def change_project(request: HttpRequest, project: UUID, body: s.ProjectChangeIn) -> s.ProjectOut:
    who = guard.enter(request, project)
    look = projects.Look(**body.look.model_dump())
    who = projects.change(who, name=body.name, reviewers_may_download=body.reviewers_may_download, look=look)
    return s.ProjectOut.of(who)


@router.delete("/projects/{project}", response={204: None})
def delete_project(request: HttpRequest, project: UUID) -> Status[None]:
    projects.delete(guard.enter(request, project))
    return Status(204, None)


@router.get("/projects/{project}/members", response=list[s.MemberOut])
def list_members(request: HttpRequest, project: UUID) -> list[s.MemberOut]:
    return [s.MemberOut.of(member) for member in projects.members(guard.enter(request, project))]


@router.put("/projects/{project}/members/{member}", response={204: None})
def change_role(request: HttpRequest, project: UUID, member: UUID, body: s.RoleIn) -> Status[None]:
    projects.set_role(guard.enter(request, project), member, projects.Role(body.role))
    return Status(204, None)


@router.delete("/projects/{project}/members/{member}", response={204: None})
def remove_member(request: HttpRequest, project: UUID, member: UUID) -> Status[None]:
    projects.set_role(guard.enter(request, project), member, None)
    return Status(204, None)


@router.get("/projects/{project}/invitations", response=list[s.InvitationOut])
def list_invitations(request: HttpRequest, project: UUID) -> list[s.InvitationOut]:
    return [s.InvitationOut.of(i) for i in projects.invitations(guard.enter(request, project))]


@router.post("/projects/{project}/invitations", response={201: s.IssuedOut})
def invite_member(request: HttpRequest, project: UUID, body: s.InviteMemberIn) -> Status[s.IssuedOut]:
    who = guard.enter(request, project)
    return Status(201, _issued(projects.invite(who, body.email, projects.Role(body.role))))


@router.delete("/projects/{project}/invitations/{invitation}", response={204: None})
def withdraw_invitation(request: HttpRequest, project: UUID, invitation: UUID) -> Status[None]:
    projects.withdraw(guard.enter(request, project), invitation)
    return Status(204, None)


@router.get("/projects/{project}/changes", response=s.ChangesOut)
def list_changes(request: HttpRequest, project: UUID, page: Query[s.Page]) -> s.ChangesOut:
    changes, total = projects.changes(guard.enter(request, project), page.cut())
    return s.ChangesOut(total=total, items=[s.ChangeOut.of(change) for change in changes])


@router.get("/projects/{project}/places", response=list[s.PlaceOut])
def list_places(request: HttpRequest, project: UUID) -> list[s.PlaceOut]:
    return [s.PlaceOut.of(place) for place in places.of_project(guard.enter(request, project))]


@router.post("/projects/{project}/places", response={201: s.PlaceOut})
def create_place(request: HttpRequest, project: UUID, body: s.PlaceIn) -> Status[s.PlaceOut]:
    return Status(201, s.PlaceOut.of(places.create(guard.enter(request, project), body.name)))


@router.get("/projects/{project}/places/{place}", response=s.PlaceOut)
def get_place(request: HttpRequest, project: UUID, place: UUID) -> s.PlaceOut:
    return s.PlaceOut.of(places.get(guard.enter(request, project), place))


@router.put("/projects/{project}/places/{place}", response=s.PlaceOut)
def change_place(request: HttpRequest, project: UUID, place: UUID, body: s.PlaceChangeIn) -> s.PlaceOut:
    who = guard.enter(request, project)
    return s.PlaceOut.of(places.change(who, place, name=body.name, retired=body.retired))


@router.post("/projects/{project}/places/{place}/imports", response={202: s.PlaceVersionOut})
def import_area(
    request: HttpRequest, project: UUID, place: UUID, body: s.ImportIn
) -> Status[s.PlaceVersionOut]:
    who = guard.enter(request, project)
    return Status(202, s.PlaceVersionOut.of(places.start_import(who, place, body.task)))


@router.post("/projects/{project}/places/{place}/models", response={202: s.PlaceVersionOut})
def import_model(
    request: HttpRequest, project: UUID, place: UUID, task: Form[str], file: File[UploadedFile]
) -> Status[s.PlaceVersionOut]:
    """`task` is a ModelTask as JSON, `file` the GLB model."""
    who = guard.enter(request, project)
    try:
        parsed = places.ModelTask.model_validate_json(task)
    except ValidationError as error:
        raise RefusedError(
            [Problem("invalid", e["msg"], ".".join(map(str, e["loc"]))) for e in error.errors()]
        ) from error
    return Status(202, s.PlaceVersionOut.of(places.start_import(who, place, parsed, file)))


@router.post("/projects/{project}/pictures", response={201: s.PictureOut})
def add_picture(request: HttpRequest, project: UUID, file: File[UploadedFile]) -> Status[s.PictureOut]:
    return Status(201, s.PictureOut.of(files.add_picture(guard.enter(request, project), file)))


@router.get("/projects/{project}/pictures/{picture}", response=s.PictureOut)
def get_picture(request: HttpRequest, project: UUID, picture: UUID) -> s.PictureOut:
    return s.PictureOut.of(files.picture(guard.enter(request, project), picture))
