"""The name and the colours a project gives itself."""

import pytest
from django.test import Client

from tests.test_b_studio import LOOK
from tests.world import World, send
from wellspace.projects.look import contrast


def test_a_project_shows_its_own_colours_and_name(world: World) -> None:
    client = world.client(world.owner)
    world.published()
    look = {"slanted": "wohl", "field": "#0e4a3b", "on_field": "#d8f26e"}
    body = {"name": "wohlOpti", "reviewers_may_download": True, "look": look}
    assert send(client, "PUT", world.url(), body).json()["look"] == look
    assert Client().get("/api/survey/hitze").json()["project"] == {"name": "wohlOpti", **look}


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"field": "#ffd21f", "on_field": "#ffffff"}, "too_little_contrast"),
        ({"slanted": "Opti"}, "not_the_beginning"),
        ({"slanted": "wohlOpti"}, "not_the_beginning"),
        ({"field": "red"}, "invalid"),
    ],
)
def test_a_look_that_cannot_be_read_is_refused(world: World, change: dict[str, str], code: str) -> None:
    body = {"name": "wohlOpti", "reviewers_may_download": True, "look": LOOK | change}
    reply = send(world.client(world.owner), "PUT", world.url(), body)
    assert reply.status_code == 422
    assert [problem["code"] for problem in reply.json()["problems"]] == [code]


def test_contrast_is_measured_by_the_international_rules() -> None:
    assert contrast("#ffffff", "#000000") == pytest.approx(21)
    assert contrast("#777777", "#ffffff") == pytest.approx(4.48, abs=0.01)
