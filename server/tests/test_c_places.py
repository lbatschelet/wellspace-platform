"""Contracts C and D as far as the application keeps them. The worker proves the rest in its own tests."""

import io
import json
import shutil
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from django.db import IntegrityError, transaction
from django.test import Client
from django.utils import timezone
from pytest_django.fixtures import Settings

from tests.world import BOUNDARY, INSIDE, Visit, World, document, fetch, send
from wellspace.answers.models import Submission
from wellspace.common import contracts
from wellspace.common.errors import RefusedError
from wellspace.places import files, imports, services
from wellspace.places.models import PlaceVersion
from wellspace.places.tasks import ModelTask
from wellspace.surveys import services as surveys
from wellspace.surveys.document import SurveyDocument

GLB = b"glTF" + b"\x02\x00\x00\x00" * 4
POINT = {"model": [0, 0, 0], "position": INSIDE}
MODEL_TASK = {"kind": "model", "credit": "© Büro Beispiel", "reference_points": [POINT] * 3}
AREA_TASK = {"kind": "area", "source": "swisstopo", "boundary": BOUNDARY}
PLACE = {
    "format": 1,
    "origin": INSIDE,
    "boundary": BOUNDARY,
    "extent": {"min": INSIDE, "max": INSIDE},
    "tileset": "tileset.json",
    "credits": [{"text": "© swisstopo", "data_date": "2025-06-01"}],
    "start_view": {"target": INSIDE, "distance": 100, "bearing": 0},
    "floors": [],
    "size": {"first_view_bytes": 10, "total_bytes": 20},
}


def codes(reply: Any) -> set[str]:
    return {problem["code"] for problem in reply.json()["problems"]}


def upload(client: Client, world: World, place: UUID, content: bytes = GLB, task: Any = MODEL_TASK) -> Any:
    file = io.BytesIO(content)
    file.name = "Haus.glb"
    return client.post(world.url(f"/places/{place}/models"), {"task": json.dumps(task), "file": file})


@pytest.fixture
def client(world: World) -> Client:
    return world.client(world.owner)


@pytest.fixture
def place(world: World) -> UUID:
    return services.create(world.access, "Haus").pk


def start_area(client: Client, world: World, place: UUID) -> PlaceVersion:
    reply = send(client, "POST", world.url(f"/places/{place}/imports"), {"task": AREA_TASK})
    assert reply.status_code == 202, reply.content
    return PlaceVersion.objects.get(pk=reply.json()["id"])


def finish(version: PlaceVersion, manifest: Any = PLACE, outcome: str = "finished", **changes: Any) -> None:
    """Does what the worker does."""
    output = files.job(version.pk) / "output"
    output.mkdir(parents=True)
    (output / "place.json").write_text(json.dumps(manifest))
    (output / "tileset.json").write_text("{}")
    report(version, outcome, **changes)


def report(version: PlaceVersion, outcome: str, **changes: Any) -> None:
    result = {
        "format": 1,
        "job": str(version.pk),
        "outcome": outcome,
        "problems": [],
        "report": {"triangles": 12},
    }
    files.write_json(files.job(version.pk) / "result.json", {**result, **changes})


def collected(version: PlaceVersion) -> PlaceVersion:
    assert imports.collect_results() == 1
    version.refresh_from_db()
    return version


@pytest.mark.promise("C7")
def test_a_job_follows_the_contract_and_names_nobody(client: Client, world: World, place: UUID) -> None:
    version = PlaceVersion.objects.get(pk=upload(client, world, place).json()["id"])
    for current in (version, start_area(client, world, place)):
        text = (files.job(current.pk) / "job.json").read_text()
        assert contracts.broken_rules("job", json.loads(text)) == []
        for private in ("Olga", "Zürich", str(world.owner.id), str(world.project.id)):
            assert private not in text


@pytest.mark.promise("C1", "C3")
@pytest.mark.parametrize("outcome", ["refused", "failed"])
def test_a_job_that_did_not_work_says_why(client: Client, world: World, place: UUID, outcome: str) -> None:
    version = start_area(client, world, place)
    problem = {"code": "too_many_triangles", "message": "Reduce the model to 2 million triangles."}
    report(version, outcome, problems=[problem])
    assert collected(version).state == outcome
    [shown] = client.get(world.url(f"/places/{place}")).json()["versions"]
    assert shown["problems"] == [problem]
    assert shown["url"] is None


@pytest.mark.promise("C1")
def test_a_job_without_a_result_ends_too(client: Client, world: World, place: UUID) -> None:
    version = start_area(client, world, place)
    assert imports.collect_results() == 0
    PlaceVersion.objects.update(created_at=timezone.now() - imports.PATIENCE - timedelta(seconds=1))
    assert collected(version).problems[0]["code"] == "timed_out"


@pytest.mark.promise("C1", "D1")
@pytest.mark.parametrize(
    ("manifest", "changes"),
    [
        ({**PLACE, "credits": []}, {}),
        ({**PLACE, "tileset": "../../secrets"}, {"job": "0b0f3c56-7e0e-4c5c-9d0e-0a5a6c0f2f11"}),
        (PLACE, {"outcome": "perhaps"}),
        (None, {}),
    ],
)
def test_results_that_break_the_contract_are_not_used(
    client: Client, world: World, place: UUID, manifest: Any, changes: dict[str, Any]
) -> None:
    version = start_area(client, world, place)
    finish(version, manifest, **changes)
    assert collected(version).state == "failed"
    assert not files.finished(version.pk).exists()


def test_a_result_that_is_no_json_or_holds_links_is_not_used(
    client: Client, world: World, place: UUID
) -> None:
    version = start_area(client, world, place)
    (files.job(version.pk) / "result.json").write_text("oops")
    assert collected(version).state == "failed"
    second = start_area(client, world, place)
    finish(second)
    (files.job(second.pk) / "output" / "secrets").symlink_to("/etc/passwd")
    assert collected(second).state == "failed"


@pytest.mark.promise("C2")
def test_the_same_job_twice_gives_one_result(client: Client, world: World, place: UUID) -> None:
    version = start_area(client, world, place)
    assert start_area(client, world, place) == version
    finish(version)
    assert collected(version).state == "ready"
    assert start_area(client, world, place) == version
    assert imports.collect_results() == 0
    first, second = (upload(client, world, place).json()["id"] for _ in range(2))
    assert first == second
    assert PlaceVersion.objects.count() == 2


@pytest.mark.promise("C3")
@pytest.mark.parametrize(
    ("content", "task", "code"),
    [
        (b"PK\x03\x04", MODEL_TASK, "not_glb"),
        (b"glTF" + bytes(2000), MODEL_TASK, "model_too_large"),
        (GLB, {**MODEL_TASK, "reference_points": [POINT] * 2}, "invalid"),
        (GLB, {**MODEL_TASK, "boundary": [BOUNDARY[i] for i in (0, 2, 1, 3)]}, "crossing_boundary"),
        (GLB, {**MODEL_TASK, "boundary": [[2.6e6, 1.2e6], [2.61e6, 1.2e6], [2.6e6, 1.21e6]]}, "area_size"),
    ],
)
def test_a_refused_upload_says_what_to_fix(
    world: World, place: UUID, settings: Settings, content: bytes, task: Any, code: str
) -> None:
    settings.MAX_MODEL_BYTES = 1000
    reply = upload(world.client(world.owner), world, place, content, task)
    assert codes(reply) == {code}
    assert not PlaceVersion.objects.exists()


@pytest.mark.promise("C4")
def test_a_place_can_be_used_only_once_complete(client: Client, world: World, place: UUID) -> None:
    version = start_area(client, world, place)
    survey = world.draft(place=str(place))
    url = world.url(f"/surveys/{survey.pk}/problems")
    assert codes(client.get(url)) == {"place_missing"}
    assert client.get(f"/places/{version.pk}/place.json").status_code == 404
    finish(version)
    assert client.get(f"/places/{version.pk}/place.json").status_code == 404
    collected(version)
    assert codes(client.get(url)) == set()
    assert fetch(client, f"/places/{version.pk}/place.json")[1] == json.loads(json.dumps(PLACE))


@pytest.mark.promise("C4")
def test_a_copy_that_was_cut_off_is_made_again(
    client: Client, world: World, place: UUID, monkeypatch: pytest.MonkeyPatch
) -> None:
    version = start_area(client, world, place)
    finish(version)

    def cut_off(_source: Path, target: Path) -> None:
        target.mkdir()
        (target / "tileset.json").write_text("{}")
        raise OSError("no space left")

    with monkeypatch.context() as patch:
        patch.setattr(shutil, "copytree", cut_off)
        with pytest.raises(OSError, match="no space left"):
            imports.collect_results()
    assert collected(version).state == "ready"
    assert fetch(client, f"/places/{version.pk}/place.json")[0] == 200


@pytest.mark.promise("C9")
def test_the_studio_shows_the_report(client: Client, world: World, place: UUID) -> None:
    version = start_area(client, world, place)
    finish(version, report={"triangles": 12, "dimensions_m": [20, 10, 9], "reference_error_m": 0.2})
    collected(version)
    [shown] = client.get(world.url(f"/places/{place}")).json()["versions"]
    assert shown["report"] == {"triangles": 12, "dimensions_m": [20, 10, 9], "reference_error_m": 0.2}


@pytest.mark.promise("C5")
def test_the_original_upload_is_kept(client: Client, world: World, place: UUID) -> None:
    version = PlaceVersion.objects.get(pk=upload(client, world, place).json()["id"])
    assert (files.job(version.pk) / "input" / "model.glb").read_bytes() == GLB
    finish(version)
    collected(version)
    assert not files.job(version.pk).exists()
    assert (files.original(version.pk) / "model.glb").read_bytes() == GLB


@pytest.mark.promise("D1", "D7")
def test_a_plain_place_has_the_same_form_as_any_other(world: World) -> None:
    manifest = services.get(world.access, world.place()).versions.get().manifest
    assert contracts.broken_rules("place", manifest) == []
    assert manifest
    assert manifest["credits"] == [{"text": "Test"}]


@pytest.mark.promise("D5")
def test_a_finished_version_never_changes(world: World) -> None:
    world.place()
    with pytest.raises(IntegrityError), transaction.atomic():
        PlaceVersion.objects.update(manifest={})


@pytest.mark.promise("D6")
def test_a_new_version_of_a_place_leaves_answers_where_they_are(world: World, visitor: Client) -> None:
    first = world.published()
    Visit(visitor).submit()
    place = first.document["place"]
    bigger = [*BOUNDARY[:2], (2_681_400.0, 1_249_400.0), BOUNDARY[3]]
    world.new_place_version(place, bigger)
    # Participants see the new place only once the survey is published again.
    seen = visitor.get("/api/survey/hitze").json()["place"]
    assert str(first.place_version_id) in seen
    draft = SurveyDocument.model_validate(document(place=place, title={"de": "Neu", "en": "New"}))
    survey = surveys.save_draft(world.access, first.survey_id, 1, draft)
    surveys.publish(world.access, survey.pk, survey.revision)
    assert visitor.get("/api/survey/hitze").json()["place"] != seen
    row = Submission.objects.get()
    assert (row.e, row.n, row.h) == (INSIDE["e"], INSIDE["n"], INSIDE["h"])
    assert row.visit.survey_version.place_version.number == 1


@pytest.mark.promise("D8")
def test_unpublished_places_are_for_members(world: World, visitor: Client) -> None:
    survey = world.draft()
    version = PlaceVersion.objects.get()
    url = f"/places/{version.pk}/place.json"
    stranger = world.client(world.person("Stranger"))
    member = world.client(world.member("Rita", "reviewer"))
    assert [fetch(c, url)[0] for c in (visitor, stranger, member)] == [404, 404, 200]
    assert "private" in fetch(member, url)[2]
    surveys.publish(world.access, survey.pk, 1)
    status, _, caching = fetch(visitor, url)
    assert status == 200
    assert "public" in caching
    assert "immutable" in caching


@pytest.mark.parametrize("name", ["../../secret", "a/../../../secret", ".hidden", "nothing.json"])
def test_only_files_of_the_place_can_be_read(world: World, own_folder: Path, name: str) -> None:
    world.place()
    (own_folder / "data" / "secret").write_text("secret")
    version = PlaceVersion.objects.get()
    assert world.client(world.owner).get(f"/places/{version.pk}/{name}").status_code == 404


def test_places_can_be_renamed_and_retired(client: Client, world: World, place: UUID) -> None:
    reply = send(client, "PUT", world.url(f"/places/{place}"), {"name": "Neu", "retired": True})
    assert (reply.json()["name"], reply.json()["retired"]) == ("Neu", True)


@pytest.mark.promise("C3")
def test_a_model_without_a_file_is_refused(world: World, place: UUID) -> None:
    task = ModelTask.model_validate(MODEL_TASK)
    with pytest.raises(RefusedError, match="Choose a model file"):
        imports.import_version(world.access, place, task)
