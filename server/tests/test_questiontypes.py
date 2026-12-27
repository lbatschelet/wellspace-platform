"""Contract Q: what every question type promises the rest of the server. See contracts/modules.yaml."""

import json
from typing import get_args
from uuid import UUID

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import JsonValue, TypeAdapter

from wellspace.questiontypes.contract import BaseQuestion, Holds, InvalidAnswerError, Question, Written

NAMES = {"de": "Text", "en": "Text"}
OPTIONS = [
    {"key": "shade", "label": {"de": "Schatten"}},
    {"key": "noise", "label": {"de": "Lärm"}},
    {"key": "smell", "label": {"de": "Geruch"}, "retired": True},
]
LABELS = {"shade": {"de": "Schatten"}, "noise": {"de": "Lärm"}, "smell": {"de": "Geruch"}}
ORDER = "1=shade|2=noise|3=smell"


def make(**settings: object) -> BaseQuestion:
    question: BaseQuestion = TypeAdapter(Question).validate_python({"key": "q", "label": NAMES, **settings})
    return question


SLIDER = make(type="slider", low=NAMES, high=NAMES)
ONE = make(type="choice", options=OPTIONS)
MANY = make(type="choice", options=OPTIONS, multiple=True, other={"label": NAMES, "max_length": 10})
INFLUENCE = make(type="influence", options=OPTIONS, low=NAMES, high=NAMES)
TEXT = make(type="text", max_length=20)
PHOTO = make(type="photo", max_length=20)
VOICE = make(type="voice", max_length=20)
LOST = "the number of the file, or “lost” if it never arrived"
NUMBER = "0b0f7f0e-8a53-4c55-9d0e-3c5a1f3f0a11"
STEPS = make(type="steps", options=OPTIONS)
UNSURE = make(type="steps", options=OPTIONS, unsure={"de": "Weiss nicht"})
STATEMENTS = [
    {"key": "calm", "label": {"de": "Ruhig"}},
    {"key": "loud", "label": {"de": "Laut"}},
    {"key": "old", "label": {"de": "Alt"}, "retired": True},
]
BLOCK = make(type="block", options=OPTIONS, statements=STATEMENTS)
MIXED = make(type="block", options=OPTIONS, statements=STATEMENTS, random=True, unsure={"de": "Weiss nicht"})
ALL = [SLIDER, STEPS, UNSURE, BLOCK, MIXED, ONE, MANY, INFLUENCE, TEXT, PHOTO, VOICE]

anything = st.recursive(
    st.none() | st.booleans() | st.integers() | st.floats(allow_nan=False) | st.text(max_size=30),
    lambda inner: (
        st.lists(inner, max_size=3)
        | st.dictionaries(
            st.sampled_from(
                ["shade", "step", "steps", "calm", "options", "other", "photo", "voice", "words", "lost", "x"]
            ),
            inner,
        )
    ),
    max_leaves=5,
)


def test_the_examples_cover_every_type() -> None:
    types = get_args(get_args(Question)[0])
    assert {type(question) for question in ALL} == set(types)


@pytest.mark.promise("A10", "Q1", "Q3")
@pytest.mark.parametrize("question", ALL, ids=lambda q: type(q).__name__)
@given(value=anything)
def test_any_input_is_either_refused_or_stored_in_a_stable_form(
    question: BaseQuestion, value: JsonValue
) -> None:
    try:
        stored = question.check(value)
    except InvalidAnswerError:
        return
    assert question.check(stored) == stored
    assert json.loads(json.dumps(stored)) == stored
    assert len(question.cells(stored)) == len(question.columns())


@pytest.mark.promise("A10", "Q2")
@pytest.mark.parametrize(
    ("question", "value"),
    [
        (SLIDER, 101),
        (SLIDER, "50"),
        (SLIDER, True),
        (STEPS, {"step": None}),
        (STEPS, {"step": "smell"}),
        (STEPS, "shade"),
        (UNSURE, {}),
        (UNSURE, {"step": "unsure"}),
        (BLOCK, {"steps": {}}),
        (BLOCK, {"calm": "shade"}),
        (BLOCK, {"steps": {"calm": "shade", "unknown": "shade"}}),
        (BLOCK, {"steps": {"old": "shade"}}),
        (BLOCK, {"steps": {"calm": "shade", "loud": "smell"}}),
        (BLOCK, {"steps": {"calm": None}}),
        (BLOCK, {"steps": {"calm": "shade"}, "order": ["calm", "loud"]}),
        (MIXED, {"steps": {"calm": "shade"}}),
        (MIXED, {"steps": {"calm": "shade"}, "order": ["calm"]}),
        (MIXED, {"steps": {"calm": "shade"}, "order": ["calm", "loud", "loud"]}),
        (ONE, {"options": []}),
        (ONE, {"options": ["shade", "noise"]}),
        (ONE, {"options": ["smell"]}),
        (ONE, {"options": [], "other": "x"}),
        (MANY, {"options": ["shade", "shade"]}),
        (MANY, {"options": [], "other": "  "}),
        (MANY, {"options": [], "other": "far too long a text"}),
        (INFLUENCE, {}),
        (INFLUENCE, {"shade": 1.5}),
        (INFLUENCE, {"unknown": 0.5}),
        (TEXT, "   "),
        (TEXT, "x" * 21),
        (PHOTO, {}),
        (PHOTO, {"photo": None, "words": "  "}),
        (PHOTO, {"photo": "a photo"}),
        (PHOTO, {"voice": NUMBER}),
        (VOICE, {"photo": NUMBER}),
        (VOICE, {}),
        (PHOTO, {"photo": NUMBER, "words": "x" * 21}),
    ],
)
def test_wrong_answers_are_refused(question: BaseQuestion, value: JsonValue) -> None:
    with pytest.raises(InvalidAnswerError, match=question.key):
        question.check(value)


@pytest.mark.promise("Q1", "Q3")
@pytest.mark.parametrize(
    ("question", "value", "cells"),
    [
        (SLIDER, 42.5, [42.5]),
        (SLIDER, 100 / 3, [33.333333]),
        (STEPS, {"step": "noise"}, ["noise", 2]),
        (UNSURE, {"step": "shade"}, ["shade", 1]),
        (make(type="steps", options=OPTIONS[::-1]), {"step": "noise"}, ["noise", 2]),
        (UNSURE, {"step": None}, ["unsure", None]),
        (BLOCK, {"steps": {"loud": "noise"}}, [None, None, "noise", 2, None, None]),
        (
            MIXED,
            {"steps": {"loud": None, "calm": "shade"}, "order": ["loud", "calm"]},
            ["shade", 1, "unsure", None, None, None, "loud|calm"],
        ),
        (ONE, {"options": ["noise"], "other": None}, ["noise"]),
        (MANY, {"options": ["noise", "shade"], "other": " Wind "}, ["shade|noise|other", "Wind"]),
        (INFLUENCE, {"noise": -0.55}, [None, -0.55, None]),
        (TEXT, " schön ", ["schön"]),
        (PHOTO, {"photo": NUMBER.upper(), "words": " schön\x00 "}, [NUMBER, "schön"]),
        (PHOTO, {"photo": NUMBER, "words": " "}, [NUMBER, None]),
        (PHOTO, {"words": "x" * 20}, [None, "x" * 20]),
        (PHOTO, {"lost": True}, ["lost", None]),
        (VOICE, {"voice": NUMBER.upper(), "words": " schön "}, [NUMBER, "schön"]),
        (PHOTO, {"photo": NUMBER, "lost": True}, [NUMBER, None]),
    ],
)
def test_answers_in_the_download(question: BaseQuestion, value: JsonValue, cells: list[object]) -> None:
    stored = question.check(value)
    assert question.check(stored) == stored
    assert question.cells(stored) == cells
    assert len(question.columns()) == len(cells)


@pytest.mark.promise("Q4")
@pytest.mark.parametrize(
    ("parts", "code"),
    [
        ({"type": "slider", "min": 5, "max": 5}, "empty_range"),
        ({"type": "slider", "min": 0, "max": 1, "step": 2}, "step_too_large"),
        ({"type": "steps", "options": OPTIONS[1:]}, "too_few_options"),
        ({"type": "steps", "options": [*OPTIONS, OPTIONS[0]]}, "duplicate_option"),
        ({"type": "block", "options": OPTIONS[1:], "statements": STATEMENTS}, "too_few_options"),
        ({"type": "block", "options": OPTIONS, "statements": STATEMENTS[2:]}, "no_statements"),
        (
            {"type": "block", "options": OPTIONS, "statements": [*STATEMENTS, STATEMENTS[0]]},
            "duplicate_statement",
        ),
        (
            {"type": "block", "options": OPTIONS, "statements": [*STATEMENTS, {"key": "calm__number"}]},
            "duplicate_statement",
        ),
        ({"type": "choice", "options": OPTIONS[1:]}, "too_few_options"),
        ({"type": "choice", "options": [*OPTIONS, OPTIONS[0]]}, "duplicate_option"),
        ({"type": "influence", "options": OPTIONS[2:]}, "too_few_options"),
    ],
)
def test_unfinished_questions_say_what_is_missing(parts: dict[str, object], code: str) -> None:
    assert code in {problem.code for problem in make(**parts).problems()}


@pytest.mark.promise("Q4")
@pytest.mark.parametrize("question", ALL, ids=lambda q: type(q).__name__)
def test_finished_questions_have_no_problems(question: BaseQuestion) -> None:
    assert list(question.problems()) == []


@pytest.mark.promise("Q5")
@pytest.mark.parametrize(
    ("question", "places"),
    [
        (SLIDER, ["label", "low", "high"]),
        (STEPS, ["label", "options.shade", "options.noise"]),
        (UNSURE, ["label", "options.shade", "options.noise", "unsure"]),
        (BLOCK, ["label", "options.shade", "options.noise", "statements.calm", "statements.loud"]),
        (ONE, ["label", "options.shade", "options.noise"]),
        (MANY, ["label", "options.shade", "options.noise", "other"]),
        (INFLUENCE, ["label", "options.shade", "options.noise", "low", "high"]),
        (TEXT, ["label"]),
        (PHOTO, ["label"]),
        (VOICE, ["label"]),
    ],
)
def test_texts_are_listed_without_those_no_longer_offered(question: BaseQuestion, places: list[str]) -> None:
    assert [place for place, _ in question.texts()] == places
    assert dict(question.texts())["label"] == NAMES


@pytest.mark.promise("Q6")
@pytest.mark.parametrize(
    ("question", "meaning"),
    [
        (SLIDER, {"min": 0, "max": 100, "step": 1, "low": NAMES, "high": NAMES}),
        (STEPS, {"options": LABELS, "order": ORDER}),
        (UNSURE, {"options": LABELS, "order": ORDER, "unsure": {"de": "Weiss nicht"}}),
        (
            BLOCK,
            {
                "options": LABELS,
                "order": ORDER,
                "statement calm": {"de": "Ruhig"},
                "statement loud": {"de": "Laut"},
                "statement old": {"de": "Alt"},
                "random": False,
            },
        ),
        (ONE, {"multiple": False, "options": LABELS}),
        (MANY, {"multiple": True, "options": LABELS, "other": NAMES}),
        (INFLUENCE, {"min": -1, "max": 1, "low": NAMES, "high": NAMES, "options": LABELS}),
        (TEXT, {"max_length": 20}),
        (PHOTO, {"photo": LOST, "max_length": 20}),
        (VOICE, {"voice": LOST, "max_length": 20, "max_seconds": 120}),
    ],
)
def test_the_codebook_explains_every_value(question: BaseQuestion, meaning: dict[str, object]) -> None:
    """Options no longer offered stay in it: old answers name them."""
    assert question.meaning() == meaning
    assert json.loads(json.dumps(question.meaning())) == meaning


@pytest.mark.promise("Q7")
@pytest.mark.parametrize(
    ("question", "word", "places"),
    [
        (MANY, "schatt", [Holds({"options": ["shade"]}), Written(("other",))]),
        (ONE, "shade", []),
        (STEPS, "geruch", [Holds({"step": "smell"})]),
        (STEPS, "weiss", []),
        (UNSURE, "weiss", [Holds({"step": None})]),
        (UNSURE, "schatt", [Holds({"step": "shade"})]),
        (BLOCK, "schatt", [Holds({"steps": {key: "shade"}}) for key in ("calm", "loud", "old")]),
        (MIXED, "weiss", [Holds({"steps": {key: None}}) for key in ("calm", "loud", "old")]),
        (BLOCK, "ruhig", []),
        (ONE, "geruch", [Holds({"options": ["smell"]})]),
        (TEXT, "schatt", [Written()]),
        (PHOTO, "schatt", [Written(("words",))]),
        (SLIDER, "text", []),
        (INFLUENCE, "schatt", []),
    ],
)
def test_a_search_knows_the_words_and_not_the_keys(
    question: BaseQuestion, word: str, places: list[object]
) -> None:
    assert list(question.search(word)) == places


@pytest.mark.promise("Q8")
def test_only_the_slider_stays_untouched_and_only_scales_colour_markers() -> None:
    assert [q for q in ALL if q.can_stay_untouched] == [SLIDER]
    assert [q for q in ALL if q.can_colour_markers] == [SLIDER, STEPS, UNSURE]


def test_photo_and_voice_take_a_file_and_say_which() -> None:
    assert [(q, q.takes) for q in ALL if q.takes] == [(PHOTO, "photo"), (VOICE, "voice")]
    assert VOICE.files({"voice": NUMBER}) == [UUID(NUMBER)]
    assert PHOTO.files({"photo": NUMBER, "words": None}) == [UUID(NUMBER)]
    assert PHOTO.files({"photo": None, "words": "schön"}) == []
    assert TEXT.files("schön") == []


@pytest.mark.promise("K11")
@pytest.mark.parametrize(
    ("question", "value", "seen"),
    [
        (TEXT, "schön", "schön"),
        (PHOTO, {"photo": NUMBER, "words": "schön"}, {"photo": None, "words": "schön", "lost": False}),
        (PHOTO, {"photo": NUMBER, "words": None}, None),
        (VOICE, {"voice": NUMBER, "words": "schön"}, {"voice": None, "words": "schön", "lost": False}),
    ],
)
def test_others_see_the_words_and_no_file(question: BaseQuestion, value: JsonValue, seen: JsonValue) -> None:
    assert question.for_others(value) == seen
