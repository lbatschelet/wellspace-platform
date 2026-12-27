"""Who is signed in in which browser."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.contrib.auth import get_user, login, logout

from wellspace.accounts.models import User
from wellspace.accounts.services import Person, as_person

if TYPE_CHECKING:
    from django.http import HttpRequest


def _user(request: HttpRequest) -> User | None:
    user = get_user(request)
    return user if isinstance(user, User) else None


def signed_in(request: HttpRequest) -> Person | None:
    user = _user(request)
    return as_person(user) if user else None


def sign_in(request: HttpRequest, person: Person) -> None:
    """Only for somebody who just proved who they are."""
    login(request, User.objects.get(pk=person.id))


def sign_out(request: HttpRequest) -> None:
    logout(request)
