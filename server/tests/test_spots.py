"""Pointing at spots, from the question to the download, with a real database."""

import re
from typing import Any
from uuid import UUID

import pytest
from django.test import Client
from pydantic import JsonValue

from tests.questions import BARE_SPOTS, SPOTS, make
from tests.test_f_download import unpack
from tests.world import INSIDE, OUTSIDE, Visit, World, codes, document, fixed
from wellspace.common.geometry import Position
from wellspace.questiontypes.contract import BaseQuestion, InvalidAnswerError, Written
from wellspace.questiontypes.spots import SpotsQuestion

HOTTEST: dict[str, Any] = {
    "key": "hottest",
    "type": "spots",
    "label": {"de": "Wo ist es am heissesten?", "en": "Where is it hottest?"},
}
CORNER = {"e": 2_681_201.5, "n": 1_249_201.0, "h": 400.0}
HERE: dict[str, JsonValue] = {**INSIDE, "reason": "Asphalt"}
THERE: dict[str, JsonValue] = {**CORNER, "reason": None}


def given(*spots: dict[str, Any]) -> dict[str, Any]:
    return {"state": "answered", "value": list(spots)}


def _published(world: World) -> UUID:
    questions = [*document()["questions"], HOTTEST]
    return world.published(questions=questions, marker_question=None, **fixed("hottest")).survey


@pytest.mark.promise("A10", "Q3", "Q7")
def test_spots_are_answered_found_and_downloaded(world: World, visitor: Client) -> None:
    survey = _published(world)
    assert Visit(visitor).submit(hottest=given(CORNER, HERE)).status_code == 200

    def found(word: str) -> int:
        reply = world.client(world.owner).get(world.url(f"/surveys/{survey}/submissions"), {"search": word})
        return len(reply.json()["items"])

    assert [found(word) for word in ("asphalt", "2681201")] == [1, 0]

    (row,) = unpack(world, survey)["submissions"]
    assert row["answer__hottest"] == "2"
    assert [row[f"answer__hottest__1_{part}"] for part in ("lv95_e", "lv95_n", "ln02_h", "reason")] == [
        "2681201.5",
        "1249201",
        "400",
        "",
    ]
    assert row["answer__hottest__2_reason"] == "Asphalt"
    assert row["answer__hottest__3_lv95_e"] == ""


@pytest.mark.promise("A11")
def test_every_spot_lies_in_the_area_of_the_survey(world: World, visitor: Client) -> None:
    _published(world)
    visit = Visit(visitor)
    refused = visit.submit(hottest=given(HERE, OUTSIDE))
    assert codes(refused) == {"outside"}
    assert [problem["where"] for problem in refused.json()["problems"]] == ["answers.hottest"]
    assert codes(visit.submit(hottest=given())) == {"invalid_answer"}
    assert visit.submit(hottest={"state": "skipped"}).status_code == 200


@pytest.mark.promise("A10", "Q1", "Q2")
@pytest.mark.parametrize(
    ("question", "value", "why"),
    [
        (SPOTS, "here", "q: not a list of spots"),
        (SPOTS, [{"e": 1, "n": 1, "h": 1}], "q: not a list of spots"),
        (SPOTS, [], "q: expected 1 to 2 spots"),
        (SPOTS, [HERE, HERE, HERE], "q: expected 1 to 2 spots"),
        (SPOTS, [{**INSIDE, "reason": "x" * 21}], "q: this reason is too long or was not asked for"),
        (BARE_SPOTS, [{**INSIDE, "reason": "x"}], "q: this reason is too long or was not asked for"),
    ],
)
def test_wrong_spots_are_refused_and_say_why(question: BaseQuestion, value: JsonValue, why: str) -> None:
    with pytest.raises(InvalidAnswerError, match=re.escape(why)):
        question.check(value)


@pytest.mark.promise("Q1", "Q3")
@pytest.mark.parametrize(
    ("question", "value", "stored", "cells"),
    [
        (
            SPOTS,
            [{**INSIDE, "reason": f" {'x' * 20}\x00 "}],
            [{**INSIDE, "reason": "x" * 20}],
            [1, 2_681_250.0, 1_249_250.0, 402.5, "x" * 20, None, None, None, None],
        ),
        (
            SPOTS,
            [{**CORNER, "reason": "  "}, HERE],
            [THERE, HERE],
            [2, 2_681_201.5, 1_249_201.0, 400.0, None, 2_681_250.0, 1_249_250.0, 402.5, "Asphalt"],
        ),
        (BARE_SPOTS, [CORNER], [THERE], [1, 2_681_201.5, 1_249_201.0, 400.0]),
    ],
)
def test_spots_are_stored_in_a_stable_form(
    question: BaseQuestion, value: JsonValue, stored: JsonValue, cells: list[object]
) -> None:
    assert question.check(value) == stored
    assert question.check(stored) == stored
    assert question.cells(stored) == cells
    assert len(question.columns()) == len(cells)


def test_only_this_type_points_at_spots() -> None:
    assert [Position(e=s.e, n=s.n, h=s.h) for s in SPOTS.spots([HERE, THERE])] == [
        Position(**INSIDE),
        Position(**CORNER),
    ]
    assert make(type="text").spots("here") == []


@pytest.mark.promise("Q3")
def test_every_spot_has_its_own_columns() -> None:
    assert SPOTS.columns() == [
        "",
        *("1_lv95_e", "1_lv95_n", "1_ln02_h", "1_reason"),
        *("2_lv95_e", "2_lv95_n", "2_ln02_h", "2_reason"),
    ]
    assert BARE_SPOTS.columns() == ["", "1_lv95_e", "1_lv95_n", "1_ln02_h"]


@pytest.mark.promise("Q6")
def test_the_codebook_explains_the_columns() -> None:
    where = {
        "": "how many spots were pointed at",
        "lv95_e, lv95_n, ln02_h": "where each lies in Swiss coordinates, in the order they were given",
    }
    assert SPOTS.meaning() == {**where, "most": 2, "reason": "why this spot, in the person's own words"}
    assert BARE_SPOTS.meaning() == {**where, "most": 1}


@pytest.mark.promise("Q5", "Q7")
def test_people_read_the_question_and_are_found_by_their_reasons() -> None:
    assert [place for place, _ in SPOTS.texts()] == ["label"]
    assert list(SPOTS.search("asphalt")) == [Written((str(n), "reason")) for n in range(10)]


def test_three_spots_with_a_reason_are_asked_for_unless_told_otherwise() -> None:
    question = SpotsQuestion.model_validate(HOTTEST)
    assert (question.most, question.reasons, question.max_length) == (3, True, 500)
