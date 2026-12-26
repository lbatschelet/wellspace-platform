"""Contract A: how answers are checked and saved."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from typing import Any
from uuid import uuid4

import pytest
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.test import Client

from tests.world import OUTSIDE, Visit, World, codes, fetch
from wellspace.answers import services as answers
from wellspace.answers.models import Answer, Submission
from wellspace.answers.models import Visit as VisitRow
from wellspace.common import limits
from wellspace.projects import contract as projects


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
def test_sending_twice_at_the_same_moment_saves_once(
    visitor: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    World().published()
    visit, submission = Visit(visitor), uuid4()
    all_looked, save = Barrier(8, timeout=20), answers._save

    def save_together(*given: Any) -> Submission:
        """Nobody saves before everybody has seen that nothing is saved yet."""
        all_looked.wait()
        return save(*given)

    monkeypatch.setattr(answers, "_save", save_together)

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


def test_a_visit_that_never_began_cannot_answer(world: World, visitor: Client) -> None:
    world.published()
    visit = Visit(visitor)
    visit.data["id"] = str(uuid4())
    assert visit.submit().status_code == 404
    assert not Submission.objects.exists()


def test_a_visit_counts_only_for_its_own_survey(world: World, visitor: Client) -> None:
    world.published("hitze")
    world.published("laerm")
    visit = Visit(visitor, "hitze")
    visit.key = "laerm"
    assert visit.submit().status_code == 404
    assert not Submission.objects.exists()


def test_a_deleted_project_takes_its_places_offline(world: World, visitor: Client) -> None:
    place = f"/places/{world.published().place_version_id}/place.json"
    assert fetch(visitor, place)[0] == 200
    projects.delete(world.access)
    assert visitor.get(place).status_code == 404
