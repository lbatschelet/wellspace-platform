"""Floors of a building: named in the survey, chosen by participants, kept with every answer."""

import csv
import io
import zipfile
from typing import Any
from uuid import UUID

import pytest
from django.db import DatabaseError, transaction
from django.test import Client

from tests.world import INSIDE, Visit, World, codes, fixed
from wellspace.answers import contract as answers
from wellspace.answers.models import Submission
from wellspace.export.contract import download

GROUND = {
    "key": "ground",
    "name": {"de": "Erdgeschoss", "en": "Ground floor"},
    "lowest": 402,
    "highest": 404.5,
}
UPPER = {"key": "upper", "name": {"de": "1. Stock", "en": "First floor"}, "lowest": 405, "highest": 407.5}
FLOORS = [GROUND, UPPER]


def kept() -> list[str]:
    return list(Submission.objects.order_by("created_at").values_list("floor", flat=True))


@pytest.mark.promise("N15")
def test_an_answer_keeps_its_floor(world: World, visitor: Client) -> None:
    everything = {"shown": True, "approval": False}
    version = world.published(**fixed("mood"), floors=FLOORS, others_answers=everything)
    survey = visitor.get("/api/survey/hitze").json()
    assert survey["floors"] == FLOORS
    visit = Visit(visitor)
    assert visit.submit(floor="upper").status_code == 200
    assert kept() == ["upper"]
    [found] = answers.submissions(world.access, version.survey)
    assert found.floor == "upper"
    [seen] = visitor.get("/api/survey/hitze/answers").json()
    assert (seen["position"], seen["floor"], seen["answers"]) == (INSIDE, "upper", {"mood": 80})
    url = world.url(f"/surveys/{version.survey}/submissions")
    [listed] = world.client(world.owner).get(url).json()["items"]
    assert listed["floor"] == "upper"


@pytest.mark.promise("N15")
@pytest.mark.parametrize("floor", ["", "attic"])
def test_with_floors_one_of_them_has_to_be_chosen(world: World, visitor: Client, floor: str) -> None:
    world.published(**fixed("mood"), floors=FLOORS)
    reply = Visit(visitor).submit(floor=floor)
    assert (reply.status_code, codes(reply)) == (422, {"unknown_floor"})
    assert [problem["where"] for problem in reply.json()["problems"]] == ["floor"]
    assert kept() == []


@pytest.mark.promise("N15")
def test_without_floors_there_is_none_to_choose(world: World, visitor: Client) -> None:
    world.published(**fixed("mood"))
    visit = Visit(visitor)
    assert codes(visit.submit(floor="ground")) == {"unknown_floor"}
    # Also from an app that does not know about floors.
    assert visit.submit().status_code == 200
    assert kept() == [""]


@pytest.mark.promise("N15")
def test_nobody_changes_the_floor_and_taking_back_forgets_it(world: World, visitor: Client) -> None:
    world.published(**fixed("mood"), floors=FLOORS)
    visit = Visit(visitor)
    visit.submit(floor="upper")
    with pytest.raises(DatabaseError, match="never change"), transaction.atomic():
        Submission.objects.update(floor="ground")
    answers.withdraw("hitze", visit.last, UUID(visit.data["id"]))
    assert kept() == [""]


@pytest.mark.promise("N15")
def test_the_download_names_the_floor_and_the_codebook_explains_it(world: World, visitor: Client) -> None:
    survey = world.published(**fixed("mood"), floors=FLOORS).survey
    Visit(visitor).submit(floor="upper")
    files = _tables(b"".join(download(world.access, survey).content))
    assert [row["floor_key"] for row in files["submissions"]] == ["upper"]
    assert [row["floor_key"] for row in files["answers"]] == ["upper"]
    explained = [
        (row["part"], row["language"], row["text"])
        for row in files["codebook"]
        if row["item"] == "floor upper"
    ]
    assert explained == [
        ("name", "de", "1. Stock"),
        ("name", "en", "First floor"),
        ("ln02_h", "", "405.0 to 407.5"),
    ]


def _tables(content: bytes) -> dict[str, list[dict[str, str]]]:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        return {
            name.rsplit("-", 1)[1].removesuffix(".csv"): list(
                csv.DictReader(io.StringIO(archive.read(name).decode("utf-8-sig")))
            )
            for name in archive.namelist()
        }


@pytest.mark.promise("S14")
def test_floors_need_a_name_and_a_height(world: World) -> None:
    flat = {**GROUND, "highest": 402}
    unnamed = {**UPPER, "name": {"de": "1. Stock"}}
    survey = world.draft(floors=[flat, unnamed])
    reply = _publish(world, survey.id)
    assert reply.status_code == 422
    assert {(problem["code"], problem["where"]) for problem in reply.json()["problems"]} == {
        ("floor_heights", "floors.ground"),
        ("text_missing", "floors.upper.name.en"),
    }


@pytest.mark.promise("S14")
def test_two_floors_never_share_a_key(world: World) -> None:
    with pytest.raises(ValueError, match="floors: every key may be used only once"):
        world.draft(floors=[GROUND, {**UPPER, "key": "ground"}])


def _publish(world: World, survey: UUID) -> Any:
    client = world.client(world.owner)
    return client.post(
        world.url(f"/surveys/{survey}/publish"), {"revision": 1}, content_type="application/json"
    )
