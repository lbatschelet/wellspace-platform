"""A ranking from the question to the download, with a real database."""

import re
from typing import Any

import pytest
from django.test import Client
from pydantic import JsonValue

from tests.test_f_download import unpack
from tests.world import Visit, World, codes, document, fixed
from wellspace.common.errors import Problem
from wellspace.questiontypes.contract import InvalidAnswerError
from wellspace.questiontypes.ranking import RankingQuestion

HELP: dict[str, Any] = {
    "key": "help",
    "type": "ranking",
    "label": {"de": "Was hilft am meisten?", "en": "What helps most?"},
    "options": [
        {"key": "trees", "label": {"de": "Bäume", "en": "Trees"}},
        {"key": "water", "label": {"de": "Wasser", "en": "Water"}},
        {"key": "roof", "label": {"de": "Dach", "en": "Roof"}},
    ],
    "places": 2,
}


def given(*ranking: str) -> dict[str, Any]:
    return {"state": "answered", "value": {"ranking": list(ranking)}}


@pytest.mark.promise("A10", "Q3", "Q7")
def test_a_ranking_is_answered_found_and_downloaded(world: World, visitor: Client) -> None:
    questions = [*document()["questions"], HELP]
    survey = world.published(questions=questions, marker_question=None, **fixed("help")).survey
    assert codes(Visit(visitor).submit(help=given("water"))) == {"invalid_answer"}
    assert Visit(visitor).submit(help=given("water", "trees")).status_code == 200

    def found(word: str) -> int:
        reply = world.client(world.owner).get(world.url(f"/surveys/{survey}/submissions"), {"search": word})
        return len(reply.json()["items"])

    assert [found(word) for word in ("bäume", "wasser", "dach")] == [1, 1, 0]

    (row,) = unpack(world, survey)["submissions"]
    assert row["answer__help"] == "water|trees"
    assert [row[f"answer__help__{key}"] for key in ("trees", "water", "roof")] == ["2", "1", ""]


def ranking(**changes: Any) -> RankingQuestion:
    return RankingQuestion.model_validate({**HELP, **changes})


@pytest.mark.promise("Q1")
@pytest.mark.parametrize(
    ("value", "why"),
    [("water", "help: not a ranking"), ({"ranking": ["water"]}, "help: put exactly 2 in order")],
)
def test_a_refused_ranking_says_which_question_and_why(value: JsonValue, why: str) -> None:
    with pytest.raises(InvalidAnswerError, match=re.escape(why)):
        ranking().check(value)


@pytest.mark.promise("Q4")
def test_what_is_missing_is_reported_at_the_options() -> None:
    few = Problem("too_few_options", "Offer at least two options, and one for every place.", "options")
    taken = Problem("duplicate_option", "This key is taken by the order shown.", "options")
    shown_order = {"key": "shown_order", "label": {"de": "Reihenfolge"}}
    assert list(ranking(places=4).problems()) == [few]
    assert list(ranking(options=[*HELP["options"], shown_order]).problems()) == []
    assert list(ranking(options=[*HELP["options"], shown_order], random=True).problems()) == [taken]


def test_three_places_are_given_away_unless_told_otherwise() -> None:
    settings = {key: value for key, value in HELP.items() if key != "places"}
    assert RankingQuestion.model_validate(settings).places == 3
