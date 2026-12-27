"""From a task to a finished version. The 3D worker does the work, this side hands over and takes back."""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from wellspace.common import contracts, geometry
from wellspace.places import files
from wellspace.places.models import Place, PlaceVersion, State
from wellspace.places.services import Version, as_version, row
from wellspace.places.tasks import ModelTask, PlainTask, Task, check_boundary, check_model
from wellspace.projects import contract as projects

if TYPE_CHECKING:
    from uuid import UUID

    from django.core.files.uploadedfile import UploadedFile

    from wellspace.projects.contract import Access

log = logging.getLogger(__name__)

PATIENCE = timedelta(minutes=30)
"""An import ends after that. The same task sent later asks for the map as it is by then."""


def start_import(
    who: Access, place_id: UUID, task: Task, upload: UploadedFile[bytes] | None = None
) -> Version:
    """Starts an import, or returns the one that was started a moment ago with exactly the same task."""
    who.require_owner()
    check_boundary(task.boundary)
    document: dict[str, Any] = task.model_dump(mode="json")
    if isinstance(task, ModelTask):
        document |= {"file": files.MODEL, "sha256": check_model(upload)}
    with transaction.atomic():
        place = row(who, place_id)
        # Locked, so that two identical requests at the same moment do not both start an import.
        Place.objects.select_for_update().get(pk=place.pk)
        version, created = _same_or_new(who, place, document)
    if created:
        _start(version, task, upload)
    return as_version(version)


def _same_or_new(who: Access, place: Place, task: dict[str, Any]) -> tuple[PlaceVersion, bool]:
    fingerprint = hashlib.sha256(json.dumps(task, sort_keys=True).encode()).hexdigest()
    same = PlaceVersion.objects.filter(
        place=place,
        fingerprint=fingerprint,
        state__in=[State.WORKING, State.READY],
        created_at__gt=timezone.now() - PATIENCE,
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
