"""Answers that name a file: from the phone to the disk, and away again."""

from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.test import Client
from django.utils import timezone

from tests.world import Visit, World, codes, document, fixed
from wellspace.answers import contract as answers
from wellspace.answers.models import Submission
from wellspace.common.limits import Limit
from wellspace.files import disk, services
from wellspace.files.models import File
from wellspace.surveys import contract as surveys
from wellspace.surveys.models import Survey
from wellspace.web import guard

VIEW: dict[str, Any] = {"key": "view", "type": "photo", "label": {"de": "Was siehst du?", "en": "What?"}}
VIEW_OLD = {**VIEW, "key": "old"}


@pytest.fixture(autouse=True)
def roomy(monkeypatch: pytest.MonkeyPatch) -> None:
    """The computer that runs the tests may have less room than a server."""
    monkeypatch.setattr(disk, "free", lambda: 20 * services.GB)


@pytest.fixture
def survey(world: World) -> surveys.Version:
    questions = [*document()["questions"], VIEW, VIEW_OLD]
    wishes = {"shown": True, "approval": False, "questions": ["view"]}
    main = {
        "key": "main",
        "slots": [
            {"kind": "fixed", "question": "mood"},
            {"kind": "fixed", "question": "view", "required": True},
        ],
    }
    return world.published(questions=questions, questionnaires=[main], others_answers=wishes)


def seen(photo: UUID | None = None, words: str | None = None) -> dict[str, Any]:
    return {"state": "answered", "value": {"photo": photo and str(photo), "words": words}}


def on_disk() -> set[str]:
    return {path.name for path in disk.incoming().glob("*")}


def with_photo(visitor: Client) -> tuple[Visit, UUID]:
    visit, number = Visit(visitor), uuid4()
    assert visit.file("view", number).status_code == 204
    assert visit.submit(view=seen(number)).status_code == 200
    return visit, number


@pytest.mark.promise("K3")
def test_an_answer_gets_the_photo_that_was_sent_before(
    survey: surveys.Version, visitor: Client, world: World
) -> None:
    visit, number = with_photo(visitor)
    [row] = File.objects.all()
    assert (row.pk, row.submission, row.project_id) == (number, visit.last, world.project.id)
    [found] = answers.submissions(world.access, survey.survey)
    assert {answer.question: answer.value for answer in found.answers}["view"] == {
        "photo": str(number),
        "words": None,
        "lost": False,
    }
    # Its confirmation was lost, so the phone sends both again.
    assert visit.file("view", number).status_code == 204
    assert visit.submit(visit.last, view=seen(number)).status_code == 200
    assert File.objects.count() == 1


@pytest.mark.promise("K3")
def test_without_its_photo_an_answer_is_not_saved_and_the_phone_hears_which_is_missing(
    survey: surveys.Version, visitor: Client
) -> None:
    visit, number = Visit(visitor), uuid4()
    reply = visit.submit(view=seen(number))
    assert reply.status_code == 422
    [problem] = reply.json()["problems"]
    assert (problem["code"], problem["where"]) == ("file_missing", "answers.view")
    assert Submission.objects.count() == 0
    visit.file("view", number)
    assert visit.submit(visit.last, view=seen(number)).status_code == 200


@pytest.mark.promise("K2")
@pytest.mark.parametrize("question", ["mood", "old", "unknown"])
def test_only_a_question_that_was_shown_and_takes_files_gets_one(
    survey: surveys.Version, visitor: Client, question: str
) -> None:
    assert codes(Visit(visitor).file(question, uuid4())) == {"takes_no_file"}
    assert on_disk() == set()


@pytest.mark.promise("K2")
def test_a_survey_that_is_over_takes_no_files(world: World, survey: surveys.Version, visitor: Client) -> None:
    visit = Visit(visitor)
    surveys.set_open(world.access, survey.survey, is_open=False)
    Survey.objects.update(closed_at=timezone.now() - timedelta(hours=2))
    assert visit.file("view", uuid4()).status_code == 410
    assert on_disk() == set()


@pytest.mark.promise("K13")
def test_words_are_enough_also_where_an_answer_is_required(survey: surveys.Version, visitor: Client) -> None:
    assert Visit(visitor).submit(view=seen(words="Ein Baum")).status_code == 200
    assert codes(Visit(visitor).submit(view=seen())) == {"invalid_answer"}


@pytest.mark.promise("K12")
def test_an_answer_counts_also_if_its_photo_found_no_room(survey: surveys.Version, visitor: Client) -> None:
    lost = {"state": "answered", "value": {"photo": None, "words": None, "lost": True}}
    assert Visit(visitor).submit(view=lost).status_code == 200


def test_the_question_can_be_skipped(world: World, visitor: Client) -> None:
    world.published(questions=[*document()["questions"], VIEW], **fixed("mood", "view"))
    assert Visit(visitor).submit(view={"state": "skipped"}).status_code == 200


@pytest.mark.promise("K9")
@pytest.mark.django_db(transaction=True)
def test_taking_an_answer_back_deletes_its_photo(survey: surveys.Version, visitor: Client) -> None:
    (visit, _), (_, kept) = with_photo(visitor), with_photo(visitor)
    assert visit.withdraw().status_code == 204
    assert on_disk() == {str(kept)}
    assert set(File.objects.values_list("pk", flat=True)) == {kept}


@pytest.mark.promise("K9")
@pytest.mark.django_db(transaction=True)
def test_a_photo_that_a_backup_brought_back_goes_again(survey: surveys.Version, visitor: Client) -> None:
    (visit, _), (_, kept) = with_photo(visitor), with_photo(visitor)
    answers.withdraw_again([visit.last])
    assert on_disk() == {str(kept)}


@pytest.mark.promise("K11")
def test_others_read_the_words_and_never_hear_of_the_photo(survey: surveys.Version, visitor: Client) -> None:
    visit, number = Visit(visitor), uuid4()
    visit.file("view", number)
    visit.submit(view=seen(number, "Ein Baum"))
    with_photo(visitor)
    only_photo, both = visitor.get("/api/survey/hitze/answers").json()
    assert only_photo["answers"] == {"mood": 80}
    assert both["answers"] == {"mood": 80, "view": {"photo": None, "words": "Ein Baum", "lost": False}}


def test_one_address_cannot_send_files_without_end(
    survey: surveys.Version, visitor: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(guard, "FILES", Limit("files", 1, guard.FILES.period))
    visit = Visit(visitor)
    assert visit.file("view", uuid4()).status_code == 204
    assert visit.file("view", uuid4()).status_code == 429
