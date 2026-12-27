"""Contract L: what the places promise the rest of the server. See contracts/modules.yaml.

How the worker and the finished files behave stands in test_c_places.py.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
from pathlib import Path
from threading import Barrier
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.core.files.uploadedfile import UploadedFile
from django.db import connection
from django.utils import timezone
from pytest_django import DjangoAssertNumQueries

from tests.world import BOUNDARY, INSIDE, World
from wellspace.common.database import erasing
from wellspace.common.errors import NotAllowedError, NotFoundError, RefusedError
from wellspace.places import contract as places
from wellspace.places import files
from wellspace.places.models import PlaceVersion
from wellspace.projects import contract as projects
from wellspace.projects.models import Change

AREA = places.AreaTask.model_validate({"kind": "area", "source": "swisstopo", "boundary": BOUNDARY})
PLAIN = places.PlainTask.model_validate({"kind": "plain", "boundary": BOUNDARY, "credit": "Test"})
POINT = {"model": [0, 0, 0], "position": INSIDE}
MODEL = places.ModelTask.model_validate(
    {"kind": "model", "credit": "© Büro Beispiel", "reference_points": [POINT] * 3}
)
PLACE = {
    "format": 1,
    "origin": INSIDE,
    "boundary": BOUNDARY,
    "extent": {"min": INSIDE, "max": INSIDE},
    "tileset": None,
    "credits": [{"text": "© swisstopo"}],
    "start_view": {"target": INSIDE, "distance": 100, "bearing": 0},
    "size": {"first_view_bytes": 10, "total_bytes": 20},
}


def glb(content: bytes = b"glTF" + bytes(8)) -> UploadedFile[bytes]:
    return UploadedFile(BytesIO(content), "house.glb", size=len(content))


def answer(version: UUID, outcome: str = "finished", **changes: Any) -> None:
    """Does what the worker does."""
    result = {"format": 1, "job": str(version), "outcome": outcome, "problems": [], "report": {}}
    files.write_json(files.job(version) / "output" / "place.json", PLACE)
    files.write_json(files.job(version) / "result.json", result | changes)


@pytest.fixture
def place(world: World) -> UUID:
    return places.create(world.access, "Haus").id


@pytest.fixture
def second(world: World) -> projects.Access:
    """Another project of the same owner."""
    return projects.create(world.owner, "Second")


def newest(world: World, place: UUID) -> places.Version:
    return places.get(world.access, place).versions[-1]


@pytest.mark.promise("L1")
def test_a_place_belongs_to_one_project(world: World, place: UUID, second: projects.Access) -> None:
    assert places.of_project(world.access) == [places.get(world.access, place)]
    assert places.of_project(second) == []
    refused: list[Callable[[], object]] = [
        lambda: places.get(second, place),
        lambda: places.change(second, place, name="Mine", retired=False),
        lambda: places.start_import(second, place, PLAIN),
    ]
    for work in refused:
        with pytest.raises(NotFoundError):
            work()


@pytest.mark.promise("L1")
def test_reviewers_only_look_at_places(world: World, place: UUID) -> None:
    rita = projects.access(world.member("Rita", "reviewer"), world.project.id)
    changes = Change.objects.count()
    refused: list[Callable[[], object]] = [
        lambda: places.create(rita, "Mine"),
        lambda: places.change(rita, place, name="Mine", retired=True),
        lambda: places.start_import(rita, place, PLAIN),
    ]
    for work in refused:
        with pytest.raises(NotAllowedError):
            work()
    assert places.of_project(rita) == [places.Place(place, "Haus", retired=False, versions=[])]
    assert Change.objects.count() == changes


@pytest.mark.promise("L1")
def test_owners_rename_and_retire_places(world: World, place: UUID) -> None:
    changed = places.change(world.access, place, name="Neu", retired=True)
    assert (changed.name, changed.retired) == ("Neu", True)
    assert places.get(world.access, place) == changed


@pytest.mark.promise("L2")
@pytest.mark.parametrize(
    ("boundary", "code"),
    [
        ([BOUNDARY[i] for i in (0, 2, 1, 3)], "crossing_boundary"),
        ([(2_681_200.0, 1_249_200.0), (2_683_201.0, 1_249_200.0), (2_683_201.0, 1_251_200.0),
          (2_681_200.0, 1_251_200.0)], "area_size"),
        ([(2_681_200.0, 1_249_200.0), (2_681_200.9, 1_249_200.0), (2_681_200.0, 1_249_200.9)], "area_size"),
    ],
)  # fmt: skip
def test_a_boundary_that_makes_no_place_is_refused(
    world: World, place: UUID, boundary: Any, code: str
) -> None:
    for task in [task.model_copy(update={"boundary": boundary}) for task in (AREA, PLAIN, MODEL)]:
        with pytest.raises(RefusedError) as refused:
            places.start_import(world.access, place, task, glb())
        assert [problem.code for problem in refused.value.problems] == [code]
        assert refused.value.problems[0].message
    assert places.get(world.access, place).versions == []


@pytest.mark.promise("L2")
def test_a_file_that_is_no_model_is_refused(world: World, place: UUID, settings: Any) -> None:
    settings.MAX_MODEL_BYTES = 12
    for upload, code in (
        (None, "model_missing"),
        (glb(b"PK\x03\x04"), "not_glb"),
        (glb(b"glTF" + bytes(9)), "model_too_large"),
    ):
        with pytest.raises(RefusedError) as refused:
            places.start_import(world.access, place, MODEL, upload)
        assert [problem.code for problem in refused.value.problems] == [code]
    assert not (files.job(uuid4()).parent).exists()
    settings.MAX_MODEL_BYTES = 2_000_000
    with pytest.raises(RefusedError) as refused:
        places.start_import(world.access, place, MODEL, glb(b"glTF" + bytes(2_000_000)))
    [problem] = refused.value.problems
    assert (problem.where, "larger than 2 MB" in problem.message) == ("file", True)
    assert places.start_import(world.access, place, MODEL, glb()).kind == "model"


@pytest.mark.promise("L3")
def test_the_same_task_is_worked_on_once_until_it_fails(world: World, place: UUID) -> None:
    first = places.start_import(world.access, place, AREA)
    assert (first.number, first.state, first.kind) == (1, places.State.WORKING, "area")
    assert places.start_import(world.access, place, AREA) == first
    problem = {"code": "no_connection", "message": "Try again later."}
    answer(first.id, "failed", problems=[problem])
    places.collect_results()
    [failed] = places.get(world.access, place).versions
    assert (failed.state, [p.message for p in failed.problems]) == (places.State.FAILED, ["Try again later."])
    again = places.start_import(world.access, place, AREA)
    assert (again.number, again.state) == (2, places.State.WORKING)
    other_model = places.start_import(world.access, place, MODEL, glb(b"glTF other"))
    assert places.start_import(world.access, place, MODEL, glb()) != other_model


@pytest.mark.promise("L3")
def test_the_same_area_can_be_fetched_again_later(world: World, place: UUID) -> None:
    """Maps get better, and so does the import."""
    first = places.start_import(world.access, place, PLAIN)
    assert first.state == places.State.READY
    with erasing():
        PlaceVersion.objects.update(created_at=timezone.now() - timedelta(minutes=29))
    assert places.start_import(world.access, place, PLAIN).id == first.id
    with erasing():
        PlaceVersion.objects.update(created_at=timezone.now() - timedelta(minutes=31))
    assert places.start_import(world.access, place, PLAIN).number == 2


@pytest.mark.promise("L3")
@pytest.mark.django_db(transaction=True)
def test_the_same_task_sent_twice_at_the_same_moment_starts_once() -> None:
    world = World()
    rounds = [places.create(world.access, f"Place {n}").id for n in range(20)]
    both = Barrier(2)

    def start() -> list[places.Version]:
        found = []
        try:
            for place in rounds:
                both.wait(timeout=10)
                found.append(places.start_import(world.access, place, AREA))
        finally:
            connection.close()
        return found

    with ThreadPoolExecutor(2) as pool:
        one, other = (work.result() for work in [pool.submit(start), pool.submit(start)])
    assert one == other
    assert PlaceVersion.objects.count() == len(rounds)


@pytest.mark.promise("L4")
def test_an_import_without_a_result_ends_after_half_an_hour(world: World, place: UUID) -> None:
    version = places.start_import(world.access, place, AREA)
    PlaceVersion.objects.update(created_at=timezone.now() - timedelta(minutes=29))
    assert places.collect_results() == 0
    PlaceVersion.objects.update(created_at=timezone.now() - timedelta(minutes=30))
    assert places.collect_results() == 1
    ended = newest(world, place)
    assert (ended.id, ended.state) == (version.id, places.State.FAILED)
    assert [problem.code for problem in ended.problems] == ["timed_out"]


@pytest.mark.promise("L4")
def test_a_broken_result_does_not_hold_up_the_others(world: World, place: UUID) -> None:
    for_another = places.start_import(world.access, place, AREA).id
    without_files = places.start_import(world.access, places.create(world.access, "Hof").id, AREA).id
    good = places.start_import(world.access, places.create(world.access, "Garten").id, AREA).id
    answer(for_another, job=str(good))
    answer(without_files)
    (files.job(without_files) / "output" / "place.json").unlink()
    answer(good, report={"triangles": 12})
    assert places.collect_results() == 3
    found = places.versions({for_another, without_files, good})
    assert found[for_another].state is found[without_files].state is places.State.FAILED
    assert (found[good].state, found[good].report) == (places.State.READY, {"triangles": 12})
    assert places.collect_results() == 0


@pytest.mark.promise("L4")
def test_a_result_taken_over_halfway_is_taken_over_again(world: World, place: UUID) -> None:
    """The program ended after the files were in place and before the database knew."""
    version = places.start_import(world.access, place, AREA)
    answer(version.id)
    files.adopt(version.id)
    assert places.collect_results() == 1
    assert newest(world, place).state is places.State.READY


@pytest.mark.promise("L5")
def test_surveys_get_the_newest_version_that_is_ready(
    world: World, place: UUID, second: projects.Access
) -> None:
    assert places.newest_ready(place, world.project.id) is None
    first = places.start_import(world.access, place, PLAIN)
    places.start_import(world.access, place, AREA)
    assert places.newest_ready(place, world.project.id) == first
    bigger = [*BOUNDARY[:2], (2_681_400.0, 1_249_400.0), BOUNDARY[3]]
    third = places.start_import(world.access, place, PLAIN.model_copy(update={"boundary": bigger}))
    assert places.newest_ready(place, world.project.id) == third
    assert places.newest_ready(place, second.project.id) is None
    assert (places.boundary(first.id), places.boundary(third.id)) == (BOUNDARY, bigger)
    assert [version.number for version in places.get(world.access, place).versions] == [1, 2, 3]


@pytest.mark.promise("L6")
def test_only_files_of_finished_versions_are_found(world: World, place: UUID, own_folder: Path) -> None:
    version = places.start_import(world.access, place, PLAIN).id
    described = json.loads(places.locate(version, "place.json").read_text())
    assert described["credits"] == [{"text": "Test"}]
    # Floors belong to the survey.
    assert "floors" not in described
    (own_folder / "data" / "secret").write_text("secret")
    (files.finished(version) / ".hidden").write_text("secret")
    (files.finished(version) / "a").mkdir()
    absolute = str(own_folder / "data" / "secret")
    for name in ("", ".", "a", "../../secret", "a/../../../secret", absolute, ".hidden", "x\0y", "no.json"):
        with pytest.raises(NotFoundError):
            places.locate(version, name)
    working = places.start_import(world.access, place, AREA).id
    answer(working)
    with pytest.raises(NotFoundError):
        places.locate(working, "place.json")


@pytest.mark.promise("L7")
def test_a_file_names_the_project_it_belongs_to(world: World, second: projects.Access) -> None:
    place = places.create(second, "Garten").id
    version = places.start_import(second, place, PLAIN).id
    assert places.unlock(version) == second.project.id
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_setting('wellspace.project')")
        assert cursor.fetchone() == (str(second.project.id),)
    with pytest.raises(NotFoundError):
        places.unlock(uuid4())


@pytest.mark.promise("L8")
@pytest.mark.django_db(transaction=True)
def test_erased_places_take_their_files_with_them() -> None:
    world = World()
    stays = places.start_import(
        projects.create(world.owner, "Second"),
        places.create(projects.of(world.owner)[0], "Garten").id,
        MODEL,
        glb(),
    )
    place = places.create(world.access, "Haus").id
    gone = [places.start_import(world.access, place, task, glb()).id for task in (MODEL, PLAIN)]

    def left(version: UUID) -> list[bool]:
        return [folder(version).exists() for folder in (files.job, files.original, files.finished)]

    def erased_halfway() -> None:
        with erasing():
            places.erase(world.project.id)
            raise OSError("the database is gone")

    with pytest.raises(OSError, match="gone"):
        erased_halfway()
    assert [left(version) for version in gone] == [[True, True, False], [False, False, True]]
    with erasing():
        places.erase(world.project.id)
    assert [left(version) for version in gone] == [[False] * 3] * 2
    assert left(stays.id) == [True, True, False]
    assert places.versions({*gone, stays.id}) == {stays.id: stays}


@pytest.mark.promise("L9")
def test_long_lists_of_places_ask_the_database_as_often_as_short_ones(
    world: World, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    ids = {places.start_import(world.access, world.place(f"Place {n}"), AREA).id for n in range(3)}
    with django_assert_num_queries(2):
        found = places.of_project(world.access)
    assert [(place.name, len(place.versions)) for place in found] == [(f"Place {n}", 2) for n in range(3)]
    with django_assert_num_queries(1):
        assert places.versions(ids).keys() == ids
