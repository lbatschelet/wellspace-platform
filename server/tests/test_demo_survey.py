"""The survey of the demo place."""

from uuid import uuid4

from wellspace.config import demo_survey


def test_every_slider_has_21_steps() -> None:
    questions = demo_survey.document(uuid4()).model_dump()["questions"]
    sliders = [question for question in questions if question["type"] == "slider"]
    assert sliders
    assert {round((one["max"] - one["min"]) / one["step"]) + 1 for one in sliders} == {21}
