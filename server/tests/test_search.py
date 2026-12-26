"""Searching the answers in the studio."""

from typing import Any

import pytest
from django.test import Client

from tests.world import Visit, World, fixed
from wellspace.surveys.models import Survey

ALL = fixed("mood", "why", "influence", "note")


def written(value: str) -> dict[str, Any]:
    return {"state": "answered", "value": value}


def chosen(*options: str, other: str | None = None) -> dict[str, Any]:
    return {"state": "answered", "value": {"options": list(options), "other": other}}


@pytest.fixture
def answers(world: World, visitor: Client) -> dict[str, str]:
    """Three answers, by a short name."""
    world.published(**ALL)
    given: dict[str, tuple[Visit, dict[str, Any]]] = {
        "bench": (
            Visit(visitor, station="bench"),
            {"note": written("Angenehm kühl"), "why": chosen("shade")},
        ),
        "loud": (Visit(visitor), {"note": written("100% Lärm, viel_Verkehr"), "why": chosen("noise")}),
        "other": (Visit(visitor), {"note": None, "why": chosen(other="Der Brunnen ist kühl")}),
    }
    for visit, changes in given.values():
        assert visit.submit(**changes).status_code == 200
    return {str(visit.last): name for name, (visit, _) in given.items()}


@pytest.mark.parametrize(
    ("words", "found"),
    [
        ("", {"bench", "loud", "other"}),
        ("KÜHL", {"bench", "other"}),
        ("kühl angenehm", {"bench"}),
        ("kühl verkehr", set()),
        # What was chosen, by its label in any language.
        ("schatten", {"bench"}),
        ("shade", {"bench"}),
        ("Lärm", {"loud"}),
        # Stored names nobody sees on the screen are not found.
        ("options", set()),
        # The name of the station.
        ("Bank", {"bench"}),
        # Signs with a meaning for the database are ordinary signs here.
        ("100%", {"loud"}),
        ("l_V", {"loud"}),
        ("%", {"loud"}),
        ("'; DROP TABLE answers_answer; --", set()),
    ],
)
def test_answers_are_found_by_their_words(
    world: World, answers: dict[str, str], words: str, found: set[str]
) -> None:
    survey = Survey.objects.get()
    url = world.url(f"/surveys/{survey.pk}/submissions")
    reply = world.client(world.owner).get(url, {"search": words}).json()
    assert {answers[item["id"]] for item in reply["items"]} == found
    assert reply["total"] == len(found)


def test_the_reason_for_setting_aside_is_found_on_its_shelf(world: World, answers: dict[str, str]) -> None:
    survey = Survey.objects.get()
    url = world.url(f"/surveys/{survey.pk}/submissions")
    client = world.client(world.owner)
    first = next(iter(answers))
    body = {"submissions": [first], "reason": "Test vom Team"}
    client.post(f"{url}/set-aside", body, content_type="application/json")
    reply = client.get(url, {"search": "team", "shelf": "set_aside"}).json()
    assert [item["id"] for item in reply["items"]] == [first]
    assert client.get(url, {"search": "team", "shelf": "approved"}).json()["total"] == 0
