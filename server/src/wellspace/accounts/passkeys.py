"""Which passkeys open an account, and the links for people who have none (any more)."""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from django.db import IntegrityError, transaction
from django.utils import timezone

from wellspace.accounts import ceremonies
from wellspace.accounts.models import AccessLink, Passkey, User
from wellspace.accounts.services import Person, as_person, normal_email
from wellspace.common.errors import NotFoundError, refuse

if TYPE_CHECKING:
    from datetime import datetime
    from uuid import UUID

    from django.http import HttpRequest

    from wellspace.accounts.ceremonies import NewPasskey

# Short, because whoever holds the link gets into the account.
VALID = timedelta(hours=24)


@dataclass(frozen=True, slots=True)
class Key:
    id: UUID
    created_at: datetime
    used_at: datetime | None


@dataclass(frozen=True, slots=True)
class Link:
    # Shown once, never stored.
    secret: str
    expires_at: datetime


def owner_of(request: HttpRequest, answer: dict[str, Any]) -> Person:
    """Whoever holds the passkey that answered the question asked in this browser."""
    found = Passkey.objects.select_related("user").filter(credential=ceremonies.credential_of(answer)).first()
    ceremonies.check_answer(request, answer, bytes(found.public_key) if found else None)
    if found is None or not found.user.is_active:
        raise refuse("wrong_passkey", "This passkey does not open an account here.")
    Passkey.objects.filter(pk=found.pk).update(used_at=timezone.now())
    return as_person(found.user)


def ask_newcomer(request: HttpRequest, email: str, name: str) -> dict[str, Any]:
    """For somebody who gets an account only once the passkey exists."""
    return ceremonies.ask_for_new(request, uuid4(), email, name)


def ask_person(request: HttpRequest, person: Person) -> dict[str, Any]:
    known = Passkey.objects.filter(user_id=person.id).values_list("credential", flat=True)
    return ceremonies.ask_for_new(request, person.id, person.email, person.name, [bytes(k) for k in known])


def create(email: str, name: str, passkey: NewPasskey | None, *, can_create_projects: bool = False) -> Person:
    """Without a passkey, the person needs a link before they can sign in."""
    user = User(email=normal_email(email), name=name.strip(), can_create_projects=can_create_projects)
    if passkey:
        user.id = passkey.account
    try:
        with transaction.atomic():
            user.save()
            if passkey:
                _store(passkey)
    except IntegrityError as error:
        raise refuse("email_taken", "This email already has an account.", "email") from error
    return as_person(user)


def _store(passkey: NewPasskey) -> None:
    Passkey.objects.create(
        user_id=passkey.account, credential=passkey.credential, public_key=passkey.public_key
    )


def keys(person: Person) -> list[Key]:
    rows = Passkey.objects.filter(user_id=person.id).order_by("created_at")
    return [Key(row.pk, row.created_at, row.used_at) for row in rows]


def add_key(person: Person, passkey: NewPasskey) -> None:
    _made_for(person, passkey)
    try:
        with transaction.atomic():
            _store(passkey)
    except IntegrityError as error:
        raise refuse("passkey_known", "This passkey is here already.") from error


def _made_for(person: Person, passkey: NewPasskey) -> None:
    if passkey.account != person.id:
        raise refuse("wrong_passkey", "This passkey does not open an account here.")


@transaction.atomic
def remove_key(person: Person, key: UUID) -> None:
    """Never the last one, or nobody could get in any more."""
    # Locked, so that two passkeys removed at the same moment do not leave none.
    mine = {row.pk: row for row in Passkey.objects.select_for_update().filter(user_id=person.id)}
    if key not in mine:
        raise NotFoundError
    if len(mine) == 1:
        raise refuse("last_passkey", "This is your only passkey. Add another one first.")
    mine[key].delete()


def _hash(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def new_link(person: UUID) -> Link:
    """Changes nothing yet: only who uses the link replaces the passkeys."""
    if not User.objects.filter(pk=person, is_active=True).exists():
        raise NotFoundError
    link = Link(secrets.token_urlsafe(), timezone.now() + VALID)
    AccessLink.objects.update_or_create(
        user_id=person, defaults={"secret_hash": _hash(link.secret), "expires_at": link.expires_at}
    )
    return link


def link_for(secret: str) -> Person:
    return as_person(_link(secret).user)


def _link(secret: str, *, lock: bool = False) -> AccessLink:
    links = AccessLink.objects.select_for_update(of=("self",)) if lock else AccessLink.objects.all()
    valid = links.select_related("user").filter(expires_at__gt=timezone.now(), user__is_active=True)
    link = valid.filter(secret_hash=_hash(secret)).first()
    if link is None:
        raise NotFoundError
    return link


@transaction.atomic
def use_link(secret: str, passkey: NewPasskey) -> Person:
    """The new passkey is the only one from now on, and whoever is still signed in is signed out."""
    link = _link(secret, lock=True)
    person = as_person(link.user)
    _made_for(person, passkey)
    link.delete()
    Passkey.objects.filter(user_id=person.id).delete()
    _store(passkey)
    User.objects.filter(pk=person.id).update(entrance=uuid4())
    return person
