"""Who is signed in in which browser."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.contrib.auth import get_user, login, logout, update_session_auth_hash

from wellspace.accounts.models import User
from wellspace.accounts.services import Person, as_person, set_password
from wellspace.common.errors import refuse

if TYPE_CHECKING:
    from django.http import HttpRequest


def _user(request: HttpRequest) -> User | None:
    user = get_user(request)
    return user if isinstance(user, User) else None


def signed_in(request: HttpRequest) -> Person | None:
    user = _user(request)
    return as_person(user) if user else None


def sign_in(request: HttpRequest, person: Person) -> None:
    """Only for somebody whose password was just checked."""
    login(request, User.objects.get(pk=person.id))


def sign_out(request: HttpRequest) -> None:
    logout(request)


def change_password(request: HttpRequest, old: str, new: str) -> None:
    """For the person signed in here. Signs them out everywhere else."""
    user = _user(request)
    if user is None or not user.check_password(old):
        raise refuse("wrong_password", "The current password is not correct.", "old")
    set_password(user, new)
    user.save(update_fields=["password"])
    # Django renews the session only of the person it finds here.
    request.user = user
    update_session_auth_hash(request, user)
