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
from wellspace.projects import services
from wellspace.projects.models import Invitation, Role

if TYPE_CHECKING:
    from uuid import UUID

    from django.db.models import QuerySet

    from wellspace.accounts.contract import Person
    from wellspace.projects.services import Access

VALID = timedelta(days=7)


@dataclass(frozen=True, slots=True)
class Issued:
    invitation: Invitation
    # Shown once, never stored.
    secret: str


def _hash(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def _issue(email: str, invited_by: Person, **scope: object) -> Issued:
    secret = secrets.token_urlsafe(32)
    invitation = Invitation(
        email=accounts.normal_email(email),
        invited_by_id=invited_by.id,
        secret_hash=_hash(secret),
        expires_at=timezone.now() + VALID,
        **scope,
    )
    invitation.save()
    return Issued(invitation, secret)


@transaction.atomic
def to_project(who: Access, email: str, role: Role) -> Issued:
    who.require_owner()
    issued = _issue(email, who.person, project=who.project, role=role)
    services.record(who, "member.invited", issued.invitation.email, {"role": role})
    return issued


def to_platform(person: Person, email: str) -> Issued:
    if not person.is_administrator:
        raise NotAllowedError
    return _issue(email, person)


def of_project(who: Access) -> QuerySet[Invitation]:
    who.require_owner()
    return Invitation.objects.filter(
        project=who.project, used_at=None, expires_at__gt=timezone.now()
    ).order_by("created_at")


@transaction.atomic
def withdraw(who: Access, invitation_id: UUID) -> None:
    invitation = of_project(who).filter(pk=invitation_id).first()
    if invitation is None:
        raise NotFoundError
    services.record(who, "member.uninvited", invitation.email)
    invitation.delete()


def _valid() -> QuerySet[Invitation]:
    return Invitation.objects.filter(used_at=None, expires_at__gt=timezone.now()).exclude(
        project__deleted_at__isnull=False
    )


def find(secret: str) -> Invitation:
    invitation = _valid().select_related("project", "invited_by").filter(secret_hash=_hash(secret)).first()
    if invitation is None:
        raise NotFoundError
    return invitation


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


def _person(invitation: Invitation, name: str, password: str) -> Person:
    to_the_platform = invitation.project_id is None
    if accounts.find(invitation.email) is None:
        return accounts.create(invitation.email, name, password, can_create_projects=to_the_platform)
    person = accounts.check_login(invitation.email, password)
    if person is None:
        raise refuse("wrong_password", "This email already has an account. Enter its password.", "password")
    if to_the_platform:
        return accounts.allow_projects(person)
    return person
