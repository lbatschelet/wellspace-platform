"""Places: a name, and versions that are imported by the 3D worker and never change afterwards."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

from django.db import transaction

from wellspace.common import geometry
from wellspace.common.errors import NotFoundError
from wellspace.common.lock import open_project_of
from wellspace.places import files
from wellspace.places.models import Place, PlaceVersion, State
from wellspace.projects import contract as projects

if TYPE_CHECKING:
    from uuid import UUID

    from django.db.models import QuerySet

    from wellspace.accounts.contract import Person
    from wellspace.projects.contract import Access


def of_project(who: Access) -> QuerySet[Place]:
    return Place.objects.filter(project_id=who.project.id).prefetch_related("versions").order_by("created_at")


def get(who: Access, place_id: UUID) -> Place:
    place = of_project(who).filter(pk=place_id).first()
    if place is None:
        raise NotFoundError
    return place


@transaction.atomic
def create(who: Access, name: str) -> Place:
    who.require_owner()
    place = Place.objects.create(project_id=who.project.id, name=name)
    projects.record(who, "place.created", name)
    return place


@transaction.atomic
def change(who: Access, place_id: UUID, *, name: str, retired: bool) -> Place:
    who.require_owner()
    place = get(who, place_id)
    place.name, place.retired = name, retired
    place.save(update_fields=["name", "retired"])
    projects.record(who, "place.changed", name, {"retired": retired})
    return place


def newest_ready(place_id: UUID, project_id: UUID) -> PlaceVersion | None:
    """The version new visitors should see."""
    return (
        PlaceVersion.objects.filter(place_id=place_id, place__project_id=project_id, state=State.READY)
        .order_by("-number")
        .first()
    )


def boundary(version: PlaceVersion) -> list[geometry.Point]:
    return [(e, n) for e, n in version.manifest["boundary"]] if version.manifest else []


def unlock(version_id: UUID) -> None:
    """Opens the project of a file somebody asks for. Whether they may have it is decided afterwards."""
    open_project_of("project_of_place_version", version_id)


def belongs_to(version_id: UUID, user: Person) -> bool:
    return PlaceVersion.objects.filter(
        pk=version_id, place__project__memberships__user=user.id, place__project__deleted_at=None
    ).exists()


def erase(project_id: UUID) -> None:
    """Removes a deleted project's places. Call inside `erasing()`."""
    versions = PlaceVersion.objects.filter(place__project_id=project_id)
    gone = list(versions.values_list("pk", flat=True))
    Place.objects.filter(project_id=project_id).delete()
    for version in gone:
        transaction.on_commit(partial(files.erase, version))
