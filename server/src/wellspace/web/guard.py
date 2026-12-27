"""Who is asking, and from where."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, cast
from uuid import UUID

from django.conf import settings
from django.http import HttpRequest
from ninja.errors import HttpError
from ninja.utils import check_csrf

from wellspace.accounts import contract as accounts
from wellspace.common.errors import NotAllowedError
from wellspace.common.limits import Limit, count
from wellspace.projects import contract as projects

if TYPE_CHECKING:
    from wellspace.accounts.contract import Person
    from wellspace.projects.contract import Access

# Generous, because a whole class may answer from one university network.
VISITS = Limit("visits", 1000, timedelta(hours=1))
SUBMISSIONS = Limit("submissions", 2000, timedelta(hours=1))
# Enough for a class of thirty with ten files each.
FILES = Limit("files", 300, timedelta(hours=1))
# Few people report anything, and this is open to all. A whole office may still do it at once.
REPORTS = Limit("reports", 10, timedelta(hours=1))
# Nobody can guess a passkey or a link, but trying costs us work. A whole office may come at once.
ENTRANCE = Limit("entrance", 100, timedelta(minutes=15))


def address(request: HttpRequest) -> str:
    """The visitor's internet address. Names given by strangers' proxies are not believed."""
    trusted = settings.TRUSTED_PROXIES
    chain = [part.strip() for part in request.headers.get("X-Forwarded-For", "").split(",") if part.strip()]
    if trusted and len(chain) >= trusted:
        return chain[-trusted]
    return str(request.META["REMOTE_ADDR"])


def limit(request: HttpRequest, what: Limit) -> None:
    count(what, address(request))


def same_site(request: HttpRequest) -> bool:
    """For requests without login that must still come from our own pages."""
    if check_csrf(request):
        raise HttpError(403, "This request did not come from Wellspace.")
    return True


def entering(request: HttpRequest) -> bool:
    """For everything at the entrance, where nobody is signed in yet."""
    limit(request, ENTRANCE)
    return same_site(request)


def signed_in(request: HttpRequest) -> Person | None:
    """The entrance to the studio. `person` returns what it found."""
    found = accounts.signed_in(request)
    if found and request.method not in {"GET", "HEAD"}:
        same_site(request)
    return found


def person(request: HttpRequest) -> Person:
    """Only in endpoints behind `signed_in`, whose finding Ninja keeps in `auth`."""
    return cast("Person", vars(request)["auth"])


def administrator(request: HttpRequest) -> Person:
    if not person(request).is_administrator:
        raise NotAllowedError
    return person(request)


def enter(request: HttpRequest, project: UUID) -> Access:
    """Proof that the person belongs to the project. If not, the project does not exist for them."""
    return projects.access(person(request), project)
