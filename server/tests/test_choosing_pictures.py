"""Choosing one of a few pictures, from the question to the download, with a real database."""

import re
from typing import Any
from uuid import UUID

import pytest
from django.test import Client
from pydantic import JsonValue

from tests.questions import LABELS, MIXED_PICTURES, NAMES, NUMBER, PICTURES, TEXT, make
from tests.test_f_download import unpack
from tests.test_pictures import add, get, ready
from tests.world import Visit, World, document, fixed
from wellspace.questiontypes.contract import BaseQuestion, Holds, InvalidAnswerError


def view(*pictures: UUID) -> dict[str, Any]:
    names = [{"de": "Allee", "en": "Avenue"}, {"de": "Platz", "en": "Square"}]
    options = [
        {"key": f"view-{number}", "label": names[number], "picture": str(picture)}
        for number, picture in enumerate(pictures)
    ]
    label = {"de": "Wo wärst du lieber?", "en": "Where would you rather be?"}
    return {"key": "view", "type": "pictures", "label": label, "options": options, "random": True}


def asking(question: dict[str, Any]) -> dict[str, Any]:
    questions = [*document()["questions"], question]
    return {"questions": questions, "marker_question": None, **fixed("view")}


@pytest.mark.promise("A10", "Q3", "Q7", "S12")
def test_a_picture_is_seen_chosen_found_and_downloaded(world: World, visitor: Client) -> None:
    pictures = [ready(world), ready(world)]
    assert get(visitor, pictures[0]).status_code == 404
    survey = world.published(**asking(view(*pictures))).survey
    assert [get(visitor, number).status_code for number in pictures] == [200, 200]
    value = {"option": "view-1", "order": ["view-1", "view-0"]}
    assert Visit(visitor).submit(view={"state": "answered", "value": value}).status_code == 200

    def found(word: str) -> int:
        reply = world.client(world.owner).get(world.url(f"/surveys/{survey}/submissions"), {"search": word})
        return len(reply.json()["items"])

    assert [found(word) for word in ("platz", "allee", "view-1")] == [1, 0, 0]
    (row,) = unpack(world, survey)["submissions"]
    assert (row["answer__view"], row["answer__view__shown_order"]) == ("view-1", "view-1|view-0")


@pytest.mark.promise("S13")
def test_publishing_waits_for_the_pictures_of_questions_that_are_asked(world: World) -> None:
    client = world.client(world.owner)

    def problems(**changes: Any) -> set[tuple[str, str]]:
        survey = world.draft(key=f"survey-{len(changes)}", **changes)
        reply = client.get(world.url(f"/surveys/{survey.id}/problems"))
        return {(problem["code"], problem["where"]) for problem in reply.json()["problems"]}

    question = view(ready(world), add(world))
    assert problems(**asking(question)) == {("picture_not_ready", "questions.view")}
    # Nobody sees it, so it may stay unfinished.
    assert problems(questions=[*document()["questions"], question]) == set()


@pytest.mark.promise("A10", "Q1", "Q2")
@pytest.mark.parametrize(
    ("question", "value", "why"),
    [
        (PICTURES, "shade", "q: not the choice of a picture"),
        (PICTURES, {"option": "smell"}, "q: unknown or repeated option"),
        (PICTURES, {"option": "shade", "order": ["shade", "noise"]}, "q: the order belongs"),
        (MIXED_PICTURES, {"option": "shade", "order": ["shade", "noise", "smell"]}, "q: the order has"),
    ],
)
def test_wrong_choices_are_refused_and_say_why(question: BaseQuestion, value: JsonValue, why: str) -> None:
    with pytest.raises(InvalidAnswerError, match=re.escape(why)):
        question.check(value)


@pytest.mark.promise("Q1", "Q3")
def test_the_choice_is_stored_in_a_stable_form() -> None:
    always = PICTURES.check({"option": "noise"})
    assert always == PICTURES.check(always) == {"option": "noise", "order": None}
    assert (PICTURES.columns(), PICTURES.cells(always)) == ([""], ["noise"])
    mixed = MIXED_PICTURES.check({"option": "shade", "order": ["noise", "shade"]})
    assert MIXED_PICTURES.columns() == ["", "shown_order"]
    assert MIXED_PICTURES.cells(mixed) == ["shade", "noise|shade"]


@pytest.mark.promise("Q4")
@pytest.mark.parametrize(("count", "found"), [(1, ["too_few_options"]), (4, []), (5, ["too_many_pictures"])])
def test_two_to_four_pictures_are_offered(count: int, found: list[str]) -> None:
    retired = {"key": "old", "picture": NUMBER, "retired": True}
    offered = [{"key": f"p{number}", "picture": NUMBER} for number in range(count)]
    assert [
        problem.code for problem in make(type="pictures", options=[*offered, retired]).problems()
    ] == found


def test_the_problems_say_what_to_do() -> None:
    many = make(type="pictures", options=[{"key": f"p{n}", "picture": NUMBER} for n in range(5)])
    one = make(type="pictures", options=[{"key": "p", "picture": NUMBER}])
    assert [(p.message, p.where) for question in (many, one) for p in question.problems()] == [
        ("Offer at most 4 pictures.", "options"),
        ("Offer at least two options.", "options"),
    ]


@pytest.mark.promise("Q5", "Q6", "Q7")
def test_what_the_pictures_show_is_read_explained_and_searched() -> None:
    assert dict(PICTURES.texts()) == {
        "label": NAMES,
        "options.shade": LABELS["shade"],
        "options.noise": LABELS["noise"],
    }
    numbers = [str(number) for number in PICTURES.pictures()]
    assert [number[-1] for number in numbers] == ["0", "1", "2"]
    assert PICTURES.meaning() == {
        "options": LABELS,
        "pictures": dict(zip(LABELS, numbers, strict=True)),
        "captions": False,
        "random": False,
    }
    assert list(PICTURES.search("lärm")) == [Holds({"option": "noise"})]
    assert TEXT.pictures() == []
