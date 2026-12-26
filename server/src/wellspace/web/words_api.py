"""The texts of the survey app in the studio: for all projects, and for one."""

from __future__ import annotations

from dataclasses import asdict
from typing import Annotated, Self
from uuid import UUID

from django.http import HttpRequest
from ninja import Router, Status
from pydantic import Field

from wellspace.common.schema import Strict, Text
from wellspace.web import guard
from wellspace.wording import contract as wording

router = Router(tags=["words"], auth=guard.signed_in)
OF_PROJECT = "/projects/{project}/words"


class AppTextOut(Strict):
    key: str
    # What counts as long as nothing is written here: the start texts, or for a project the standard.
    usual: Text
    own: Text

    @classmethod
    def of(cls, entry: wording.Entry) -> Self:
        return cls(**asdict(entry))


class AppTextsIn(Strict):
    changes: Annotated[list[wording.NewText], Field(min_length=1, max_length=500)]


@router.get("/words", response=list[AppTextOut])
def list_words(request: HttpRequest) -> list[AppTextOut]:
    return [AppTextOut.of(entry) for entry in wording.for_all(guard.person(request))]


@router.put("/words", response={204: None})
def change_words(request: HttpRequest, body: AppTextsIn) -> Status[None]:
    wording.change_for_all(guard.person(request), body.changes)
    return Status(204, None)


@router.get(OF_PROJECT, response=list[AppTextOut])
def list_project_words(request: HttpRequest, project: UUID) -> list[AppTextOut]:
    return [AppTextOut.of(entry) for entry in wording.for_project(guard.enter(request, project))]


@router.put(OF_PROJECT, response={204: None})
def change_project_words(request: HttpRequest, project: UUID, body: AppTextsIn) -> Status[None]:
    wording.change_for_project(guard.enter(request, project), body.changes)
    return Status(204, None)
