"""The texts of the survey app on their way to participants and through the studio."""

from typing import Any

import pytest
from django.test import Client

from tests.world import Visit, World, codes, send
from wellspace.accounts import contract as accounts
from wellspace.common.errors import RefusedError
from wellspace.surveys import contract as surveys
from wellspace.surveys.models import SurveyVersion
from wellspace.wording import contract as wording
from wellspace.wording import start
from wellspace.wording.models import StandardText

SAVE = wording.START["save"]


def new(text: str, before: str = "", key: str = "save", language: str = "de") -> wording.NewText:
    return wording.NewText(key=key, language=language, before=before, text=text)


def opened(visitor: Client) -> Any:
    return visitor.get("/api/survey/hitze").json()


@pytest.mark.promise("S11")
def test_a_publication_keeps_what_the_app_said(world: World, visitor: Client) -> None:
    wording.change_for_project(world.access, [new("Los")])
    survey = world.published().survey
    assert opened(visitor)["words"]["save"] == {"de": "Los", "en": "Send"}
    assert not surveys.get(world.access, survey).published[0].changed

    wording.change_for_project(world.access, [new("Ab", before="Los")])
    assert opened(visitor)["words"]["save"]["de"] == "Los"
    assert surveys.get(world.access, survey).published[0].changed
    surveys.publish(world.access, survey, 1)
    assert opened(visitor)["words"]["save"]["de"] == "Ab"
    assert [one.changed for one in surveys.get(world.access, survey).published] == [True, False]


@pytest.mark.promise("S11")
def test_texts_that_came_after_a_publication_are_said_as_they_are_now(
    world: World, visitor: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as before:
        before.delitem(start.START, "thanks")
        survey = world.published().survey
        assert "thanks" not in SurveyVersion.objects.get().words
    assert opened(visitor)["words"]["thanks"] == {"de": "Danke!", "en": "Thank you!"}
    assert not surveys.get(world.access, survey).published[0].changed

    StandardText.objects.filter(key="thanks", language="en").delete()
    wording.change_for_project(world.access, [new("Merci", key="thanks")])
    assert opened(visitor)["words"]["thanks"] == {"de": "Merci", "en": "Merci"}


@pytest.mark.promise("S11")
def test_a_language_the_app_does_not_speak_cannot_be_published(world: World) -> None:
    texts = {"de": "a", "rm": "b"}
    questions = [{"key": "note", "type": "text", "label": texts}]
    asked = [{"key": "main", "slots": [{"kind": "fixed", "question": "note"}]}]
    survey = world.draft(
        title=texts,
        info=texts,
        languages=["de", "rm"],
        questions=questions,
        questionnaires=asked,
        stations=[],
        marker_question=None,
    )
    (problem,) = surveys.missing(world.access, survey.id)
    assert (problem.code, problem.where) == ("words_missing", "words.rm")
    assert problem.message.startswith(f"{len(wording.START)} app texts are missing in “rm”.")
    with pytest.raises(RefusedError):
        surveys.publish(world.access, survey.id, 1)
    changes = [new(texts["en"], key=key, language="rm") for key, texts in wording.START.items()]
    wording.change_for_project(world.access, changes)
    assert surveys.missing(world.access, survey.id) == []


@pytest.mark.promise("S7")
def test_a_survey_that_is_over_says_so_in_the_words_of_the_project(world: World, visitor: Client) -> None:
    wording.change_for_project(world.access, [new("Schluss.", key="closed")])
    survey = world.published()
    visit = Visit(visitor)
    surveys.set_open(world.access, survey.survey, is_open=False)
    expected = {"de": "Schluss.", "en": wording.START["closed"]["en"]}
    assert visitor.get("/api/survey/hitze").json()["message"] == expected
    assert visit.submit().status_code == 200


def test_the_studio_reads_and_changes_the_texts(world: World) -> None:
    accounts.make_administrator(world.owner)
    client = world.client(world.owner)
    for url, usual in (("/api/studio/words", SAVE), (world.url("/words"), SAVE | {"de": "Senden"})):
        change = {"changes": [new("Senden").model_dump()]}
        assert send(client, "PUT", url, change).status_code == 204
        found = next(text for text in client.get(url).json() if text["key"] == "save")
        assert found == {"key": "save", "usual": usual, "own": {"de": "Senden"}}
        assert codes(send(client, "PUT", url, change)) == {"changed_meanwhile"}


def test_only_administrators_see_the_texts_for_all(world: World) -> None:
    client = world.client(world.owner)
    assert client.get("/api/studio/words").status_code == 403
    change = {"changes": [new("Los").model_dump()]}
    assert send(client, "PUT", "/api/studio/words", change).status_code == 403
