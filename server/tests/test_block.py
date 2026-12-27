"""Several statements on one scale, from the question to the download, with a real database."""

import re
from typing import Any

import pytest
from django.test import Client
from pydantic import JsonValue

from tests.test_f_download import unpack
from tests.world import Visit, World, codes, document
from wellspace.common.errors import Problem
from wellspace.questiontypes.block import BlockQuestion
from wellspace.questiontypes.contract import InvalidAnswerError

SOUND: dict[str, Any] = {
    "key": "sound",
    "type": "block",
    "label": {"de": "Wie klingt es hier?", "en": "What does it sound like here?"},
    "options": [
        {"key": "no", "label": {"de": "gar nicht", "en": "not at all"}},
        {"key": "yes", "label": {"de": "völlig", "en": "completely"}},
    ],
    "statements": [
        {"key": "calm", "label": {"de": "ruhig", "en": "calm"}},
        {"key": "loud", "label": {"de": "laut", "en": "loud"}},
    ],
    "random": True,
}


def given(**steps: str) -> dict[str, Any]:
    return {"state": "answered", "value": {"steps": steps, "order": ["loud", "calm"]}}


def ask(world: World, *, required: bool) -> Any:
    slot = {"kind": "fixed", "question": "sound", "required": required}
    questionnaires = [{"key": "main", "slots": [slot]}]
    questions = [*document()["questions"], SOUND]
    return world.published(questions=questions, questionnaires=questionnaires, marker_question=None).survey


@pytest.mark.promise("Q3", "Q7")
def test_statements_are_answered_found_and_downloaded(world: World, visitor: Client) -> None:
    survey = ask(world, required=False)
    assert Visit(visitor).submit(sound=given(calm="no", loud="yes")).status_code == 200
    assert Visit(visitor).submit(sound=given(calm="no")).status_code == 200

    def found(word: str) -> int:
        reply = world.client(world.owner).get(world.url(f"/surveys/{survey}/submissions"), {"search": word})
        return len(reply.json()["items"])

    assert [found(word) for word in ("völlig", "gar nicht", "laut")] == [1, 2, 0]

    files = unpack(world, survey)
    first, second = files["submissions"]
    assert (first["answer__sound__loud"], first["answer__sound__loud__number"]) == ("yes", "2")
    assert (second["answer__sound__calm"], second["answer__sound__loud"]) == ("no", "")
    assert second["answer__sound__shown_order"] == "loud|calm"
    wording = {(row["item"], row["part"], row["language"]): row["text"] for row in files["codebook"]}
    assert wording["question sound", "statement calm", "de"] == "ruhig"


@pytest.mark.promise("A10")
def test_a_required_question_needs_an_answer_to_every_statement(world: World, visitor: Client) -> None:
    ask(world, required=True)
    refused = Visit(visitor).submit(sound=given(calm="no"))
    assert codes(refused) == {"invalid_answer"}
    assert "sound: every part needs an answer" in refused.content.decode()
    assert Visit(visitor).submit(sound=given(calm="no", loud="no")).status_code == 200


def block(**changes: Any) -> BlockQuestion:
    return BlockQuestion.model_validate({**SOUND, **changes})


@pytest.mark.promise("Q1")
@pytest.mark.parametrize(
    ("value", "why"),
    [
        ("no", "sound: not an answer to statements"),
        ({"steps": {}}, "sound: no statement, or an unknown one"),
        ({"steps": {"calm": "no"}}, "sound: the order belongs to a question in random order"),
        (
            {"steps": {"calm": "no"}, "order": ["calm", "calm"]},
            "sound: the order has to name everything shown once",
        ),
    ],
)
def test_a_refused_answer_says_which_question_and_why(value: JsonValue, why: str) -> None:
    with pytest.raises(InvalidAnswerError, match=re.escape(why)):
        block().check(value)


@pytest.mark.promise("Q1")
def test_answers_are_stored_in_the_order_of_the_question() -> None:
    stored: Any = block().check({"steps": {"loud": "no", "calm": "yes"}, "order": ["loud", "calm"]})
    assert list(stored["steps"]) == ["calm", "loud"]
    assert stored["order"] == ["loud", "calm"]


@pytest.mark.promise("Q4")
def test_what_is_missing_is_reported_at_the_statements() -> None:
    none = Problem("no_statements", "Add at least one statement.", "statements")
    twice = Problem("duplicate_statement", "Two statements have the same key.", "statements")
    assert list(block(statements=[]).problems()) == [none]
    assert list(block(statements=[SOUND["statements"][0]] * 2).problems()) == [twice]
