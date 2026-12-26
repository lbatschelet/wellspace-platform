"""Places: a name, and versions that are imported by the 3D worker and never change afterwards."""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import timedelta
from functools import partial
from typing import TYPE_CHECKING, Annotated, Any, Literal

from django.conf import settings
from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from pydantic import Field, StringConstraints

from wellspace.common import contracts, geometry
from wellspace.common.errors import NotFoundError, refuse
from wellspace.common.geometry import Position, Ring
from wellspace.common.lock import open_project_of
from wellspace.common.schema import Strict
from wellspace.places import files
from wellspace.places.models import Place, PlaceVersion, State
from wellspace.projects import contract as projects

if TYPE_CHECKING:
    from uuid import UUID

    from django.core.files.uploadedfile import UploadedFile
    from django.db.models import QuerySet

    from wellspace.accounts.contract import Person
    from wellspace.projects.contract import Access

log = logging.getLogger(__name__)

PATIENCE = timedelta(minutes=30)
LARGEST_AREA_M2 = 4_000_000
Credit = Annotated[str, StringConstraints(min_length=1, max_length=300, strip_whitespace=True)]


class ReferencePoint(Strict):
    """The same spot in the model and in Switzerland."""

    model: tuple[float, float, float]
    position: Position


class ModelTask(Strict):
    """Turn an uploaded model into a place."""

    kind: Literal["model"]
    up_axis: Literal["y", "z"] = "y"
    reference_points: Annotated[list[ReferencePoint], Field(min_length=3, max_length=50)]
    boundary: Ring | None = None
    credit: Credit


class AreaTask(Strict):
    """Cut an area out of an official map."""

    kind: Literal["area"]
    source: Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]+$", max_length=60)]
    boundary: Ring


class PlainTask(Strict):
    """Only a boundary, without a 3D model."""

    kind: Literal["plain"]
    boundary: Ring
    height: geometry.Height = 0
    credit: Credit


Task = Annotated[ModelTask | AreaTask | PlainTask, Field(discriminator="kind")]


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


def import_version(
    who: Access, place_id: UUID, task: Task, upload: UploadedFile[bytes] | None = None
) -> PlaceVersion:
    """Starts an import, or returns the one that was started before with exactly the same task."""
    who.require_owner()
    _check_boundary(task.boundary)
    document: dict[str, Any] = task.model_dump(mode="json")
    if isinstance(task, ModelTask):
        document |= {"file": files.MODEL, "sha256": _check_model(upload)}
    with transaction.atomic():
        place = get(who, place_id)
        # Locked, so that two identical requests at the same moment do not both start an import.
        Place.objects.select_for_update().get(pk=place.pk)
        version, created = _same_or_new(who, place, document)
    if created:
        _start(version, task, upload)
    return version


def _check_boundary(boundary: Ring | None) -> None:
    if boundary is None:
        return
    if not geometry.is_simple(boundary):
        raise refuse("crossing_boundary", "The boundary crosses itself. Move the corners apart.", "boundary")
    if not 1 <= geometry.area(boundary) <= LARGEST_AREA_M2:
        raise refuse("area_size", "The area must be between 1 m² and 4 km².", "boundary")


def _check_model(upload: UploadedFile[bytes] | None) -> str:
    if upload is None or upload.size is None:
        raise refuse("model_missing", "Choose a model file.", "file")
    if upload.size > settings.MAX_MODEL_BYTES:
        raise refuse(
            "model_too_large", "The model is larger than 30 MB. Export it with fewer details.", "file"
        )
    digest, first = hashlib.sha256(), b""
    for chunk in upload.chunks():
        first = first or chunk[:4]
        digest.update(chunk)
    if first != b"glTF":
        raise refuse("not_glb", "This is not a GLB file. Export the model as “glTF binary (.glb)”.", "file")
    return digest.hexdigest()


def _same_or_new(who: Access, place: Place, task: dict[str, Any]) -> tuple[PlaceVersion, bool]:
    fingerprint = hashlib.sha256(json.dumps(task, sort_keys=True).encode()).hexdigest()
    same = PlaceVersion.objects.filter(
        place=place, fingerprint=fingerprint, state__in=[State.WORKING, State.READY]
    ).first()
    if same:
        return same, False
    last = PlaceVersion.objects.filter(place=place).aggregate(last=Max("number"))["last"] or 0
    version = PlaceVersion.objects.create(
        place=place, number=last + 1, task=task, fingerprint=fingerprint, created_by_id=who.person.id
    )
    projects.record(who, "place.import_started", place.name, {"version": version.number})
    return version, True


def _start(version: PlaceVersion, task: Task, upload: UploadedFile[bytes] | None) -> None:
    if isinstance(task, PlainTask):
        manifest = _plain_manifest(task)
        files.write_json(files.finished(version.pk) / "place.json", manifest)
        _finish(version, State.READY, manifest=manifest)
        return
    if upload is not None:
        files.keep_original(version.pk, upload)
    files.hand_over(version.pk, {"format": 1, "id": str(version.pk), "task": version.task})


def _plain_manifest(task: PlainTask) -> dict[str, Any]:
    east, north = [e for e, _ in task.boundary], [n for _, n in task.boundary]
    low, high = (min(east), min(north)), (max(east), max(north))

    def position(point: geometry.Point) -> dict[str, float]:
        return {"e": point[0], "n": point[1], "h": task.height}

    return {
        "format": 1,
        "origin": position(low),
        "boundary": [list(corner) for corner in task.boundary],
        "extent": {"min": position(low), "max": position(high)},
        "tileset": None,
        "credits": [{"text": task.credit}],
        "start_view": {
            "target": position(((low[0] + high[0]) / 2, (low[1] + high[1]) / 2)),
            "distance": max(high[0] - low[0], high[1] - low[1]) * 1.3,
            "bearing": 0,
        },
        "floors": [],
        "size": {"first_view_bytes": 0, "total_bytes": 0},
    }


def collect_results() -> int:
    """Takes over what the worker has finished, and gives up on jobs that never end."""
    working = PlaceVersion.objects.filter(state=State.WORKING)
    return sum(_collect(version) for version in working)


def _collect(version: PlaceVersion) -> bool:
    text = files.read_result(version.pk)
    if text is None:
        if version.created_at > timezone.now() - PATIENCE:
            return False
        return _fail(version, "timed_out", "The import took too long and was stopped. Please try again.")
    result = _read_result(version, text)
    if result is None:
        return _fail(version, "bad_result", "Something went wrong on our side. Please try again.")
    if result["outcome"] == "finished":
        return _take_over(version, result["report"])
    state = State.REFUSED if result["outcome"] == "refused" else State.FAILED
    return _finish(version, state, problems=result["problems"], report=result["report"])


def _read_result(version: PlaceVersion, text: str) -> dict[str, Any] | None:
    try:
        result = json.loads(text)
    except ValueError:
        return None
    broken = contracts.broken_rules("job-result", result)
    if broken or result["job"] != str(version.pk):
        log.error("Import %s returned a result that breaks the contract: %s", version.pk, broken)
        return None
    return dict(result)


def _take_over(version: PlaceVersion, report: dict[str, Any]) -> bool:
    manifest = files.read_manifest(version.pk)
    broken = contracts.broken_rules("place", manifest)
    if broken or files.has_links(version.pk):
        log.error("Import %s returned a place that breaks the contract: %s", version.pk, broken)
        return _fail(version, "bad_place", "Something went wrong on our side. Please try again.")
    files.adopt(version.pk)
    return _finish(version, State.READY, manifest=manifest, report=report)


def _fail(version: PlaceVersion, code: str, message: str) -> bool:
    return _finish(version, State.FAILED, problems=[{"code": code, "message": message}])


def _finish(version: PlaceVersion, state: State, **values: Any) -> bool:
    # Only from “working”: collecting twice changes nothing.
    changed = PlaceVersion.objects.filter(pk=version.pk, state=State.WORKING).update(
        state=state, finished_at=timezone.now(), **values
    )
    files.clear_job(version.pk)
    version.refresh_from_db()
    return bool(changed)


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
