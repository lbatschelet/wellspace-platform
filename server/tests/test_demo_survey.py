"""The survey of the demo place."""

from uuid import uuid4

from wellspace.config import demo_survey


def test_every_slider_has_21_steps() -> None:
    questions = demo_survey.document(uuid4()).model_dump()["questions"]
    sliders = [question for question in questions if question["type"] == "slider"]
    assert sliders
    assert {round((one["max"] - one["min"]) / one["step"]) + 1 for one in sliders} == {21}


def test_every_list_offers_what_it_should() -> None:
    questions = demo_survey.document(uuid4()).model_dump()["questions"]
    offered = {
        (question["key"], name): " ".join(entry["key"] for entry in question[name])
        for question in questions
        for name in ("options", "statements")
        if name in question
    }
    assert offered == {
        ("heat", "options"): ("very-cold cold cool slightly-cool neutral slightly-warm warm hot very-hot"),
        ("reasons", "options"): "shade water wind surface",
        ("activity", "options"): "passing resting meeting",
        ("sounds", "statements"): "pleasant lively annoying",
        ("sounds", "options"): "not-at-all slightly moderately very extremely",
        ("help", "options"): "trees water sails meadow benches",
    }


def test_statements_and_what_is_ranked_come_in_a_random_order() -> None:
    questions = demo_survey.document(uuid4()).model_dump()["questions"]
    assert [question["key"] for question in questions if question.get("random")] == ["sounds", "help"]


def test_three_places_are_given_away() -> None:
    questions = demo_survey.document(uuid4()).model_dump()["questions"]
    assert [question["places"] for question in questions if question["key"] == "help"] == [3]


def test_up_to_three_spots_are_pointed_at() -> None:
    questions = demo_survey.document(uuid4()).model_dump()["questions"]
    assert [question["most"] for question in questions if question["type"] == "spots"] == [3]
