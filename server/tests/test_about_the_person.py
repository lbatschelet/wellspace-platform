"""Questions about the person: asked once, last, and never shown to others."""

import pytest
from django.test import Client

from tests.test_f_download import unpack
from tests.world import Visit, World, document, fixed
from wellspace.surveys import contract as surveys

ABOUT = {"kind": "fixed", "question": "why"}
NOTHING_LEFT = ("only_about_person", "questionnaires.main")


def _about(*keys: str) -> list[dict[str, object]]:
    """The example's questions, of which these are about the person."""
    return [{**question, "about_person": question["key"] in keys} for question in document()["questions"]]


def _missing(world: World, key: str = "hitze", **changes: object) -> list[tuple[str, str]]:
    """What keeps this survey from being published."""
    survey = world.draft(key, **changes)
    return [(problem.code, problem.where) for problem in surveys.missing(world.access, survey.id)]


@pytest.mark.promise("A18")
def test_questions_about_the_person_come_last(world: World, visitor: Client) -> None:
    world.published(
        questions=_about("why", "note"), **fixed("note", "mood", "why", "influence"), marker_question="mood"
    )
    assert Visit(visitor).shown == ["mood", "influence", "note", "why"]
    seen = visitor.get("/api/survey/hitze").json()["questions"]
    assert {entry["key"] for entry in seen if entry["about_person"]} == {"why", "note"}


def test_without_such_questions_the_order_stays(world: World, visitor: Client) -> None:
    world.published(**fixed("note", "mood", "why"))
    assert Visit(visitor).shown == ["note", "mood", "why"]


@pytest.mark.promise("A18")
def test_the_download_says_which_questions_are_about_the_person(world: World) -> None:
    survey = world.published(questions=_about("why"), **fixed("mood", "why")).survey
    said = [row for row in unpack(world, survey)["codebook"] if row["part"] == "about_person"]
    assert [(row["item"], row["text"]) for row in said] == [
        ("question why", "Asked once per visit. The answer is repeated for every spot of the visit.")
    ]


@pytest.mark.promise("A19")
def test_others_can_never_be_shown_what_somebody_said_about_themselves(world: World) -> None:
    questions = _about("mood", "why")
    wishes = {"shown": True, "questions": ["note", "why"]}
    assert _missing(world, questions=questions, others_answers=wishes) == [
        ("about_person_shown", "marker_question"),
        ("about_person_shown", "others_answers"),
    ]
    assert _missing(world, "b", questions=questions, marker_question=None) == []


@pytest.mark.promise("A18")
def test_a_photo_belongs_to_a_spot_and_not_to_the_person(world: World) -> None:
    view = {"key": "view", "type": "photo", "label": {"de": "Was siehst du?", "en": "What do you see?"}}
    questions = [*_about(), {**view, "about_person": True}]
    survey = world.draft(questions=questions, **fixed("mood", "view"))
    [problem] = surveys.missing(world.access, survey.id)
    assert (problem.code, problem.where) == ("file_about_person", "questions.view.about_person")
    assert problem.message == "Ask for files at every spot."
    questions[-1] = {**view, "about_person": False}
    assert _missing(world, "b", questions=questions, **fixed("mood", "view")) == []


def test_says_in_words_what_to_change(world: World) -> None:
    survey = world.draft(questions=_about("mood"), **fixed("mood"))
    assert [problem.message for problem in surveys.missing(world.access, survey.id)] == [
        "Add a question about the place.",
        "“mood” is about the person, so others must not see it.",
    ]


@pytest.mark.promise("A18")
@pytest.mark.parametrize(
    ("slots", "missing"),
    [
        ([ABOUT], [NOTHING_LEFT]),
        ([{"kind": "pool", "questions": ["mood", "why"], "draw": 1}], [NOTHING_LEFT]),
        ([ABOUT, {"kind": "pool", "questions": ["mood", "note"], "draw": 1}], []),
        ([ABOUT, {"kind": "fixed", "question": "note"}], []),
        ([], [("no_questions", "questionnaires.main")]),
        (
            [ABOUT, {"kind": "pool", "questions": [], "draw": 1}],
            [NOTHING_LEFT, ("pool_too_small", "questionnaires.main.slots.1")],
        ),
    ],
)
def test_every_spot_has_a_question_about_the_place(
    world: World, slots: list[dict[str, object]], missing: list[tuple[str, str]]
) -> None:
    questionnaires = [{"key": "main", "slots": slots}]
    assert _missing(world, questions=_about("why"), questionnaires=questionnaires) == missing
