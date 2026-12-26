"""Asks, answers, searches and downloads a question of the invented type. Run by test_new_question_type.py."""

from typing import Any

from django.test import Client

from tests.test_f_download import unpack
from tests.world import Visit, World, codes, document, fixed

STARS: dict[str, Any] = {"key": "stars", "type": "stars", "label": {"de": "Sterne", "en": "Stars"}}


def given(stars: int, word: str) -> dict[str, Any]:
    return {"state": "answered", "value": {"stars": stars, "word": word}}


def test_a_question_of_a_new_type_works_everywhere(world: World, visitor: Client) -> None:
    questions = [*document()["questions"], STARS]
    survey = world.published(questions=questions, marker_question="stars", **fixed("stars")).survey
    assert visitor.get("/api/survey/hitze").json()["questions"][0]["type"] == "stars"

    visit = Visit(visitor)
    assert codes(visit.submit(stars=given(6, "zu viel"))) == {"invalid_answer"}
    assert visit.submit(stars=given(4, "kühl")).status_code == 200
    assert Visit(visitor).submit(stars={"state": "untouched"}).status_code == 200

    studio = world.client(world.owner)
    answers = world.url(f"/surveys/{survey.pk}/submissions")
    assert len(studio.get(answers, {"search": "kühl"}).json()["items"]) == 1
    assert studio.get(answers, {"search": "heiss"}).json()["items"] == []

    first, second = unpack(world, survey.pk)["submissions"]
    assert (first["answer__stars"], first["answer__stars__word"]) == ("4", "kühl")
    assert second["answer__stars__state"] == "untouched"
    codebook = unpack(world, survey.pk)["codebook"]
    assert {"item": "question stars", "part": "max", "language": "", "text": "5"}.items() <= next(
        row for row in codebook if row["item"] == "question stars" and row["part"] == "max"
    ).items()
