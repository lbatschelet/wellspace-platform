"""What came in for a survey, by day and by station."""

from datetime import UTC, date, datetime
from uuid import UUID, uuid4

import pytest
from pytest_django import DjangoAssertNumQueries

from tests.test_answers import BENCH, begin, filled, sent
from tests.world import World
from wellspace.answers import contract as answers
from wellspace.answers.contract import Numbers
from wellspace.common.errors import NotFoundError
from wellspace.surveys import contract as surveys

# Half past eleven in the evening and half past midnight in Switzerland, where it is summer.
EVENING = datetime(2027, 7, 1, 21, 30, tzinfo=UTC)
NIGHT = datetime(2027, 7, 1, 22, 30, tzinfo=UTC)
FIRST, SECOND = date(2027, 7, 1), date(2027, 7, 2)


@pytest.fixture
def survey(world: World, monkeypatch: pytest.MonkeyPatch) -> UUID:
    """One visit goes on after midnight, one sends nothing, one takes all of it back."""
    survey = world.published(stations=[BENCH]).survey
    world.published("other")
    sent("other")
    monkeypatch.setattr("django.utils.timezone.now", lambda: EVENING)
    bench = begin(station="bench")
    answers.submit("hitze", uuid4(), filled(bench))
    begin()
    monkeypatch.setattr("django.utils.timezone.now", lambda: NIGHT)
    for _ in range(2):
        answers.submit("hitze", uuid4(), filled(bench))
    regretted, gone = begin(), uuid4()
    answers.submit("hitze", gone, filled(regretted))
    answers.withdraw("hitze", gone, regretted.id)
    return survey


@pytest.mark.promise("N14")
def test_visits_and_answers_are_counted_by_their_own_swiss_day_and_station(
    world: World, survey: UUID
) -> None:
    seen = answers.overview(world.access, survey)
    assert list(seen.days.items()) == [
        (FIRST, Numbers(begun=2, sent=1, answers=1)),
        (SECOND, Numbers(begun=1, sent=0, answers=2)),
    ]
    assert list(seen.stations.items()) == [
        ("", Numbers(begun=2, sent=0, answers=0)),
        ("bench", Numbers(begun=1, sent=1, answers=3)),
    ]


@pytest.mark.promise("N14")
def test_a_day_with_answers_but_no_new_visit_is_there_too(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    survey = world.published().survey
    monkeypatch.setattr("django.utils.timezone.now", lambda: EVENING)
    visit = begin()
    monkeypatch.setattr("django.utils.timezone.now", lambda: NIGHT)
    answers.submit("hitze", uuid4(), filled(visit))
    assert answers.overview(world.access, survey).days == {FIRST: Numbers(1, 1, 0), SECOND: Numbers(0, 0, 1)}


@pytest.mark.promise("N14")
def test_visits_of_all_versions_count(world: World) -> None:
    survey = world.published().survey
    sent()
    draft = surveys.get(world.access, survey)
    changed = draft.document.model_copy(update={"title": {"de": "Neu", "en": "New"}})
    saved = surveys.save_draft(world.access, survey, draft.revision, changed)
    surveys.publish(world.access, survey, saved.revision)
    sent()
    assert answers.overview(world.access, survey).stations == {"": Numbers(2, 2, 2)}


@pytest.mark.promise("N10")
def test_the_overview_asks_the_database_a_fixed_number_of_times(
    world: World, survey: UUID, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    with django_assert_num_queries(10):
        answers.overview(world.access, survey)


@pytest.mark.promise("N6")
def test_nobody_sees_the_overview_of_another_project(world: World, survey: UUID) -> None:
    with pytest.raises(NotFoundError):
        answers.overview(world.access, uuid4())
    assert world.client(world.person("Eva")).get(world.url(f"/surveys/{survey}/overview")).status_code == 404


@pytest.mark.promise("N14")
def test_the_studio_reads_the_overview(world: World, survey: UUID) -> None:
    seen = world.client(world.owner).get(world.url(f"/surveys/{survey}/overview")).json()
    assert seen == {
        "shelves": {"all": 3, "waiting": 3, "approved": 0, "rejected": 0, "set_aside": 0},
        "days": [
            {"day": "2027-07-01", "begun": 2, "sent": 1, "answers": 1},
            {"day": "2027-07-02", "begun": 1, "sent": 0, "answers": 2},
        ],
        "stations": [
            {"station": "", "begun": 2, "sent": 0, "answers": 0},
            {"station": "bench", "begun": 1, "sent": 1, "answers": 3},
        ],
    }


@pytest.mark.promise("N14")
def test_what_is_set_aside_waits_for_nobody(world: World, survey: UUID) -> None:
    [first, *_] = answers.submissions(world.access, survey)
    answers.set_aside(world.access, survey, [first.id], "Test")
    assert answers.counts(world.access)[survey] == answers.Counts(total=3, waiting=2)
    assert answers.overview(world.access, survey).shelves["waiting"] == 2
