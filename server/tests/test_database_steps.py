"""The steps of a migration that protect tables, tried on a table of their own."""

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

import pytest
from django.db import IntegrityError, connection, transaction
from django.db.migrations.operations.special import RunSQL

from wellspace.common import database, lock

pytestmark = pytest.mark.django_db
PROJECT = UUID("00000000-0000-0000-0000-000000000001")


def ask(sql: str) -> list[tuple[object, ...]]:
    with connection.cursor() as cursor:
        cursor.execute(sql)
        return cursor.fetchall() if cursor.description else []


@pytest.fixture(autouse=True)
def table() -> None:
    ask("CREATE TABLE things (project_id uuid DEFAULT '00000000-0000-0000-0000-000000000001', size int)")
    ask("INSERT INTO things (size) VALUES (1), (2)")


@contextmanager
def done(step: RunSQL) -> Iterator[None]:
    """Makes the step, and undoes it afterwards."""
    ask(str(step.sql))
    yield
    ask(str(step.reverse_sql))


def refused(sql: str) -> bool:
    try:
        with transaction.atomic():
            ask(sql)
            transaction.set_rollback(True)
    except IntegrityError:
        return True
    return False


def test_protected_rows_neither_change_nor_go_until_the_step_is_undone() -> None:
    update, delete = "UPDATE things SET size = 3", "DELETE FROM things"
    with done(database.protect("things")):
        assert (refused(update), refused(delete)) == (True, True)
        assert not refused("INSERT INTO things (size) VALUES (3)")
    assert (refused(update), refused(delete)) == (False, False)


def test_only_some_rows_and_one_kind_of_change_can_be_protected() -> None:
    changes = database.protect("things", "OLD.size = 1", "UPDATE OF size")
    deletions = database.protect("things", "OLD.size = 2", "DELETE")
    with done(changes), done(deletions):
        assert refused("UPDATE things SET size = 3 WHERE size = 1")
        assert not refused("UPDATE things SET size = 3 WHERE size = 2")
        assert not refused("DELETE FROM things WHERE size = 1")
        assert refused("DELETE FROM things WHERE size = 2")


def protection() -> list[tuple[object, ...]]:
    return ask("SELECT relrowsecurity FROM pg_class WHERE relname = 'things'") + ask(
        "SELECT policyname FROM pg_policies WHERE tablename = 'things'"
    )


def test_a_separated_table_has_a_rule_until_the_step_is_undone() -> None:
    with done(lock.separate("things")):
        assert protection() == [(True,), ("open_project",)]
    assert protection() == [(False,)]


def test_a_finder_names_the_project_until_the_step_is_undone() -> None:
    query = "SELECT project_id FROM things WHERE size = wanted"
    with done(lock.finder("project_of_thing", "wanted int", query)):
        assert ask("SELECT project_of_thing(2)") == [(PROJECT,)]
    assert ask("SELECT count(*) FROM pg_proc WHERE proname = 'project_of_thing'") == [(0,)]
