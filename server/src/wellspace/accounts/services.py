"""People who work in the studio. Participants of surveys have no account."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from django.contrib.auth import password_validation
from django.contrib.auth.hashers import check_password, make_password
from django.core.exceptions import ValidationError

from wellspace.accounts.models import User
from wellspace.common.errors import Problem, RefusedError

if TYPE_CHECKING:
    from collections.abc import Collection


def normal_email(email: str) -> str:
    return email.strip().lower()


def find(email: str) -> User | None:
    return User.objects.filter(email=normal_email(email), is_active=True).first()


def by_id(user_ids: Collection[UUID]) -> dict[UUID, User]:
    return User.objects.in_bulk(user_ids)


def check_login(email: str, password: str) -> User | None:
    user = find(email)
    correct = check_password(password, user.password if user else make_password("nobody"))
    return user if user and correct else None


def create(email: str, name: str, password: str, *, can_create_projects: bool) -> User:
    user = User(email=normal_email(email), name=name.strip(), can_create_projects=can_create_projects)
    _set_password(user, password)
    user.save()
    return user


def make_administrator(user: User) -> None:
    user.is_administrator = True
    user.can_create_projects = True
    user.save(update_fields=["is_administrator", "can_create_projects"])


def allow_projects(user: User) -> None:
    user.can_create_projects = True
    user.save(update_fields=["can_create_projects"])


def change_password(user: User, old: str, new: str) -> None:
    if not user.check_password(old):
        raise RefusedError([Problem("wrong_password", "The current password is not correct.", "old")])
    _set_password(user, new)
    user.save(update_fields=["password"])


def _set_password(user: User, password: str) -> None:
    try:
        password_validation.validate_password(password, user)
    except ValidationError as error:
        raise RefusedError([Problem("weak_password", text, "password") for text in error.messages]) from error
    user.set_password(password)
