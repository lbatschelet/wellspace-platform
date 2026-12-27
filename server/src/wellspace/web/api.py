"""Puts the interface together and gives every kind of error one kind of reply."""

from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from ninja import NinjaAPI
from ninja.errors import ValidationError

from wellspace.common.errors import (
    ConflictError,
    NotAllowedError,
    NotFoundError,
    Problem,
    RefusedError,
)
from wellspace.common.limits import TooManyError
from wellspace.surveys.contract import ClosedError
from wellspace.web import (
    accounts_api,
    reports_api,
    schemas,
    studio_api,
    survey_api,
    surveys_api,
    words_api,
)

api = NinjaAPI(title="Wellspace", version="1", docs_url=None, openapi_url=None)
api.add_router("/survey", survey_api.router)
api.add_router("/studio", accounts_api.entrance)
api.add_router("/studio", accounts_api.router)
api.add_router("/studio", studio_api.router)
api.add_router("/studio", surveys_api.router)
api.add_router("/studio", words_api.router)
api.add_router("/studio", reports_api.router)
api.add_router("", reports_api.telling)


def _reply(request: HttpRequest, status: int, problems: list[Problem], **more: object) -> HttpResponse:
    body = schemas.problems_out(problems).model_dump()
    return api.create_response(request, {**body, **more}, status=status)


@api.exception_handler(NotFoundError)
def _not_found(request: HttpRequest, _error: NotFoundError) -> HttpResponse:
    return _reply(request, 404, [Problem("not_found", "This does not exist.")])


@api.exception_handler(ClosedError)
def _closed(request: HttpRequest, error: ClosedError) -> HttpResponse:
    problem = Problem("closed", "This survey is closed.")
    more = {"title": error.title, "message": error.message, "default_language": error.default_language}
    return _reply(request, 410, [problem], **more)


@api.exception_handler(NotAllowedError)
def _not_allowed(request: HttpRequest, _error: NotAllowedError) -> HttpResponse:
    return _reply(request, 403, [Problem("not_allowed", "Your role does not allow this.")])


@api.exception_handler(ConflictError)
def _conflict(request: HttpRequest, _error: ConflictError) -> HttpResponse:
    message = "Someone else saved this in the meantime. Load it again before you go on."
    return _reply(request, 409, [Problem("changed_meanwhile", message)])


@api.exception_handler(TooManyError)
def _too_many(request: HttpRequest, _error: TooManyError) -> HttpResponse:
    return _reply(request, 429, [Problem("too_many", "Too many attempts. Please wait a while.")])


@api.exception_handler(RefusedError)
def _refused(request: HttpRequest, error: RefusedError) -> HttpResponse:
    return _reply(request, 422, error.problems)


@api.exception_handler(ValidationError)
def _invalid(request: HttpRequest, error: ValidationError) -> HttpResponse:
    problems = [
        # The first two parts name the request, not the field: ("body", "body", "name").
        Problem("invalid", str(entry["msg"]), ".".join(str(part) for part in entry["loc"][2:]))
        for entry in error.errors
    ]
    return _reply(request, 422, problems)
