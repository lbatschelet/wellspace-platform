"""Accounts, projects and places in the studio."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from django.conf import settings
from django.contrib.auth import login as start_session
from django.contrib.auth import logout as end_session
from django.contrib.auth import update_session_auth_hash
from django.http import HttpRequest
from django.middleware.csrf import get_token
from ninja import File, Form, Query, Router, Status, UploadedFile
from pydantic import ValidationError

from wellspace.accounts import services as accounts
from wellspace.common.errors import Problem, RefusedError, refuse
from wellspace.common.limits import count
from wellspace.places import services as places
from wellspace.projects import invitations
from wellspace.projects import services as projects
from wellspace.web import guard
from wellspace.web import schemas as s

if TYPE_CHECKING:
    from wellspace.projects.invitations import Issued

entrance = Router(tags=["entrance"], auth=guard.same_site)
router = Router(tags=["studio"], auth=guard.signed_in)


@entrance.get("/session", response=s.SessionOut, auth=None)
def session(request: HttpRequest) -> s.SessionOut:
    """Who is signed in. Also sets the cookie that protects later requests."""
    get_token(request)
    return s.SessionOut(
        person=s.PersonOut.of(guard.person(request)) if request.user.is_authenticated else None
    )


@entrance.post("/login", response=s.SessionOut)
def login(request: HttpRequest, body: s.LoginIn) -> s.SessionOut:
    guard.limit(request, guard.SECRETS)
    count(guard.SECRETS, accounts.normal_email(body.email))
    user = accounts.check_login(body.email, body.password)
    if user is None:
        raise refuse("wrong_login", "Email or password is not correct.")
    start_session(request, user)
    return s.SessionOut(person=s.PersonOut.of(user))


@entrance.post("/logout", response={204: None})
def logout(request: HttpRequest) -> Status[None]:
    end_session(request)
    return Status(204, None)


@entrance.get("/invitations/{secret}", response=s.InvitedOut)
def see_invitation(request: HttpRequest, secret: str) -> s.InvitedOut:
    guard.limit(request, guard.SECRETS)
    invitation = invitations.find(secret)
    return s.InvitedOut(
        email=invitation.email,
        project=invitation.project.name if invitation.project else None,
        invited_by=invitation.invited_by.name if invitation.invited_by else None,
        has_account=accounts.find(invitation.email) is not None,
    )


@entrance.post("/invitations/{secret}", response=s.SessionOut)
def accept_invitation(request: HttpRequest, secret: str, body: s.AcceptIn) -> s.SessionOut:
    guard.limit(request, guard.SECRETS)
    user = invitations.accept(secret, name=body.name, password=body.password)
    start_session(request, user)
    return s.SessionOut(person=s.PersonOut.of(user))


@router.post("/password", response={204: None})
def change_password(request: HttpRequest, body: s.PasswordIn) -> Status[None]:
    """Signs the person out everywhere else."""
    user = guard.person(request)
    count(guard.SECRETS, str(user.pk))
    accounts.change_password(user, body.old, body.new)
    update_session_auth_hash(request, user)
    return Status(204, None)


def _issued(issued: Issued) -> s.IssuedOut:
    link = f"{settings.PUBLIC_URL}/studio/invitation/{issued.secret}"
    return s.IssuedOut(link=link, expires_at=issued.invitation.expires_at)


@router.post("/invitations", response={201: s.IssuedOut})
def invite_to_platform(request: HttpRequest, body: s.InviteIn) -> Status[s.IssuedOut]:
    return Status(201, _issued(invitations.to_platform(guard.person(request), body.email)))


@router.get("/projects", response=list[s.ProjectOut])
def list_projects(request: HttpRequest) -> list[s.ProjectOut]:
    return [s.ProjectOut.of(who) for who in projects.of(guard.person(request))]


@router.post("/projects", response={201: s.ProjectOut})
def create_project(request: HttpRequest, body: s.ProjectIn) -> Status[s.ProjectOut]:
    return Status(201, s.ProjectOut.of(projects.create(guard.person(request), body.name)))


@router.get("/deleted-projects", response=list[s.DeletedProjectOut])
def deleted_projects(request: HttpRequest) -> list[s.DeletedProjectOut]:
    gone = projects.deleted(guard.person(request))
    return [s.DeletedProjectOut(id=p.pk, name=p.name, deleted_at=p.deleted_at) for p in gone if p.deleted_at]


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
    projects.change(who, name=body.name, reviewers_may_download=body.reviewers_may_download, look=look)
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
    return [s.InvitationOut.of(i) for i in invitations.of_project(guard.enter(request, project))]


@router.post("/projects/{project}/invitations", response={201: s.IssuedOut})
def invite_member(request: HttpRequest, project: UUID, body: s.InviteMemberIn) -> Status[s.IssuedOut]:
    who = guard.enter(request, project)
    return Status(201, _issued(invitations.to_project(who, body.email, projects.Role(body.role))))


@router.delete("/projects/{project}/invitations/{invitation}", response={204: None})
def withdraw_invitation(request: HttpRequest, project: UUID, invitation: UUID) -> Status[None]:
    invitations.withdraw(guard.enter(request, project), invitation)
    return Status(204, None)


@router.get("/projects/{project}/changes", response=s.ChangesOut)
def list_changes(request: HttpRequest, project: UUID, page: Query[s.Page]) -> s.ChangesOut:
    changes = projects.changes(guard.enter(request, project))
    return s.ChangesOut(
        total=changes.count(), items=[s.ChangeOut.of(change) for change in changes[page.cut()]]
    )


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
    return Status(202, s.PlaceVersionOut.of(places.import_version(who, place, body.task)))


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
    return Status(202, s.PlaceVersionOut.of(places.import_version(who, place, parsed, file)))
