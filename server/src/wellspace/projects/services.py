"""Projects, who may do what in them, and the record of changes."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import timedelta
from typing import TYPE_CHECKING

from django.db import transaction
from django.utils import timezone

from wellspace.common.errors import NotAllowedError, NotFoundError, refuse
from wellspace.common.lock import open_project
from wellspace.projects.look import Look, check
from wellspace.projects.models import Change, Membership, Project, Role

if TYPE_CHECKING:
    from uuid import UUID

    from django.db.models import QuerySet

    from wellspace.accounts.contract import Person

__all__ = ["Access", "Look", "Role"]

RECOVERABLE = timedelta(days=30)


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


def access(person: Person, project_id: UUID) -> Access:
    membership = (
        Membership.objects.select_related("project")
        .filter(user_id=person.id, project_id=project_id, project__deleted_at=None)
        .first()
    )
    if membership is None:
        raise NotFoundError
    open_project(project_id)
    return Access(membership.project, person, Role(membership.role))


def of(person: Person) -> list[Access]:
    memberships = Membership.objects.select_related("project").filter(
        user_id=person.id, project__deleted_at=None
    )
    return [Access(m.project, person, Role(m.role)) for m in memberships.order_by("-project__created_at")]


@transaction.atomic
def create(person: Person, name: str) -> Access:
    if not person.can_create_projects:
        raise NotAllowedError
    project = Project.objects.create(name=name)
    open_project(project.pk)
    Membership.objects.create(project=project, user_id=person.id, role=Role.OWNER)
    result = Access(project, person, Role.OWNER)
    record(result, "project.created", name)
    return result


def look_of(project: Project) -> Look:
    return Look(slanted=project.slanted, field=project.field, on_field=project.on_field)


@transaction.atomic
def change(who: Access, *, name: str, reviewers_may_download: bool, look: Look) -> None:
    who.require_owner()
    check(look, name)
    project = who.project
    after = {"name": name, "reviewers_may_download": reviewers_may_download, **asdict(look)}
    before = {key: getattr(project, key) for key in after}
    for key, value in after.items():
        setattr(project, key, value)
    project.save(update_fields=list(after))
    record(who, "project.changed", name, {"before": before})


@transaction.atomic
def delete(who: Access) -> None:
    """Hides the project at once. It can be brought back for 30 days, then housekeeping erases it."""
    who.require_owner()
    Project.objects.filter(pk=who.project.pk).update(deleted_at=timezone.now())
    record(who, "project.deleted", who.project.name)


def deleted(person: Person) -> QuerySet[Project]:
    return Project.objects.filter(
        memberships__user=person.id, memberships__role=Role.OWNER, deleted_at__gt=timezone.now() - RECOVERABLE
    )


@transaction.atomic
def restore(person: Person, project_id: UUID) -> Access:
    project = deleted(person).filter(pk=project_id).first()
    if project is None:
        raise NotFoundError
    project.deleted_at = None
    project.save(update_fields=["deleted_at"])
    who = access(person, project_id)
    record(who, "project.restored", project.name)
    return who


def expired() -> list[UUID]:
    """Projects deleted so long ago that they have to be erased."""
    gone = Project.objects.filter(deleted_at__lte=timezone.now() - RECOVERABLE)
    return list(gone.values_list("pk", flat=True))


def erase(project_id: UUID) -> None:
    """Removes the project's own rows. Call inside `erasing()`, after the other modules removed theirs."""
    Project.objects.filter(pk=project_id, deleted_at__isnull=False).delete()


def members(who: Access) -> QuerySet[Membership]:
    return Membership.objects.filter(project=who.project).select_related("user").order_by("user__name")


@transaction.atomic
def set_role(who: Access, person_id: UUID, role: Role | None) -> None:
    """Gives a member another role, or none: then they leave the project."""
    if person_id != who.person.id or role is not None:
        who.require_owner()
    # Locks the project's memberships, so that two owners cannot remove each other at the same moment.
    rows = {m.user_id: m for m in Membership.objects.select_for_update().filter(project=who.project)}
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


def join(project: Project, person: Person, role: Role) -> None:
    """Never takes a role away: an invitation as reviewer does not demote an owner."""
    open_project(project.pk)
    Membership.objects.get_or_create(project=project, user_id=person.id, defaults={"role": role})
    record(Access(project, person, role), "member.joined", person.name, {"role": role})


def record(who: Access, action: str, subject: str = "", details: dict[str, object] | None = None) -> None:
    Change.objects.create(
        project=who.project,
        user_id=who.person.id,
        action=action,
        subject=subject[:300],
        details=details or {},
    )


def changes(who: Access) -> QuerySet[Change]:
    return Change.objects.filter(project=who.project).select_related("user").order_by("-at", "-pk")
