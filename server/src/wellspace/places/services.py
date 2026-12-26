"""Places: a name, and versions that never change once they are ready."""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING

from django.db import transaction
from django.db.models import Prefetch

from wellspace.common.errors import NotFoundError, Problem
from wellspace.common.lock import open_project_of
from wellspace.places import files, models
from wellspace.places.models import PlaceVersion, State
from wellspace.projects import contract as projects

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import datetime
    from uuid import UUID

    from django.db.models import QuerySet
    from pydantic import JsonValue

    from wellspace.common import geometry
    from wellspace.projects.contract import Access


@dataclass(frozen=True, slots=True)
class Version:
    id: UUID
    number: int
    state: State
    kind: str
    problems: list[Problem]
    report: dict[str, JsonValue]
    created_at: datetime


@dataclass(frozen=True, slots=True)
class Place:
    id: UUID
    name: str
    retired: bool
    versions: list[Version]


def as_version(row: PlaceVersion) -> Version:
    return Version(
        id=row.pk,
        number=row.number,
        state=State(row.state),
        kind=row.task["kind"],
        problems=[Problem(entry["code"], entry["message"]) for entry in row.problems],
        report=row.report,
        created_at=row.created_at,
    )


def _place(row: models.Place) -> Place:
    return Place(row.pk, row.name, row.retired, [as_version(version) for version in row.versions.all()])


def _rows(who: Access) -> QuerySet[models.Place]:
    # Without the manifests, which can be large and which no list shows.
    versions = PlaceVersion.objects.defer("manifest").order_by("number")
    found = models.Place.objects.filter(project_id=who.project.id).order_by("created_at")
    return found.prefetch_related(Prefetch("versions", versions))


def row(who: Access, place_id: UUID) -> models.Place:
    found = _rows(who).filter(pk=place_id).first()
    if found is None:
        raise NotFoundError
    return found


def of_project(who: Access) -> list[Place]:
    return [_place(found) for found in _rows(who)]


def get(who: Access, place_id: UUID) -> Place:
    return _place(row(who, place_id))


@transaction.atomic
def create(who: Access, name: str) -> Place:
    who.require_owner()
    place = models.Place.objects.create(project_id=who.project.id, name=name)
    projects.record(who, "place.created", name)
    return _place(place)


@transaction.atomic
def change(who: Access, place_id: UUID, *, name: str, retired: bool) -> Place:
    who.require_owner()
    place = row(who, place_id)
    place.name, place.retired = name, retired
    place.save(update_fields=["name", "retired"])
    projects.record(who, "place.changed", name, {"retired": retired})
    return _place(place)


def newest_ready(place_id: UUID, project_id: UUID) -> Version | None:
    """The version new visitors should see."""
    ready = PlaceVersion.objects.filter(place_id=place_id, place__project_id=project_id, state=State.READY)
    found = ready.order_by("-number").first()
    return as_version(found) if found else None


def versions(ids: Iterable[UUID]) -> dict[UUID, Version]:
    return {key: as_version(found) for key, found in PlaceVersion.objects.in_bulk(ids).items()}


def boundary(version_id: UUID) -> list[geometry.Point]:
    """Only of versions that are ready: the others have none yet."""
    ready = PlaceVersion.objects.get(pk=version_id, state=State.READY)
    return [(east, north) for east, north in (ready.manifest or {})["boundary"]]


def unlock(version_id: UUID) -> UUID:
    """Opens the project of a file somebody asks for. Whether they may have it is decided afterwards."""
    open_project_of("project_of_place_version", version_id)
    project = PlaceVersion.objects.filter(pk=version_id).values_list("place__project_id", flat=True).first()
    if project is None:
        raise NotFoundError
    return project


def erase(project_id: UUID) -> None:
    """Removes a deleted project's places. Call inside `erasing()`."""
    gone = list(PlaceVersion.objects.filter(place__project_id=project_id).values_list("pk", flat=True))
    models.Place.objects.filter(project_id=project_id).delete()
    # The files go last: if the database changes its mind, they are still needed.
    for version in gone:
        transaction.on_commit(partial(files.erase, version))
