"""Contract N, where several submissions could be mistaken for each other."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from tests.test_answers import FIRST, POSITION, begin, filled, ids, sent
from tests.world import World
from wellspace.answers import contract as answers
from wellspace.surveys import contract as surveys


@pytest.mark.promise("N4")
def test_only_the_submission_that_is_named_is_taken_back(world: World) -> None:
    survey = world.published()
    visit = begin()
    numbers = [answers.submit("hitze", uuid4(), filled(visit)).id for _ in range(3)]
    left = set(numbers)
    # From the highest number down, because the database finds the lowest one first.
    for number in sorted(numbers, reverse=True):
        answers.withdraw("hitze", number, visit.id)
        left.remove(number)
        assert set(ids(world.access, survey)) == left


@pytest.mark.promise("N9")
def test_a_reason_that_was_taken_back_is_not_searched(world: World) -> None:
    survey = world.published()
    number = sent()

    def found() -> int:
        return answers.page(world.access, survey.survey, shelf="all", search="Probe", cut=FIRST)[1]

    answers.set_aside(world.access, survey.survey, [number], "Probe")
    assert found() == 1
    answers.take_back(world.access, survey.survey, [number])
    assert found() == 0


@pytest.fixture
def together(world: World, monkeypatch: pytest.MonkeyPatch) -> list[UUID]:
    """Eight submissions of the same moment, by their number."""
    world.published(others_answers={"shown": True, "approval": False})
    moment = datetime(2027, 7, 1, 12, tzinfo=UTC)
    monkeypatch.setattr("django.utils.timezone.now", lambda: moment)
    return sorted(sent() for _ in range(8))


@pytest.mark.promise("N5")
@pytest.mark.promise("N9")
def test_submissions_of_the_same_moment_keep_their_order(world: World, together: list[UUID]) -> None:
    """Otherwise one could stand on two pages, and another one on none."""
    survey = surveys.for_participants("hitze")
    assert ids(world.access, survey) == together
    pages = [
        answers.page(world.access, survey.survey, shelf="all", search="", cut=slice(at, at + 4))[0]
        for at in (0, 4)
    ]
    assert [entry.id for page in pages for entry in page] == together
    assert [(other.id, other.position) for other in answers.others(survey)] == [
        (number, POSITION) for number in together
    ]
