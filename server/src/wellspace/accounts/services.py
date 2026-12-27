"""Who has an account, and with which rights."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import uuid4

from wellspace.accounts.models import User
from wellspace.common.errors import NotFoundError

if TYPE_CHECKING:
    from collections.abc import Collection
    from uuid import UUID


@dataclass(frozen=True, slots=True)
class Person:
    """Somebody who works in the studio, as the rest of the server sees them."""

    id: UUID
    email: str
    name: str
    is_administrator: bool
    can_create_projects: bool
    is_active: bool


def as_person(user: User) -> Person:
    rights = user.is_administrator, user.can_create_projects
    return Person(user.pk, user.email, user.name, *rights, user.is_active)


def normal_email(email: str) -> str:
    return email.strip().lower()


def find(email: str) -> Person | None:
    user = User.objects.filter(email=normal_email(email), is_active=True).first()
    return as_person(user) if user else None


def people(ids: Collection[UUID]) -> dict[UUID, Person]:
    """Also those whose account is switched off: their names stay beside what they did."""
    return {key: as_person(user) for key, user in User.objects.in_bulk(ids).items()}


def make_administrator(person: Person) -> Person:
    return _give(person, is_administrator=True, can_create_projects=True)


def allow_projects(person: Person) -> Person:
    return _give(person, can_create_projects=True)


def _give(person: Person, **rights: bool) -> Person:
    User.objects.filter(pk=person.id).update(**rights)
    return as_person(User.objects.get(pk=person.id))


def everybody() -> list[Person]:
    return [as_person(user) for user in User.objects.order_by("name", "email")]


def switch(person: UUID, *, on: bool) -> None:
    """Off: signed out at once, and no way back in. What the person did and belongs to stays as it is."""
    if not User.objects.filter(pk=person).update(is_active=on, entrance=uuid4()):
        raise NotFoundError
