"""Asking for some of the answers: by station, by day and by shelf."""

from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

import pytest

from tests.test_answers import BENCH, FIRST, sent
from tests.world import World
from wellspace.answers import contract as answers
from wellspace.answers.contract import Wanted

NIGHT = {
    # Half past eleven in the evening and half past midnight in Switzerland, where it is summer.
    "before": datetime(2027, 7, 1, 21, 30, tzinfo=UTC),
    "after": datetime(2027, 7, 1, 22, 30, tzinfo=UTC),
    "later": datetime(2027, 7, 2, 21, 59, 59, tzinfo=UTC),
}


@pytest.fixture
def three(world: World, monkeypatch: pytest.MonkeyPatch) -> dict[UUID, str]:
    """One answer at each of these moments, the last one at the bench."""
    world.published(stations=[BENCH])
    given = {}
    for name, moment in NIGHT.items():
        monkeypatch.setattr("django.utils.timezone.now", lambda moment=moment: moment)
        given[sent(station="bench" if name == "later" else None)] = name
    return given


def ask(world: World, three: dict[UUID, str], **wanted: Any) -> list[str]:
    [survey] = answers.counts(world.access)
    entries, shelves = answers.page(world.access, survey, Wanted(**wanted), FIRST)
    assert shelves[wanted.get("shelf", "all")] == len(entries)
    return [three[entry.id] for entry in entries]


@pytest.mark.promise("N13")
@pytest.mark.parametrize(
    ("wanted", "found"),
    [
        ({}, ["later", "after", "before"]),
        ({"oldest_first": True}, ["before", "after", "later"]),
        ({"station": "bench"}, ["later"]),
        ({"station": ""}, ["after", "before"]),
        ({"first_day": date(2027, 7, 2)}, ["later", "after"]),
        ({"last_day": date(2027, 7, 1)}, ["before"]),
        ({"first_day": date(2027, 7, 2), "last_day": date(2027, 7, 2), "station": ""}, ["after"]),
        ({"first_day": date(2027, 7, 3)}, []),
        ({"last_day": date(2027, 7, 2)}, ["later", "after", "before"]),
    ],
)
def test_answers_are_found_by_station_and_swiss_day(
    world: World, three: dict[UUID, str], wanted: dict[str, Any], found: list[str]
) -> None:
    assert ask(world, three, **wanted) == found


@pytest.mark.promise("N13")
def test_every_shelf_says_how_many_of_these_are_on_it(world: World, three: dict[UUID, str]) -> None:
    [survey] = answers.counts(world.access)
    number = {name: number for number, name in three.items()}
    answers.decide(world.access, survey, [number["before"], number["after"]], "approved")
    answers.decide(world.access, survey, [number["later"]], "rejected")
    # What is set aside is on that shelf only, whatever was decided. A note taken back does not count.
    for _ in range(2):
        answers.set_aside(world.access, survey, [number["before"]], "Test")
        answers.take_back(world.access, survey, [number["before"]])
    answers.set_aside(world.access, survey, [number["before"]], "Test")

    def shelves(**wanted: Any) -> dict[answers.Shelf, int]:
        return answers.page(world.access, survey, Wanted(**wanted), FIRST)[1]

    whole = {"all": 3, "waiting": 0, "approved": 1, "rejected": 1, "set_aside": 1}
    assert shelves() == whole
    # Whichever shelf somebody looks at.
    assert shelves(shelf="rejected") == whole
    assert shelves(station="") == {**whole, "all": 2, "rejected": 0}
    assert ask(world, three, shelf="approved") == ["after"]
    assert ask(world, three, shelf="set_aside") == ["before"]


@pytest.mark.promise("N13")
def test_the_studio_asks_by_station_and_day(world: World, three: dict[UUID, str]) -> None:
    [survey] = answers.counts(world.access)
    client, url = world.client(world.owner), world.url(f"/surveys/{survey}/submissions")
    days = {"first_day": "2027-07-02", "last_day": "2027-07-02"}
    reply = client.get(url, {**days, "oldest_first": "true"}).json()
    assert [three[UUID(item["id"])] for item in reply["items"]] == ["after", "later"]
    assert reply["shelves"] == {"all": 2, "waiting": 2, "approved": 0, "rejected": 0, "set_aside": 0}
    reply = client.get(url, {**days, "station": "bench", "shelf": "approved"}).json()
    assert (reply["items"], reply["total"], reply["shelves"]["waiting"]) == ([], 0, 1)
    assert client.get(url, {"first_day": "0001-01-01"}).status_code == 422
    assert client.get(url, {"last_day": "9999-12-31"}).status_code == 422


def test_a_publication_says_which_place_it_shows(world: World) -> None:
    version = world.published()
    [published] = world.client(world.owner).get(world.url(f"/surveys/{version.survey}")).json()["published"]
    assert published["place"] == f"/places/{version.place}/place.json"
