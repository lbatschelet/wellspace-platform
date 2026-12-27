"""The files of finished places, the pictures of projects, and the pages of the two apps."""

from __future__ import annotations

import mimetypes
from functools import cache
from pathlib import Path
from uuid import UUID

from django.conf import settings
from django.http import FileResponse, HttpRequest, HttpResponse, JsonResponse
from django.http.response import HttpResponseBase
from django.shortcuts import redirect
from django.views.decorators.http import require_safe

from wellspace.accounts import contract as accounts
from wellspace.common.errors import NotFoundError
from wellspace.files import contract as files
from wellspace.places import contract as places
from wellspace.projects import contract as projects
from wellspace.surveys import contract as surveys

TYPES = {".glb": "model/gltf-binary", ".json": "application/json", ".webp": "image/webp"}
YEAR = 60 * 60 * 24 * 365


@require_safe
def health(_request: HttpRequest) -> JsonResponse:
    return JsonResponse({"status": "ok"})


@require_safe
def home(_request: HttpRequest) -> HttpResponse:
    return redirect("/studio")


@require_safe
def place_file(request: HttpRequest, version: UUID, name: str) -> HttpResponseBase:
    try:
        project = places.unlock(version)
        public = surveys.is_public(version)
        if not public:
            _only_members(request, project)
        path = places.locate(version, name)
    except NotFoundError:
        return HttpResponse(status=404)
    return _for_ever(path, public=public)


@require_safe
def picture_file(request: HttpRequest, picture: UUID) -> HttpResponseBase:
    try:
        project = files.unlock_picture(picture)
        public = surveys.shows_picture(picture)
        if not public:
            _only_members(request, project)
        path = files.locate_picture(picture)
    except NotFoundError:
        return HttpResponse(status=404)
    return _for_ever(path, public=public)


def _for_ever(path: Path, *, public: bool) -> FileResponse:
    """Versions of places and pictures never change, so a browser never has to ask again."""
    kind = TYPES.get(path.suffix) or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    who = "public" if public else "private"
    headers = {"Cache-Control": f"{who}, max-age={YEAR}, immutable"}
    return FileResponse(path.open("rb"), content_type=kind, headers=headers)


def _only_members(request: HttpRequest, project: UUID) -> None:
    person = accounts.signed_in(request)
    if person is None:
        raise NotFoundError
    projects.access(person, project)


@cache
def _page(app: str) -> bytes:
    return Path(settings.WEB, app, "dist", "index.html").read_bytes()


def _app(name: str) -> HttpResponse:
    return HttpResponse(_page(name), headers={"Cache-Control": "no-cache"})


@require_safe
def survey_app(_request: HttpRequest, path: str = "") -> HttpResponse:
    return _app("survey")


@require_safe
def studio_app(_request: HttpRequest, path: str = "") -> HttpResponse:
    return _app("studio")
