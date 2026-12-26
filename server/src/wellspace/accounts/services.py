"""Who has an account, with which password and which rights."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from django.contrib.auth import password_validation
from django.contrib.auth.hashers import check_password, make_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from wellspace.accounts.models import User
from wellspace.common.errors import Problem, RefusedError, refuse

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


def as_person(user: User) -> Person:
    return Person(user.pk, user.email, user.name, user.is_administrator, user.can_create_projects)


def normal_email(email: str) -> str:
    return email.strip().lower()


def _find(email: str) -> User | None:
    return User.objects.filter(email=normal_email(email), is_active=True).first()


def find(email: str) -> Person | None:
    user = _find(email)
    return as_person(user) if user else None


def people(ids: Collection[UUID]) -> dict[UUID, Person]:
    """Also those whose account is switched off: their names stay beside what they did."""
    return {key: as_person(user) for key, user in User.objects.in_bulk(ids).items()}


def check_login(email: str, password: str) -> Person | None:
    user = _find(email)
    # Without an account the same work is done, so that the time does not tell.
    correct = check_password(password, user.password if user else make_password("nobody"))
    return as_person(user) if user and correct else None


def create(email: str, name: str, password: str, *, can_create_projects: bool) -> Person:
    user = User(email=normal_email(email), name=name.strip(), can_create_projects=can_create_projects)
    set_password(user, password)
    try:
        with transaction.atomic():
            user.save()
    except IntegrityError as error:
        raise refuse("email_taken", "This email already has an account.", "email") from error
    return as_person(user)


def make_administrator(person: Person) -> Person:
    return _give(person, is_administrator=True, can_create_projects=True)


def allow_projects(person: Person) -> Person:
    return _give(person, can_create_projects=True)


def _give(person: Person, **rights: bool) -> Person:
    User.objects.filter(pk=person.id).update(**rights)
    return as_person(User.objects.get(pk=person.id))


def set_password(user: User, password: str) -> None:
    """Does not save the account yet."""
    try:
        password_validation.validate_password(password, user)
    except ValidationError as error:
        raise RefusedError([Problem("weak_password", text, "password") for text in error.messages]) from error
    user.set_password(password)
