"""Projects, who may do what in them, and the record of changes."""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from django.db import transaction
from django.utils import timezone

from wellspace.accounts import contract as accounts
from wellspace.common.errors import NotAllowedError, NotFoundError, refuse
from wellspace.common.lock import open_project
from wellspace.projects import models
from wellspace.projects.look import Look, check
from wellspace.projects.models import Membership, Role

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime
    from uuid import UUID

    from django.db.models import QuerySet

    from wellspace.accounts.contract import Person

RECOVERABLE = timedelta(days=30)


@dataclass(frozen=True, slots=True)
class Project:
    id: UUID
    name: str
    reviewers_may_download: bool
    look: Look


@dataclass(frozen=True, slots=True)
class Deleted:
    id: UUID
    name: str
    at: datetime


@dataclass(frozen=True, slots=True)
class Member:
    person: Person
    role: Role


@dataclass(frozen=True, slots=True)
class Change:
    at: datetime
    person: str
    action: str
    subject: str
    details: dict[str, Any]


@dataclass(frozen=True, slots=True)
class Access:
    """Proof that a person belongs to a project. Services of other modules ask for it, so none can forget."""

    project: Project
    person: Person
    role: Role

    def require_owner(self) -> None:
        if self.role is not Role.OWNER:
            raise NotAllowedError

    @property
    def may_download(self) -> bool:
        return self.role is Role.OWNER or self.project.reviewers_may_download


def _project(row: models.Project) -> Project:
    look = Look(slanted=row.slanted, field=row.field, on_field=row.on_field)
    return Project(row.pk, row.name, row.reviewers_may_download, look)


def access(person: Person, project_id: UUID) -> Access:
    membership = (
        Membership.objects.select_related("project")
        .filter(user_id=person.id, project_id=project_id, project__deleted_at=None)
        .first()
    )
    if membership is None:
        raise NotFoundError
    open_project(project_id)
    return Access(_project(membership.project), person, Role(membership.role))


def of(person: Person) -> list[Access]:
    memberships = Membership.objects.select_related("project").filter(
        user_id=person.id, project__deleted_at=None
    )
    newest_first = memberships.order_by("-project__created_at")
    return [Access(_project(m.project), person, Role(m.role)) for m in newest_first]


def find(project_id: UUID) -> Project:
    """For participants, who have no `Access`. A deleted project is not found."""
    row = models.Project.objects.filter(pk=project_id, deleted_at=None).first()
    if row is None:
        raise NotFoundError
    return _project(row)


@transaction.atomic
def create(person: Person, name: str) -> Access:
    if not person.can_create_projects:
        raise NotAllowedError
    project = models.Project.objects.create(name=name)
    open_project(project.pk)
    Membership.objects.create(project=project, user_id=person.id, role=Role.OWNER)
    result = Access(_project(project), person, Role.OWNER)
    record(result, "project.created", name)
    return result


@transaction.atomic
def change(who: Access, *, name: str, reviewers_may_download: bool, look: Look) -> Access:
    who.require_owner()
    check(look, name)
    # Read again and locked, so that the record says what this change really replaced.
    project = models.Project.objects.select_for_update().get(pk=who.project.id)
    after = {"name": name, "reviewers_may_download": reviewers_may_download, **asdict(look)}
    before = {key: getattr(project, key) for key in after}
    for key, value in after.items():
        setattr(project, key, value)
    project.save(update_fields=list(after))
    record(who, "project.changed", name, {"before": before})
    return replace(who, project=_project(project))


@transaction.atomic
def delete(who: Access) -> None:
    """Hides the project at once. It can be brought back for 30 days, then housekeeping erases it."""
    who.require_owner()
    models.Project.objects.filter(pk=who.project.id).update(deleted_at=timezone.now())
    record(who, "project.deleted", who.project.name)


def deleted(person: Person) -> list[Deleted]:
    return [Deleted(row.pk, row.name, row.deleted_at) for row in _recoverable(person) if row.deleted_at]


def _recoverable(person: Person) -> QuerySet[models.Project]:
    return models.Project.objects.filter(
        memberships__user=person.id, memberships__role=Role.OWNER, deleted_at__gt=timezone.now() - RECOVERABLE
    )


@transaction.atomic
def restore(person: Person, project_id: UUID) -> Access:
    project = _recoverable(person).filter(pk=project_id).first()
    if project is None:
        raise NotFoundError
    project.deleted_at = None
    project.save(update_fields=["deleted_at"])
    who = access(person, project_id)
    record(who, "project.restored", project.name)
    return who


def expired() -> list[UUID]:
    """Projects deleted so long ago that they have to be erased."""
    gone = models.Project.objects.filter(deleted_at__lte=timezone.now() - RECOVERABLE)
    return list(gone.values_list("pk", flat=True))


def all_deleted() -> dict[UUID, datetime]:
    """For the list that goes into every backup."""
    rows = models.Project.objects.order_by("pk").values_list("pk", "deleted_at")
    return {project: at for project, at in rows if at is not None}


def delete_again(gone: Mapping[UUID, datetime]) -> None:
    """After a backup was restored that is older than these deletions. The 30 days do not start again."""
    for project, at in gone.items():
        models.Project.objects.filter(pk=project).update(deleted_at=at)


def erase(project_id: UUID) -> None:
    """Removes the project's own rows. Call inside `erasing()`, after the other modules removed theirs."""
    models.Project.objects.filter(pk=project_id, deleted_at__isnull=False).delete()


def members(who: Access) -> list[Member]:
    roles = dict(Membership.objects.filter(project_id=who.project.id).values_list("user_id", "role"))
    people = accounts.people(set(roles)).values()
    return [Member(person, Role(roles[person.id])) for person in sorted(people, key=lambda p: p.name)]


@transaction.atomic
def set_role(who: Access, person_id: UUID, role: Role | None) -> None:
    """Gives a member another role, or none: then they leave the project."""
    if person_id != who.person.id or role is not None:
        who.require_owner()
    # Locks the project's memberships, so that two owners cannot remove each other at the same moment.
    locked = Membership.objects.select_for_update().filter(project_id=who.project.id)
    rows = {row.user_id: row for row in locked}
    member = rows.get(person_id)
    if member is None:
        raise NotFoundError
    others = [m for m in rows.values() if m.role == Role.OWNER and m.user_id != person_id]
    if role is not Role.OWNER and not others:
        raise refuse("last_owner", "A project needs at least one owner. Make someone else owner first.")
    if role is None:
        member.delete()
    else:
        member.role = role
        member.save(update_fields=["role"])
    record(who, "member.changed", str(person_id), {"role": role})


def join(project: models.Project, person: Person, role: Role) -> None:
    """Never takes a role away: an invitation as reviewer does not demote an owner."""
    open_project(project.pk)
    Membership.objects.get_or_create(project=project, user_id=person.id, defaults={"role": role})
    record(Access(_project(project), person, role), "member.joined", person.name, {"role": role})


def record(who: Access, action: str, subject: str = "", details: dict[str, object] | None = None) -> None:
    models.Change.objects.create(
        project_id=who.project.id,
        user_id=who.person.id,
        action=action,
        subject=subject[:300],
        details=details or {},
    )


def changes(who: Access, cut: slice) -> tuple[list[Change], int]:
    found = models.Change.objects.filter(project_id=who.project.id)
    rows = list(found.order_by("-at", "-pk")[cut])
    people = accounts.people({row.user_id for row in rows if row.user_id})
    entries = [
        Change(row.at, people[row.user_id].name if row.user_id else "", row.action, row.subject, row.details)
        for row in rows
    ]
    return entries, found.count()
