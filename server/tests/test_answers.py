"""Contract N: what the answers promise the rest of the server. See contracts/modules.yaml."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest

from tests.world import ANSWERS, DOCUMENT, INSIDE, OUTSIDE, World, fixed
from wellspace.answers import contract as answers
from wellspace.answers import models
from wellspace.common.database import erasing
from wellspace.common.errors import NotAllowedError, NotFoundError, RefusedError
from wellspace.common.geometry import Position
from wellspace.projects import contract as projects
from wellspace.surveys import contract as surveys
from wellspace.surveys.models import Survey, SurveyVersion

if TYPE_CHECKING:
    from collections.abc import Callable

    from pydantic import JsonValue
    from pytest_django import DjangoAssertNumQueries

POSITION = Position.model_validate(INSIDE)
CONSENT = {"de": "Ich mache mit", "en": "I take part"}
BENCH = {"key": "bench", "name": {"de": "Bank", "en": "Bench"}, "position": INSIDE}
FIRST = slice(0, 50)
ANY = answers.Wanted()
SHELVES = ("all", "waiting", "approved", "rejected", "set_aside")


def begin(key: str = "hitze", *, station: str | None = None, consent: bool = False) -> answers.Begun:
    return answers.start_visit(key, language="de", station=station, consent=consent)


def filled(visit: answers.Begun, position: Any = None, **changes: Any) -> answers.NewSubmission:
    """Answers everything that was shown. `changes` replaces answers, None leaves one out."""
    given = {entry.question: ANSWERS[entry.question] for entry in visit.shown} | changes
    return answers.NewSubmission.model_validate(
        {
            "visit": visit.id,
            "position": position or INSIDE,
            "answers": [{"question": key, **answer} for key, answer in given.items() if answer],
        }
    )


def sent(key: str = "hitze", *, station: str | None = None, **changes: Any) -> UUID:
    """A participant opens the survey and leaves one marker."""
    visit = begin(key, station=station)
    return answers.submit(key, uuid4(), filled(visit, **changes)).id


def ids(who: projects.Access, survey: surveys.Version, shelf: answers.Shelf = "all") -> list[UUID]:
    return [submission.id for submission in answers.submissions(who, survey.survey, shelf)]


def codes(work: Callable[[], object]) -> set[tuple[str, str]]:
    with pytest.raises(RefusedError) as refused:
        work()
    return {(problem.code, problem.where) for problem in refused.value.problems}


@pytest.fixture
def reviewer(world: World) -> projects.Access:
    return projects.access(world.member("Rita", "reviewer"), world.project.id)


@pytest.mark.promise("N1")
def test_a_visit_begins_with_a_consent_if_the_survey_asks_for_one(world: World) -> None:
    world.published(consent=CONSENT)
    assert codes(begin) == {("consent_missing", "consent")}
    assert not models.Visit.objects.exists()
    agreed = begin(consent=True)
    assert models.Visit.objects.get().consented_at
    assert agreed.version == 1
    assert [entry.question for entry in agreed.shown][:2] == ["mood", "why"]


@pytest.mark.promise("N1")
def test_a_visit_at_a_station_that_does_not_exist_never_begins(world: World) -> None:
    world.published()
    assert begin(station="bench").shown
    with pytest.raises(NotFoundError):
        begin(station="gone")
    with pytest.raises(NotFoundError):
        begin("unknown")
    assert models.Visit.objects.count() == 1


@pytest.mark.promise("N2")
def test_a_submission_is_read_back_exactly_as_it_was_sent(world: World) -> None:
    survey = world.published(**fixed("mood", "note"))
    visit = begin(station="bench")
    saved = answers.submit("hitze", uuid4(), filled(visit, note=None))
    (found,) = answers.submissions(world.access, survey.survey)
    assert found == answers.Submission(
        id=saved.id,
        visit=visit.id,
        version=survey.id,
        language="de",
        station="bench",
        questionnaire="main",
        shown=visit.shown,
        position=POSITION,
        floor="",
        created_at=saved.at,
        approval="waiting",
        set_aside=None,
        answers=[answers.Answer("mood", "answered", 80), answers.Answer("note", "skipped", None)],
    )
    assert saved.waits_for_approval


@pytest.mark.promise("N2")
def test_a_refusal_names_all_that_is_wrong_and_saves_nothing(world: World) -> None:
    world.published(**fixed("mood", "why", "note"))
    visit = begin()

    def send(position: Any = None, **changes: Any) -> Callable[[], object]:
        return lambda: answers.submit("hitze", uuid4(), filled(visit, position, **changes))

    answered = {"state": "answered"}
    wrong = {"mood": {**answered, "value": 101}, "why": {**answered, "value": "shade"}}
    assert codes(send(**wrong)) == {("invalid_answer", "answers.mood"), ("invalid_answer", "answers.why")}
    assert codes(send(OUTSIDE)) == {("outside", "position")}
    assert codes(send(influence=ANSWERS["influence"])) == {("not_shown", "answers")}
    assert codes(send(note={"state": "untouched"})) == {("invalid_answer", "answers.note")}
    assert not models.Submission.objects.exists()
    assert not models.Answer.objects.exists()


@pytest.mark.promise("N3")
def test_the_same_submission_is_confirmed_again_but_only_to_its_visit(world: World) -> None:
    survey = world.published()
    visit, number = begin(), uuid4()
    first = answers.submit("hitze", number, filled(visit))
    surveys.set_open(world.access, survey.survey, is_open=False)
    assert answers.submit("hitze", number, filled(visit)) == first
    surveys.set_open(world.access, survey.survey, is_open=True)
    stranger = begin()
    with pytest.raises(NotFoundError):
        answers.submit("hitze", number, filled(stranger))
    assert ids(world.access, survey) == [number]


@pytest.mark.promise("N4")
def test_what_was_taken_back_is_on_no_list(world: World) -> None:
    survey = world.published(others_answers={"shown": True, "approval": False})
    visit, stranger = begin(), begin()
    number = answers.submit("hitze", uuid4(), filled(visit)).id
    with pytest.raises(NotFoundError):
        answers.withdraw("hitze", number, stranger.id)
    assert len(answers.others(survey)) == 1
    answers.withdraw("hitze", number, visit.id)
    answers.withdraw("hitze", number, visit.id)
    row = models.Submission.objects.get()
    assert row.withdrawn_at
    assert (row.e, row.n, row.h, row.answers.count()) == (None, None, None, 0)
    assert ids(world.access, survey) == []
    assert answers.page(world.access, survey.survey, ANY, FIRST) == ([], dict.fromkeys(SHELVES, 0))
    assert answers.others(survey) == []
    assert answers.counts(world.access) == {survey.survey: answers.Counts(0, 0)}
    with pytest.raises(NotFoundError):
        answers.decide(world.access, survey.survey, [number], "approved")


@pytest.mark.promise("N5")
def test_participants_see_only_what_is_shown_approved_and_not_set_aside(world: World) -> None:
    wishes = {"shown": True, "approval": True, "questions": ["note"]}
    survey = world.published(**fixed("mood", "why", "note"), others_answers=wishes)
    waiting, rejected, aside, older, newer = (sent() for _ in range(5))
    answers.decide(world.access, survey.survey, [aside, older, newer], "approved")
    answers.decide(world.access, survey.survey, [rejected], "rejected")
    answers.set_aside(world.access, survey.survey, [aside], "Test")
    # The question that colours the markers is always part of it, all others only if chosen.
    seen: dict[str, JsonValue] = {"mood": 80, "note": "Schön kühl"}
    assert answers.others(survey) == [answers.Other(pk, POSITION, "", seen) for pk in (newer, older)]
    assert waiting in ids(world.access, survey)


@pytest.mark.promise("N5")
def test_participants_see_nothing_of_others_if_the_survey_does_not_show_it(world: World) -> None:
    survey = world.published(others_answers={"shown": False, "approval": False})
    sent()
    assert ids(world.access, survey, "approved")
    assert answers.others(survey) == []


@pytest.mark.promise("N5")
def test_a_skipped_answer_is_not_shown_to_others(world: World) -> None:
    survey = world.published(**fixed("mood", "note"), others_answers={"shown": True, "approval": False})
    sent(mood={"state": "untouched"})
    assert [other.answers for other in answers.others(survey)] == [{}]


@pytest.mark.promise("N6")
def test_members_see_their_project_and_owners_decide(world: World, reviewer: projects.Access) -> None:
    survey = world.published()
    number = sent()
    stranger = projects.create(world.person("Otto"), "Second")
    assert ids(reviewer, survey) == [number]
    assert answers.counts(stranger) == {}
    decisions: list[Callable[[projects.Access], object]] = [
        lambda who: answers.decide(who, survey.survey, [number], "approved"),
        lambda who: answers.set_aside(who, survey.survey, [number], "Test"),
        lambda who: answers.take_back(who, survey.survey, [number]),
    ]
    for decide in decisions:
        with pytest.raises(NotAllowedError):
            decide(reviewer)
        with pytest.raises(NotFoundError):
            decide(stranger)
    with pytest.raises(NotFoundError):
        ids(stranger, survey)
    with pytest.raises(NotFoundError):
        answers.page(stranger, survey.survey, ANY, FIRST)
    (found,) = answers.submissions(world.access, survey.survey)
    assert (found.approval, found.set_aside) == ("waiting", None)


@pytest.mark.promise("N7")
def test_a_choice_with_one_wrong_submission_changes_nothing(world: World) -> None:
    survey, other = world.published(), world.published("other")
    mine, foreign = sent(), sent("other")
    for wrong in (foreign, uuid4()):
        chosen = [mine, wrong]
        with pytest.raises(NotFoundError):
            answers.decide(world.access, survey.survey, chosen, "approved")
        with pytest.raises(NotFoundError):
            answers.set_aside(world.access, survey.survey, chosen, "Test")
    assert ids(world.access, survey, "waiting") == [mine]
    assert ids(world.access, other, "waiting") == [foreign]
    # Naming one twice is no mistake.
    answers.decide(world.access, survey.survey, [mine, mine], "approved")
    assert ids(world.access, survey, "approved") == [mine]


@pytest.mark.promise("N8")
def test_the_first_reason_stays_until_it_is_taken_back(world: World) -> None:
    survey = world.published()
    number = sent()

    def reason() -> str | None:
        return answers.submissions(world.access, survey.survey)[0].set_aside

    def aside(why: str) -> None:
        answers.set_aside(world.access, survey.survey, [number], why)

    assert codes(lambda: aside("  ")) == {("reason_missing", "reason")}
    aside(" Test of the team ")
    aside("Another reason")
    assert reason() == "Test of the team"
    assert (ids(world.access, survey, "set_aside"), ids(world.access, survey, "waiting")) == ([number], [])
    answers.take_back(world.access, survey.survey, [number])
    assert reason() is None
    aside("Once more")
    assert reason() == "Once more"


@pytest.mark.promise("N9")
def test_a_search_needs_every_word_somewhere(world: World) -> None:
    survey = world.published(**fixed("why", "note"), stations=[BENCH])
    bench = sent(station="bench")
    loud = sent(note={"state": "answered", "value": "Laute Strasse"})
    answers.set_aside(world.access, survey.survey, [loud], "Probe")

    def found(search: str) -> tuple[list[UUID], int]:
        wanted = answers.Wanted(search=search)
        entries, shelves = answers.page(world.access, survey.survey, wanted, FIRST)
        return [entry.id for entry in entries], shelves["all"]

    assert found("") == ([loud, bench], 2)
    assert found("schatten") == ([loud, bench], 2)
    assert found("schatten bank kühl") == ([bench], 1)
    assert found("STRASSE probe") == ([loud], 1)
    assert found("bank probe") == ([], 0)


@pytest.mark.promise("N10")
def test_long_lists_of_answers_ask_the_database_as_often_as_short_ones(
    world: World, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    survey = world.published(others_answers={"shown": True, "approval": False})
    empty = world.published("empty")
    numbers = [sent() for _ in range(4)]
    answers.set_aside(world.access, survey.survey, numbers[:2], "Test")
    with django_assert_num_queries(7):
        assert ids(world.access, survey) == numbers
    with django_assert_num_queries(8):
        entries, shelves = answers.page(world.access, survey.survey, ANY, slice(1, 3))
    assert ([entry.id for entry in entries], shelves["all"]) == ([numbers[2], numbers[1]], 4)
    with django_assert_num_queries(2):
        assert len(answers.others(survey)) == 2
    with django_assert_num_queries(2):
        assert answers.counts(world.access) == {
            survey.survey: answers.Counts(4, 0),
            empty.survey: answers.Counts(0, 0),
        }


@pytest.mark.promise("N11")
def test_erasing_removes_one_project_and_no_other(world: World) -> None:
    survey = world.published()
    sent()
    begin()
    other = World.__new__(World)
    other.owner = world.owner
    other.access = projects.create(world.owner, "Second")
    other.project = other.access.project
    kept = other.published("other")
    number = sent("other")
    answers.set_aside(world.access, survey.survey, ids(world.access, survey), "Test")
    with erasing():
        answers.erase(world.project.id)
    assert ids(world.access, survey) == []
    assert ids(other.access, kept) == [number]
    assert models.Visit.objects.count() == 1
    assert models.SetAside.objects.count() == 0


@pytest.mark.promise("A1")
@pytest.mark.parametrize("display", ["scroll", "step"])
def test_a_survey_that_still_says_how_to_show_its_questions_opens_and_takes_answers(
    world: World, display: str
) -> None:
    survey = world.draft()
    draft = Survey.objects.get(pk=survey.id).draft
    draft["questionnaires"][0]["display"] = display
    Survey.objects.filter(pk=survey.id).update(draft=draft)
    surveys.publish(world.access, survey.id, survey.revision)
    assert SurveyVersion.objects.get().document["questionnaires"][0]["display"] == display
    assert surveys.for_participants("hitze").document == survey.document
    answers.submit("hitze", uuid4(), filled(begin()))
    (found,) = answers.submissions(world.access, survey.id)
    assert [answer.state for answer in found.answers] == ["answered"] * len(found.shown)


@pytest.mark.promise("A1")
def test_answers_stay_exact_after_a_slider_got_fewer_steps(world: World) -> None:
    fine, coarse = ([{**DOCUMENT["questions"][0], "step": step}] for step in (1, 5))
    survey = world.published(questions=fine, **fixed("mood"))
    before = begin()
    sent(mood={"state": "answered", "value": 37})
    draft = surveys.get(world.access, survey.survey)
    content = {**draft.document.model_dump(mode="json"), "questions": coarse}
    saved = surveys.save_draft(
        world.access, draft.id, draft.revision, surveys.SurveyDocument.model_validate(content)
    )
    surveys.publish(world.access, saved.id, saved.revision)
    # Also from a phone that opened the survey before.
    answers.submit("hitze", uuid4(), filled(before, mood={"state": "answered", "value": 63}))
    sent(mood={"state": "answered", "value": 65})
    found = answers.submissions(world.access, survey.survey)
    assert {entry.answers[0].value for entry in found} == {37, 63, 65}
