"""The second lock: the database itself keeps projects apart, even from code that forgets to ask."""

from collections.abc import Callable, Iterator
from typing import Any
from uuid import uuid4

import pytest
from django.apps import apps
from django.core.management import call_command
from django.db import ProgrammingError, connection, transaction
from django.http import HttpResponse
from django.test import Client, RequestFactory

from tests.world import INSIDE, Visit, World
from wellspace.answers.models import Answer, SetAside, Submission
from wellspace.answers.models import Visit as VisitRow
from wellspace.common.lock import SERVER, OneProjectPerRequest
from wellspace.files.models import File, Picture
from wellspace.places.models import Place, PlaceVersion
from wellspace.projects import contract as projects
from wellspace.projects.models import Change
from wellspace.surveys import contract as surveys
from wellspace.surveys.models import Survey, SurveyVersion
from wellspace.wording import contract as wording
from wellspace.wording.models import ProjectText

LOCKED: list[Any] = [
    Place,
    PlaceVersion,
    Survey,
    SurveyVersion,
    VisitRow,
    Submission,
    Answer,
    SetAside,
    Change,
    ProjectText,
    File,
    Picture,
]
# People belong to several projects, invitations and links are found by their secret alone, the standard
# texts are for everybody, and reports come from anybody.
OPEN = {
    "accounts_user",
    "accounts_passkey",
    "accounts_accesslink",
    "common_attempts",
    "django_content_type",
    "auth_permission",
    "auth_group",
    "auth_group_permissions",
    "django_session",
    "projects_project",
    "projects_membership",
    "projects_invitation",
    "wording_standardtext",
    "reports_storedreport",
}


def in_request(work: Callable[[], Any]) -> Any:
    """Runs code the way a request does."""
    found = []

    def view(_request: object) -> HttpResponse:
        found.append(work())
        return HttpResponse()

    OneProjectPerRequest(view)(RequestFactory().get("/"))
    return found[0]


def counts() -> list[int]:
    return [model.objects.count() for model in LOCKED]


@pytest.fixture
def two(world: World, visitor: Client) -> World:
    """A project with something in every table, beside another one with the same."""
    for key in ("hitze", "laerm"):
        world.access = projects.create(world.owner, key)
        world.project = world.access.project
        text = wording.NewText(key="save", language="de", before="", text="Los")
        wording.change_for_project(world.access, [text])
        world.published(key)
        visit = Visit(visitor, key)
        assert visit.submit(position=INSIDE).status_code == 200
        File.objects.create(
            id=uuid4(), project_id=world.project.id, visit=visit.data["id"], question="look", bytes=1
        )
        Picture.objects.create(project_id=world.project.id, bytes=1)
        client = world.client(world.owner)
        survey = Survey.objects.get(key=key)
        body = {"submissions": [str(visit.last)], "reason": "Test"}
        url = world.url(f"/surveys/{survey.pk}/submissions/set-aside")
        assert client.post(url, body, content_type="application/json").status_code == 204
    return world


@pytest.mark.promise("B2")
def test_every_table_is_locked_or_known_to_be_open(db: None) -> None:
    tables = {model._meta.db_table for model in apps.get_models(include_auto_created=True)}
    with connection.cursor() as cursor:
        cursor.execute("SELECT relname FROM pg_class WHERE relrowsecurity")
        # Only tables this version knows: the database may already be prepared for the next one.
        locked = {name for (name,) in cursor.fetchall()} & tables
    assert locked == {model._meta.db_table for model in LOCKED}
    assert tables - locked == OPEN


@pytest.mark.promise("B2")
def test_a_request_sees_nothing_before_a_project_is_open(two: World) -> None:
    assert all(counts())
    assert not any(in_request(counts))


@pytest.mark.promise("B2")
def test_a_request_sees_only_the_open_project_even_without_a_filter(two: World) -> None:
    def work() -> tuple[list[int], set[Any]]:
        projects.access(two.owner, two.project.id)
        return counts(), set(Survey.objects.values_list("key", flat=True))

    seen, keys = in_request(work)
    assert keys == {"laerm"}
    assert all(0 < one < everything for one, everything in zip(seen, counts(), strict=True))


@pytest.mark.promise("A5")
def test_a_participant_is_let_into_the_project_of_the_survey_only(two: World) -> None:
    def work() -> set[Any]:
        surveys.for_participants("hitze")
        return set(Survey.objects.values_list("key", flat=True))

    assert in_request(work) == {"hitze"}


@pytest.mark.promise("B2")
def test_other_projects_cannot_be_written_to(two: World) -> None:
    other = Survey.objects.get(key="hitze")

    def change() -> int:
        projects.access(two.owner, two.project.id)
        return Survey.objects.all().update(revision=99)

    assert in_request(change) == 1
    other.refresh_from_db()
    assert other.revision != 99

    def add() -> None:
        projects.access(two.owner, two.project.id)
        with transaction.atomic():
            Place.objects.create(project_id=other.project.id, name="Smuggled")

    with pytest.raises(ProgrammingError, match="row-level security"):
        in_request(add)


@pytest.mark.promise("B2")
def test_a_request_cannot_take_the_lock_away(world: World) -> None:
    def work() -> None:
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("ALTER TABLE surveys_survey DISABLE ROW LEVEL SECURITY")

    with pytest.raises(ProgrammingError, match="must be owner"):
        in_request(work)


@pytest.mark.promise("B2")
def test_the_next_request_starts_closed(two: World) -> None:
    in_request(lambda: projects.access(two.owner, two.project.id))
    assert not any(in_request(counts))
    assert all(counts()), "outside of requests, housekeeping sees everything"


@pytest.fixture
def as_server(two: World) -> Iterator[World]:
    """Signed in to the database as the application on a real server."""
    for _start in range(2):
        call_command("admit_server")
    with connection.cursor() as cursor:
        cursor.execute("SET SESSION AUTHORIZATION wellspace_server")
        yield two
        cursor.execute("RESET SESSION AUTHORIZATION")


@pytest.mark.promise("B2")
def test_the_application_answers_requests_without_owning_the_database(as_server: World) -> None:
    seen = in_request(lambda: (projects.access(as_server.owner, as_server.project.id), counts())[1])
    assert all(seen)
    assert not any(counts()), "outside of requests, it does not see all projects either"


@pytest.mark.promise("B2")
@pytest.mark.parametrize(
    "trick",
    [
        "SET ROLE wellspace",
        "ALTER TABLE surveys_survey DISABLE ROW LEVEL SECURITY",
        "COPY answers_answer TO PROGRAM 'cat'",
    ],
)
def test_tricking_the_application_does_not_open_the_database(as_server: World, trick: str) -> None:
    with pytest.raises(ProgrammingError), transaction.atomic(), connection.cursor() as cursor:
        cursor.execute(trick)


@pytest.mark.promise("B2")
def test_the_application_signs_in_with_a_password_of_its_own(as_server: World) -> None:
    with connection.cursor() as cursor:
        cursor.execute("RESET SESSION AUTHORIZATION")
        cursor.execute(
            "SELECT rolsuper, rolbypassrls, rolpassword FROM pg_authid WHERE rolname = %s", [SERVER]
        )
        is_all_powerful, sees_everything, password = cursor.fetchone()
    assert (is_all_powerful, sees_everything) == (False, False)
    assert password.startswith("SCRAM-SHA-256$")
