"""A labelled scale from the question to the download, with a real database."""

from typing import Any

import pytest
from django.test import Client
from pydantic import JsonValue

from tests.test_f_download import unpack
from tests.world import Visit, World, codes, document, fixed
from wellspace.common.errors import Problem
from wellspace.questiontypes.contract import InvalidAnswerError
from wellspace.questiontypes.steps import StepsQuestion

HEAT: dict[str, Any] = {
    "key": "heat",
    "type": "steps",
    "label": {"de": "Wie warm ist es?", "en": "How warm is it?"},
    "options": [
        {"key": "cool", "label": {"de": "kühl", "en": "cool"}},
        {"key": "hot", "label": {"de": "heiss", "en": "hot"}},
    ],
    "unsure": {"de": "Weiss nicht", "en": "Don't know"},
}


def step(name: str | None) -> dict[str, Any]:
    return {"state": "answered", "value": {"step": name}}


@pytest.mark.promise("Q3", "Q7", "Q8")
def test_a_labelled_scale_is_answered_found_and_downloaded(world: World, visitor: Client) -> None:
    questions = [*document()["questions"], HEAT]
    survey = world.published(questions=questions, marker_question="heat", **fixed("heat")).survey

    assert codes(Visit(visitor).submit(heat=step("warm"))) == {"invalid_answer"}
    assert Visit(visitor).submit(heat=step("hot")).status_code == 200
    assert Visit(visitor).submit(heat=step(None)).status_code == 200

    def found(word: str) -> list[Any]:
        reply = world.client(world.owner).get(world.url(f"/surveys/{survey}/submissions"), {"search": word})
        return [answer["value"] for item in reply.json()["items"] for answer in item["answers"]]

    assert found("heiss") == [{"step": "hot"}]
    assert found("weiss") == [{"step": None}]
    assert found("kühl") == []

    first, second = unpack(world, survey)["submissions"]
    assert (first["answer__heat"], first["answer__heat__number"]) == ("hot", "2")
    assert (second["answer__heat"], second["answer__heat__number"]) == ("unsure", "")


def scale(*steps: str) -> StepsQuestion:
    options = [{"key": key, "label": {"de": key}} for key in steps]
    return StepsQuestion.model_validate(
        {"key": "heat", "type": "steps", "label": {"de": "Wärme"}, "options": options}
    )


@pytest.mark.promise("Q1")
@pytest.mark.parametrize(
    ("value", "why"), [("hot", "heat: not a step"), ({"step": None}, "heat: “don't know” is not offered")]
)
def test_a_refused_step_says_which_question_and_why(value: JsonValue, why: str) -> None:
    with pytest.raises(InvalidAnswerError, match=why):
        scale("cool", "hot").check(value)


@pytest.mark.promise("Q4")
def test_a_single_step_is_reported_at_the_options() -> None:
    problem = Problem("too_few_options", "Offer at least two options.", "options")
    assert list(scale("hot").problems()) == [problem]
