"""Contract A: what the application promises the survey app."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.test import Client, RequestFactory
from django.utils import timezone
from pytest_django.fixtures import Settings

from tests.world import ANSWERS, INSIDE, OUTSIDE, Visit, World, document, fixed, send
from wellspace.answers import review
from wellspace.answers.models import Answer, Submission
from wellspace.answers.models import Visit as VisitRow
from wellspace.common import limits
from wellspace.common.models import Attempts
from wellspace.config import maintenance
from wellspace.projects import services as projects
from wellspace.surveys import services as surveys
from wellspace.surveys.document import SurveyDocument
from wellspace.surveys.models import Survey, SurveyVersion
from wellspace.web.guard import address

CONSENT: dict[str, Any] = {"consent": {"de": "Ich bin einverstanden.", "en": "I agree."}}


def codes(reply: Any) -> set[str]:
    return {problem["code"] for problem in reply.json()["problems"]}


@pytest.mark.promise("A1", "B7", "B6")
def test_a_published_version_never_changes(world: World, visitor: Client) -> None:
    first = world.published()
    before = visitor.get("/api/survey/hitze").json()
    changed = SurveyDocument.model_validate(
        document(place=first.document["place"], title={"de": "Neu", "en": "New"})
    )
    survey = surveys.save_draft(world.access, first.survey_id, first.survey.revision, changed)
    assert visitor.get("/api/survey/hitze").json() == before
    second = surveys.publish(world.access, survey.pk, survey.revision)
    assert (first.number, second.number) == (1, 2)
    first.refresh_from_db()
    assert first.document["title"]["de"] == "Hitze im Quartier"
    with pytest.raises(IntegrityError), transaction.atomic():
        SurveyVersion.objects.filter(pk=first.pk).update(document={})


@pytest.mark.promise("A2")
def test_questions_are_drawn_once_per_visit(world: World, visitor: Client) -> None:
    world.published()
    visits = [Visit(visitor) for _ in range(40)]
    assert {visit.shown[2] for visit in visits} == {"influence", "note"}
    for visit in visits[:3]:
        assert VisitRow.objects.get(pk=visit.data["id"]).shown == visit.data["shown"]
        # What was shown is what gets saved, not a new draw.
        assert visit.submit().status_code == 200
        saved = Answer.objects.filter(submission=visit.last).values_list("question", flat=True)
        assert set(saved) == set(visit.shown)


@pytest.mark.promise("A2")
def test_a_visit_keeps_its_version_when_a_new_one_is_published(world: World, visitor: Client) -> None:
    version = world.published(**fixed("mood"))
    visit = Visit(visitor)
    survey = version.survey
    new = SurveyDocument.model_validate(document(place=version.document["place"], **fixed("note")))
    survey = surveys.save_draft(world.access, survey.pk, survey.revision, new)
    surveys.publish(world.access, survey.pk, survey.revision)
    assert visit.submit().status_code == 200
    assert Submission.objects.get().visit.survey_version.number == 1


@pytest.mark.promise("A4", "B6")
def test_closed_and_unpublished_surveys(world: World, visitor: Client) -> None:
    draft = world.draft()
    unpublished, unknown = visitor.get("/api/survey/hitze"), visitor.get("/api/survey/nothing")
    assert unpublished.status_code == unknown.status_code == 404
    assert unpublished.content == unknown.content
    surveys.publish(world.access, draft.pk, draft.revision)
    surveys.set_open(world.access, draft.pk, is_open=False)
    closed = visitor.get("/api/survey/hitze")
    assert closed.status_code == 410
    assert closed.json()["title"]["de"] == "Hitze im Quartier"


@pytest.mark.promise("A3")
def test_a_closed_survey_names_its_default_language(world: World, visitor: Client) -> None:
    draft = world.draft(default_language="en")
    surveys.publish(world.access, draft.pk, draft.revision)
    surveys.set_open(world.access, draft.pk, is_open=False)
    assert visitor.get("/api/survey/hitze").json()["default_language"] == "en"


@pytest.mark.promise("A5")
def test_participants_learn_nothing_about_the_owner(world: World, visitor: Client) -> None:
    unused = {"key": "later", "type": "text", "label": {"de": "Noch in Arbeit"}}
    world.published(questions=[*document()["questions"], unused])
    text = visitor.get("/api/survey/hitze").content.decode()
    for private in ("Noch in Arbeit", "Olga", "olga@", "Zürich", str(world.project.pk), "Interner Name"):
        assert private not in text


@pytest.mark.promise("A6")
def test_others_answers_need_permission_and_approval(world: World, visitor: Client) -> None:
    hidden = world.published("hidden", **fixed("mood", "note"))
    shown = world.published(
        "shown", **fixed("mood", "note", "why"), others_answers={"shown": True, "questions": ["why"]}
    )
    for version in (hidden, shown):
        visit = Visit(visitor, version.survey.key)
        visit.submit()
        url = f"/api/survey/{version.survey.key}/answers"
        assert visitor.get(url).json() == []
        review.decide(world.access, version.survey, [visit.last], "approved")
    assert visitor.get("/api/survey/hidden/answers").json() == []
    [other] = visitor.get("/api/survey/shown/answers").json()
    # The colour question and the chosen one, but not the free text.
    assert other["answers"] == {"mood": 80.0, "why": {"options": ["shade"], "other": None}}
    review.set_aside(world.access, shown.survey, [Submission.objects.get(survey=shown.survey).pk], "Test")
    assert visitor.get("/api/survey/shown/answers").json() == []


@pytest.mark.promise("A7", "A9")
def test_a_failure_while_saving_leaves_nothing_behind(
    world: World, visitor: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    world.published()
    visit = Visit(visitor)

    def fail(*_args: object, **_kwargs: object) -> None:
        raise DatabaseError("disk full")

    visitor.raise_request_exception = False
    with monkeypatch.context() as patch:
        patch.setattr(Answer.objects, "bulk_create", fail)
        assert visit.submit().status_code == 500
    assert not Submission.objects.exists()
    assert visit.submit(visit.last).status_code == 200
    assert Answer.objects.filter(submission=visit.last).count() == 3


@pytest.mark.promise("A8")
def test_sending_twice_saves_once(world: World, visitor: Client) -> None:
    world.published()
    visit = Visit(visitor)
    first = visit.submit()
    second = visit.submit(visit.last, mood={"state": "answered", "value": 3})
    assert first.json() == second.json()
    assert Submission.objects.count() == 1
    assert Answer.objects.get(question="mood").value == 80


@pytest.mark.promise("A8")
@pytest.mark.django_db(transaction=True)
def test_sending_twice_at_the_same_moment_saves_once(visitor: Client) -> None:
    World().published()
    visit, submission = Visit(visitor), uuid4()

    def once(_: int) -> int:
        try:
            return int(visit.submit(submission).status_code)
        finally:
            connection.close()

    with ThreadPoolExecutor(8) as pool:
        assert set(pool.map(once, range(8))) == {200}
    assert Submission.objects.count() == 1
    assert Answer.objects.count() == 3


def test_a_submission_number_of_someone_else_is_not_confirmed(world: World, visitor: Client) -> None:
    world.published()
    first, second = Visit(visitor), Visit(visitor)
    first.submit()
    assert second.submit(first.last).status_code == 404


@pytest.mark.promise("A10", "A16")
@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"why": None}, "invalid_answer"),
        ({"why": {"state": "skipped"}}, "invalid_answer"),
        ({"mood": {"state": "answered", "value": 101}}, "invalid_answer"),
        ({"mood": {"state": "untouched", "value": 50}}, "invalid_answer"),
        ({"why": {"state": "untouched"}}, "invalid_answer"),
        ({"never": {"state": "answered", "value": 1}}, "not_shown"),
    ],
)
def test_the_server_checks_everything_again(
    world: World, visitor: Client, changes: dict[str, Any], code: str
) -> None:
    world.published()
    reply = Visit(visitor).submit(**changes)
    assert reply.status_code == 422
    assert codes(reply) == {code}
    assert not Submission.objects.exists()


@pytest.mark.promise("A16")
def test_an_untouched_slider_is_no_answer(world: World, visitor: Client) -> None:
    world.published()
    assert Visit(visitor).submit(mood={"state": "untouched"}).status_code == 200
    row = Answer.objects.get(question="mood")
    assert (row.state, row.value) == ("untouched", None)


@pytest.mark.promise("A11")
def test_a_position_outside_the_boundary_is_refused(world: World, visitor: Client) -> None:
    world.published()
    reply = Visit(visitor).submit(position=OUTSIDE)
    assert reply.status_code == 422
    assert codes(reply) == {"outside"}


@pytest.mark.promise("A12")
def test_the_database_refuses_to_change_answers(world: World, visitor: Client) -> None:
    world.published()
    Visit(visitor).submit()
    for change in (
        lambda: Answer.objects.update(value=1),
        lambda: Answer.objects.all().delete(),
        lambda: Submission.objects.update(e=1.0),
        lambda: VisitRow.objects.update(language="en"),
    ):
        with pytest.raises(IntegrityError), transaction.atomic():
            change()


@pytest.mark.promise("A12")
def test_a_participant_can_take_an_answer_back(world: World, visitor: Client) -> None:
    world.published()
    visit, other = Visit(visitor), Visit(visitor)
    visit.submit()
    other.last = visit.last
    assert other.withdraw().status_code == 404
    assert visit.withdraw().status_code == 204
    assert visit.withdraw().status_code == 204
    row = Submission.objects.get()
    assert (row.e, row.n, row.h) == (None, None, None)
    assert row.withdrawn_at
    assert not Answer.objects.exists()


@pytest.mark.promise("A13")
def test_the_internet_address_is_not_kept(world: World, visitor: Client) -> None:
    world.published()
    visit = Visit(visitor)
    visit.submit()
    with connection.cursor() as cursor:
        for table in connection.introspection.table_names():
            cursor.execute(f'SELECT count(*) FROM "{table}" t WHERE t::text LIKE %s', ["%127.0.0.1%"])  # noqa: S608
            assert cursor.fetchone() == (0,), table
    Attempts.objects.update(period=timezone.now() - timedelta(days=1, minutes=1))
    assert limits.forget_old() == 2
    assert not Attempts.objects.exists()


@pytest.mark.promise("A13")
def test_the_daily_work_forgets_addresses_after_a_day(world: World) -> None:
    limits.count(limits.Limit("test", 5, timedelta(hours=1)), "10.0.0.1")
    Attempts.objects.update(period=timezone.now() - timedelta(hours=23))
    maintenance.daily()
    assert Attempts.objects.count() == 1
    Attempts.objects.update(period=timezone.now() - timedelta(days=1, minutes=1))
    maintenance.daily()
    assert not Attempts.objects.exists()


@pytest.mark.promise("A13")
def test_an_address_cannot_be_guessed_without_the_secret(world: World, settings: Settings) -> None:
    """There are few enough addresses to try them all, so a fingerprint must depend on our secret."""
    for secret in ("first", "second"):
        settings.SECRET_KEY = secret
        limits.count(limits.Limit("test", 5, timedelta(hours=1)), "10.0.0.1")
    assert Attempts.objects.count() == 2


@pytest.mark.promise("A13", "B1")
def test_too_many_attempts_are_stopped(world: World, visitor: Client, settings: Settings) -> None:
    settings.TRUSTED_PROXIES = 1
    body = json.dumps({"email": "olga@example.org", "password": "wrong"})

    def attempt(source: str) -> int:
        return visitor.post(
            "/api/studio/login", body, content_type="application/json", headers={"X-Forwarded-For": source}
        ).status_code

    replies = [attempt(f"10.0.0.{i}") for i in range(31)]
    # Many addresses do not help against one account.
    assert replies == [422] * 30 + [429]


def test_a_forged_address_is_not_believed(settings: Settings) -> None:
    request = RequestFactory().get("/", headers={"X-Forwarded-For": "1.1.1.1, 2.2.2.2"})
    assert address(request) == "127.0.0.1"
    settings.TRUSTED_PROXIES = 1
    assert address(request) == "2.2.2.2"


def test_taking_part_needs_consent_if_the_survey_asks_for_it(world: World, visitor: Client) -> None:
    world.published(**CONSENT)
    reply = send(visitor, "POST", "/api/survey/hitze/visits", {"language": "de"})
    assert codes(reply) == {"consent_missing"}
    visit = Visit(visitor, consent=True)
    assert VisitRow.objects.get(pk=visit.data["id"]).consented_at


def test_a_station_has_its_own_questionnaire(world: World, visitor: Client) -> None:
    questionnaires = [
        *document()["questionnaires"],
        {"key": "short", "slots": fixed("note")["questionnaires"][0]["slots"]},
    ]
    names = {"de": "x", "en": "x"}
    station = {"key": "tree", "name": names, "position": INSIDE, "questionnaire": "short"}
    world.published(questionnaires=questionnaires, stations=[station])
    assert Visit(visitor, station="tree").shown == ["note"]
    reply = send(visitor, "POST", "/api/survey/hitze/visits", {"language": "de", "station": "gone"})
    assert reply.status_code == 404


@pytest.mark.promise("A4")
def test_answers_are_accepted_shortly_after_closing(world: World, visitor: Client) -> None:
    survey = world.published().survey
    visit = Visit(visitor)
    surveys.set_open(world.access, survey.pk, is_open=False)
    assert visit.submit().status_code == 200
    Survey.objects.update(closed_at=timezone.now() - timedelta(hours=1, minutes=1))
    assert visit.submit().status_code == 410


def test_a_deleted_project_takes_its_survey_offline(world: World, visitor: Client) -> None:
    world.published()
    visit = Visit(visitor)
    projects.delete(world.access)
    assert visitor.get("/api/survey/hitze").status_code == 404
    assert visit.submit().status_code == 404


def test_approval_can_be_switched_off(world: World, visitor: Client) -> None:
    world.published(others_answers={"shown": True, "approval": False})
    assert Visit(visitor).submit().json()["waits_for_approval"] is False
    assert len(visitor.get("/api/survey/hitze/answers").json()) == 1


@pytest.mark.parametrize("count", [1, 30])
def test_reading_others_answers_asks_the_database_a_fixed_number_of_times(
    world: World, visitor: Client, count: int, django_assert_num_queries: Any
) -> None:
    world.published(others_answers={"shown": True, "approval": False}, **fixed("mood"))
    visit = Visit(visitor)
    for _ in range(count):
        visit.submit(mood=ANSWERS["mood"])
    # Open the project, then the survey, the submissions and their answers.
    with django_assert_num_queries(4):
        assert len(visitor.get("/api/survey/hitze/answers").json()) == count


@pytest.mark.promise("A9")
@pytest.mark.django_db(transaction=True)
def test_only_the_count_of_attempts_does_not_wait_for_the_disk() -> None:
    limits.count(limits.Limit("test", 5, timedelta(hours=1)), "somebody")
    with connection.cursor() as cursor:
        cursor.execute("SHOW synchronous_commit")
        assert cursor.fetchone() == ("on",)


@pytest.mark.promise("A9")
@pytest.mark.django_db(transaction=True)
def test_an_answer_is_on_the_disk_before_it_is_confirmed(visitor: Client) -> None:
    World().published()
    visit = Visit(visitor)
    waits: list[str] = []

    def watch(execute: Any, sql: str, parameters: Any, many: bool, context: Any) -> Any:
        result = execute(sql, parameters, many, context)
        if str(sql).startswith('INSERT INTO "answers_'):
            with connection.connection.cursor() as cursor:
                waits.append(cursor.execute("SHOW synchronous_commit").fetchone()[0])
        return result

    with connection.execute_wrapper(watch):
        assert visit.submit().status_code == 200
    assert waits == ["on", "on"]
