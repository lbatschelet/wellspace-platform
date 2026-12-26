"""Invitations by link. Only the fingerprint of the secret is stored."""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING

from django.db import transaction
from django.utils import timezone

from wellspace.accounts import contract as accounts
from wellspace.common.errors import NotAllowedError, NotFoundError, refuse
from wellspace.projects import models, services
from wellspace.projects.models import Role

if TYPE_CHECKING:
    from datetime import datetime
    from uuid import UUID

    from django.db.models import QuerySet

    from wellspace.accounts.contract import Person
    from wellspace.projects.services import Access

VALID = timedelta(days=7)


@dataclass(frozen=True, slots=True)
class Issued:
    # Shown once, never stored.
    secret: str
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class Invitation:
    id: UUID
    email: str
    role: Role
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class Invited:
    email: str
    project: str | None
    invited_by: str | None


def _hash(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def _issue(email: str, invited_by: Person, **scope: object) -> Issued:
    secret = secrets.token_urlsafe(32)
    invitation = models.Invitation.objects.create(
        email=email,
        invited_by_id=invited_by.id,
        secret_hash=_hash(secret),
        expires_at=timezone.now() + VALID,
        **scope,
    )
    return Issued(secret, invitation.expires_at)


@transaction.atomic
def invite(who: Access, email: str, role: Role) -> Issued:
    who.require_owner()
    email = accounts.normal_email(email)
    services.record(who, "member.invited", email, {"role": role})
    return _issue(email, who.person, project_id=who.project.id, role=role)


def invite_to_platform(person: Person, email: str) -> Issued:
    if not person.is_administrator:
        raise NotAllowedError
    return _issue(accounts.normal_email(email), person)


def invitations(who: Access) -> list[Invitation]:
    who.require_owner()
    waiting = _valid().filter(project_id=who.project.id).order_by("created_at")
    return [Invitation(row.pk, row.email, Role(row.role), row.expires_at) for row in waiting]


@transaction.atomic
def withdraw(who: Access, invitation_id: UUID) -> None:
    who.require_owner()
    invitation = _valid().filter(project_id=who.project.id, pk=invitation_id).first()
    if invitation is None:
        raise NotFoundError
    services.record(who, "member.uninvited", invitation.email)
    invitation.delete()


def _valid() -> QuerySet[models.Invitation]:
    return models.Invitation.objects.filter(used_at=None, expires_at__gt=timezone.now()).exclude(
        project__deleted_at__isnull=False
    )


def invited(secret: str) -> Invited:
    invitation = _valid().select_related("project").filter(secret_hash=_hash(secret)).first()
    if invitation is None:
        raise NotFoundError
    project, by = invitation.project, invitation.invited_by_id
    return Invited(
        email=invitation.email,
        project=project.name if project else None,
        invited_by=accounts.people({by})[by].name if by else None,
    )


@transaction.atomic
def accept(secret: str, *, name: str, password: str) -> Person:
    """Creates the account, or, if the email already has one, checks its password."""
    # Locked, so that the same link used twice at the same moment still works only once.
    invitation = _valid().select_for_update(of=("self",)).filter(secret_hash=_hash(secret)).first()
    if invitation is None:
        raise NotFoundError
    person = _person(invitation, name, password)
    if invitation.project:
        services.join(invitation.project, person, Role(invitation.role))
    invitation.used_at = timezone.now()
    invitation.save(update_fields=["used_at"])
    return person


def _person(invitation: models.Invitation, name: str, password: str) -> Person:
    to_the_platform = invitation.project_id is None
    if accounts.find(invitation.email) is None:
        return accounts.create(invitation.email, name, password, can_create_projects=to_the_platform)
    person = accounts.check_login(invitation.email, password)
    if person is None:
        raise refuse("wrong_password", "This email already has an account. Enter its password.", "password")
    if to_the_platform:
        return accounts.allow_projects(person)
    return person
