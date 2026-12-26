"""Contract S: what the surveys promise the rest of the server. See contracts/modules.yaml."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest
from django.db import connection
from django.utils import timezone
from pydantic import ValidationError

from tests.world import INSIDE, World, document, fixed
from wellspace.common.errors import ConflictError, NotAllowedError, NotFoundError, RefusedError
from wellspace.places import contract as places
from wellspace.projects import contract as projects
from wellspace.projects.models import Change
from wellspace.surveys import contract as surveys
from wellspace.surveys import models

if TYPE_CHECKING:
    from collections.abc import Callable

    from pytest_django import DjangoAssertNumQueries

STATION = {"key": "a", "name": {"de": "A", "en": "A"}, "position": INSIDE}
BIGGER = [(2_681_200.0, 1_249_200.0), (2_681_400.0, 1_249_200.0), (2_681_400.0, 1_249_400.0)]


def written(**changes: Any) -> surveys.SurveyDocument:
    return surveys.SurveyDocument.model_validate(document(**changes))


def problems(work: Callable[[], object]) -> set[tuple[str, str]]:
    with pytest.raises(RefusedError) as refused:
        work()
    return {(problem.code, problem.where) for problem in refused.value.problems}


def close(world: World, survey: surveys.Version, ago: timedelta) -> None:
    surveys.set_open(world.access, survey.survey, is_open=False)
    models.Survey.objects.filter(pk=survey.survey).update(closed_at=timezone.now() - ago)


@pytest.fixture
def second(world: World) -> projects.Access:
    """Another project of the same owner."""
    return projects.create(world.owner, "Second")


@pytest.mark.promise("S1")
def test_a_survey_belongs_to_one_project(world: World, second: projects.Access) -> None:
    survey = world.draft()
    surveys.publish(world.access, survey.id, 1)
    assert surveys.of_project(second) == []
    assert surveys.versions(second, survey.id) == []
    refused: list[Callable[[], object]] = [
        lambda: surveys.get(second, survey.id),
        lambda: surveys.missing(second, survey.id),
        lambda: surveys.save_draft(second, survey.id, 1, written()),
        lambda: surveys.publish(second, survey.id, 1),
        lambda: surveys.set_open(second, survey.id, is_open=False),
    ]
    for work in refused:
        with pytest.raises(NotFoundError):
            work()


@pytest.mark.promise("S1")
def test_reviewers_only_look_at_surveys(world: World) -> None:
    survey = world.draft()
    rita = projects.access(world.member("Rita", "reviewer"), world.project.id)
    changes = Change.objects.count()
    refused: list[Callable[[], object]] = [
        lambda: surveys.create(rita, "mine", written()),
        lambda: surveys.save_draft(rita, survey.id, 1, written()),
        lambda: surveys.publish(rita, survey.id, 1),
        lambda: surveys.set_open(rita, survey.id, is_open=False),
    ]
    for work in refused:
        with pytest.raises(NotAllowedError):
            work()
    assert surveys.get(rita, survey.id) == survey
    assert surveys.missing(rita, survey.id) == []
    assert Change.objects.count() == changes


@pytest.mark.promise("S2")
def test_a_web_address_is_taken_on_the_whole_platform(world: World, second: projects.Access) -> None:
    survey = world.draft("hitze")
    assert problems(lambda: surveys.create(second, "hitze", written())) == {("address_taken", "key")}
    assert surveys.of_project(second) == []
    assert surveys.get(world.access, survey.id) == survey


@pytest.mark.promise("S3")
def test_an_old_draft_replaces_nothing(world: World) -> None:
    survey = world.draft()
    mine = written(place=survey.document.place, title={"de": "Meine", "en": "Mine"})
    saved = surveys.save_draft(world.access, survey.id, survey.revision, mine)
    assert (saved.document, saved.revision) == (mine, survey.revision + 1)
    with pytest.raises(ConflictError):
        surveys.save_draft(world.access, survey.id, survey.revision, written())
    with pytest.raises(ConflictError):
        surveys.publish(world.access, survey.id, survey.revision)
    assert surveys.get(world.access, survey.id) == saved


@pytest.mark.promise("S3")
@pytest.mark.django_db(transaction=True)
def test_of_two_who_save_at_the_same_moment_one_is_told() -> None:
    world = World()
    survey, rounds, both = world.draft(), 20, Barrier(2)

    def save(name: str) -> list[bool]:
        done = []
        try:
            for revision in range(1, rounds + 1):
                both.wait(timeout=10)
                try:
                    surveys.save_draft(world.access, survey.id, revision, written(title={"de": name}))
                    done.append(True)
                except ConflictError:
                    done.append(False)
        finally:
            connection.close()
        return done

    with ThreadPoolExecutor(2) as pool:
        one, other = pool.map(save, ["Olga", "Otto"])
    assert [a != b for a, b in zip(one, other, strict=True)] == [True] * rounds


@pytest.mark.promise("S4")
def test_publishing_names_all_that_is_missing_and_changes_nothing(world: World) -> None:
    station = {**STATION, "questionnaire": "gone"}
    other = {"key": "b", "name": {"de": "B"}, "position": INSIDE}
    twice = [{"kind": "fixed", "question": "mood"}] * 2
    survey = world.draft(
        languages=["de", "en"],
        default_language="fr",
        consent={"de": "Einverstanden"},
        stations=[station, other],
        questionnaires=[{"key": "short", "slots": twice}, {"key": "old", "slots": [], "retired": True}],
        default_questionnaire="old",
        others_answers={"shown": True, "questions": ["gone"]},
    )
    missing = {
        ("default_language", "default_language"),
        ("default_questionnaire", "default_questionnaire"),
        ("text_missing", "consent.en"),
        ("text_missing", "stations.b.name.en"),
        ("question_twice", "questionnaires.short"),
        ("questionnaire_gone", "stations.a"),
        ("question_gone", "others_answers"),
    }
    assert {(p.code, p.where) for p in surveys.missing(world.access, survey.id)} == missing
    assert problems(lambda: surveys.publish(world.access, survey.id, 1)) == missing
    assert surveys.versions(world.access, survey.id) == []
    assert not surveys.get(world.access, survey.id).open


@pytest.mark.promise("S4")
def test_publishing_freezes_exactly_the_draft(world: World) -> None:
    survey = world.draft()
    published = surveys.publish(world.access, survey.id, 1)
    assert published.open
    assert [(p.number, p.changed) for p in published.published] == [(1, False)]
    changed = written(place=survey.document.place, title={"de": "Neu", "en": "New"})
    after = surveys.save_draft(world.access, survey.id, 1, changed)
    assert [(p.number, p.changed) for p in after.published] == [(1, True)]
    surveys.publish(world.access, survey.id, 2)
    versions = surveys.versions(world.access, survey.id)
    assert [(v.number, v.document) for v in versions] == [(1, survey.document), (2, changed)]
    assert {(v.survey, v.key, v.project) for v in versions} == {(survey.id, "hitze", world.project)}


@pytest.mark.promise("S5")
def test_what_was_published_stays_in_every_later_draft(world: World) -> None:
    survey = world.draft(stations=[STATION])
    place = survey.document.place

    def save(revision: int, **changes: Any) -> surveys.Survey:
        return surveys.save_draft(world.access, survey.id, revision, written(place=place, **changes))

    without: dict[str, Any] = {"questions": [], "questionnaires": [], "stations": []}
    save(1, **without)
    save(2, stations=[STATION])
    surveys.publish(world.access, survey.id, 3)
    assert problems(lambda: save(3, **without)) == {
        ("already_published", f"questions.{key}") for key in ("mood", "why", "influence", "note")
    } | {("already_published", "questionnaires.main"), ("already_published", "stations.a")}
    others = [{"key": "note", "type": "slider", "label": {}, "low": {}, "high": {}}]
    assert problems(lambda: save(3, questions=document()["questions"][:3] + others, stations=[STATION])) == {
        ("type_changed", "questions.note")
    }
    retired = save(3, stations=[{**STATION, "retired": True}])
    assert retired.document.stations[0].retired


@pytest.mark.promise("S6")
def test_new_visitors_get_the_newest_version_and_visits_keep_theirs(world: World) -> None:
    first = world.published(**fixed("mood"))
    changed = written(place=first.document.place, **fixed("note"))
    surveys.save_draft(world.access, first.survey, 1, changed)
    assert surveys.for_participants("hitze") == first
    surveys.publish(world.access, first.survey, 2)
    second = surveys.for_participants("hitze")
    assert (second.number, second.document) == (2, changed)
    assert surveys.version("hitze", first.id) == first
    other = world.published("laerm")
    for version in (other.id, uuid4()):
        with pytest.raises(NotFoundError):
            surveys.version("hitze", version)


@pytest.mark.promise("S7")
def test_a_survey_that_is_over_says_so_and_all_others_do_not_exist(world: World) -> None:
    world.draft("draft")
    version = world.published("closed", default_language="en")
    surveys.set_open(world.access, version.survey, is_open=False)
    with pytest.raises(surveys.ClosedError) as closed:
        surveys.for_participants("closed")
    assert (closed.value.title, closed.value.default_language) == (version.document.title, "en")
    projects.delete(world.access)
    for key in ("draft", "closed", "unknown"):
        with pytest.raises(NotFoundError) as gone:
            surveys.for_participants(key)
        assert not isinstance(gone.value, surveys.ClosedError)
    with pytest.raises(NotFoundError):
        surveys.version("closed", version.id)


@pytest.mark.promise("S7")
def test_a_survey_can_be_opened_and_closed_only_once_published(world: World) -> None:
    survey = world.draft()
    assert problems(lambda: surveys.set_open(world.access, survey.id, is_open=True)) == {
        ("not_published", "")
    }
    surveys.publish(world.access, survey.id, 1)
    assert not surveys.set_open(world.access, survey.id, is_open=False).open
    assert surveys.set_open(world.access, survey.id, is_open=True).open
    surveys.set_open(world.access, survey.id, is_open=False)
    assert surveys.publish(world.access, survey.id, 1).open
    actions = [change.action for change in projects.changes(world.access, slice(0, 5))[0]]
    assert actions == [
        "survey.published",
        "survey.closed",
        "survey.opened",
        "survey.closed",
        "survey.published",
    ]


@pytest.mark.promise("S8", "S9")
def test_answers_are_taken_and_the_place_is_shown_for_an_hour_after_closing(world: World) -> None:
    version = world.published()

    def now() -> tuple[bool, bool]:
        return surveys.version("hitze", version.id).takes_answers, surveys.is_public(version.place)

    assert now() == (True, True)
    close(world, version, timedelta(minutes=59))
    assert now() == (True, True)
    # Closing it again does not start the hour again.
    surveys.set_open(world.access, version.survey, is_open=False)
    close_again = models.Survey.objects.get(pk=version.survey).closed_at
    assert close_again
    assert close_again < timezone.now() - timedelta(minutes=58)
    close(world, version, timedelta(minutes=60))
    assert now() == (False, False)


@pytest.mark.promise("S9")
def test_a_place_is_public_only_through_a_survey_that_shows_it(world: World) -> None:
    survey = world.draft()
    assert survey.document.place
    first = places.newest_ready(survey.document.place, world.project.id)
    assert first
    assert not surveys.is_public(first.id)
    surveys.publish(world.access, survey.id, 1)
    later = world.new_place_version(survey.document.place, BIGGER)
    assert (surveys.is_public(first.id), surveys.is_public(later)) == (True, False)
    projects.delete(world.access)
    assert not surveys.is_public(first.id)


@pytest.mark.promise("S10")
def test_long_lists_of_surveys_ask_the_database_as_often_as_short_ones(
    world: World, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    ids = [world.published(f"survey-{n}").survey for n in range(3)]
    world.draft("draft")
    with django_assert_num_queries(1):
        found = surveys.of_project(world.access)
    title = document()["title"]
    assert found == [
        *(surveys.Summary(ids[n], f"survey-{n}", title, open=True, published=1) for n in range(3)),
        surveys.Summary(found[3].id, "draft", title, open=False, published=0),
    ]


def test_a_key_is_used_only_once() -> None:
    twice = [{"key": "a", "slots": []}, {"key": "a", "slots": []}]
    with pytest.raises(ValueError, match="questionnaires: every key may be used only once"):
        written(questionnaires=twice, default_questionnaire="a")


@pytest.mark.promise("S4")
def test_a_question_nobody_sees_may_stay_unfinished(world: World) -> None:
    questions = document()["questions"]
    questions[3]["label"] = {"de": ""}
    survey = world.draft(questions=questions, **fixed("mood"))
    assert surveys.missing(world.access, survey.id) == []
    questions[1]["options"][1]["key"] = "shade"
    seen = world.draft("seen", questions=questions, **fixed("why"))
    assert problems(lambda: surveys.publish(world.access, seen.id, 1)) >= {
        ("duplicate_option", "questions.why.options")
    }


@pytest.mark.promise("A1")
def test_a_questionnaire_that_is_only_a_word_is_refused() -> None:
    with pytest.raises(ValidationError):
        written(questionnaires=["main"])
