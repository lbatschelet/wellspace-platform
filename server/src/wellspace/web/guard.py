"""Who is asking, and from where."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, cast
from uuid import UUID

from django.conf import settings
from django.http import HttpRequest
from ninja.errors import HttpError
from ninja.utils import check_csrf

from wellspace.common.limits import Limit, count
from wellspace.projects import services as projects

if TYPE_CHECKING:
    from wellspace.accounts.models import User
    from wellspace.projects.services import Access

# Generous, because a whole class may answer from one university network.
VISITS = Limit("visits", 1000, timedelta(hours=1))
SUBMISSIONS = Limit("submissions", 2000, timedelta(hours=1))
# Per address and per account, so that neither many accounts nor many addresses help.
SECRETS = Limit("secrets", 30, timedelta(minutes=15))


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


def signed_in(request: HttpRequest) -> User | None:
    user = request.user
    if not user.is_authenticated:
        return None
    if request.method not in {"GET", "HEAD"}:
        same_site(request)
    return user


def person(request: HttpRequest) -> User:
    """Only in endpoints behind `signed_in`."""
    return cast("User", request.user)


def enter(request: HttpRequest, project: UUID) -> Access:
    """Proof that the person belongs to the project. If not, the project does not exist for them."""
    return projects.access(person(request), project)
