"""What people deleted stays deleted, also when an older backup is restored."""

import io
from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from tests.world import Visit, World
from wellspace.answers import contract as answers
from wellspace.answers.models import Answer, Submission
from wellspace.config import gone
from wellspace.files.models import File
from wellspace.projects import contract as projects
from wellspace.projects.models import Project


def listed() -> str:
    out = io.StringIO()
    call_command("gone", stdout=out)
    return out.getvalue()


@pytest.fixture
def survey(world: World) -> None:
    world.published()


@pytest.mark.promise("N12")
def test_a_withdrawn_answer_does_not_come_back(
    world: World, survey: None, visitor: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    kept, taken = Visit(visitor), Visit(visitor)
    kept.submit()
    taken.submit()
    # The older backup still has the answer. The list comes from a newer one, and knows more than the older.
    text = f"submission {taken.last}\nsubmission {uuid4()}\n"
    monkeypatch.setattr("sys.stdin", io.StringIO(text))
    call_command("gone", "--delete-again")
    assert set(answers.withdrawn()) == {taken.last}
    row = Submission.objects.get(pk=taken.last)
    assert (row.e, row.n, row.h) == (None, None, None)
    assert set(Answer.objects.values_list("submission_id", flat=True)) == {kept.last}
    at = row.withdrawn_at
    gone.delete_again(io.StringIO(text))
    row.refresh_from_db()
    assert row.withdrawn_at == at


@pytest.mark.promise("H10")
def test_a_deleted_project_does_not_come_back(world: World) -> None:
    other = projects.create(world.owner, "Bern")
    projects.delete(world.access)
    [at] = projects.all_deleted().values()
    text = listed()
    Project.objects.update(deleted_at=None)
    gone.delete_again(text.splitlines())
    assert projects.all_deleted() == {world.project.id: at}
    assert [found.project.id for found in projects.of(world.owner)] == [other.project.id]


@pytest.mark.promise("H10")
def test_the_thirty_days_do_not_start_again(world: World) -> None:
    long_ago = timezone.now() - timedelta(days=31)
    gone.delete_again([f"project {world.project.id} {long_ago.isoformat()}"])
    assert projects.expired() == [world.project.id]


def test_the_list_names_numbers_and_nothing_else(world: World, survey: None, visitor: Client) -> None:
    assert listed() == ""
    visits = [Visit(visitor) for _ in range(3)]
    for visit in visits:
        visit.submit()
    for visit in visits[:2]:
        visit.withdraw()
    File.objects.create(
        id=visits[2].last, project_id=world.project.id, visit=uuid4(), bytes=0, state="removed"
    )
    projects.delete(world.access)
    [at] = projects.all_deleted().values()
    first, second = sorted(str(visit.last) for visit in visits[:2])
    assert listed().splitlines() == [
        f"submission {first}", f"submission {second}", f"file {visits[2].last}",
        f"project {world.project.id} {at.isoformat()}",
    ]  # fmt: skip


def test_a_damaged_list_changes_nothing(world: World, survey: None, visitor: Client) -> None:
    visit = Visit(visitor)
    visit.submit()
    with pytest.raises(ValueError, match="Not a line of this list: 'visit 1'"):
        gone.delete_again([f"submission {visit.last}", "visit 1"])
    assert answers.withdrawn() == []
