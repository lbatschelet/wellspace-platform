"""Files that participants add to their answers."""

import os
from collections.abc import Callable
from contextlib import nullcontext
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.utils import timezone
from pytest_django.fixtures import Settings

from tests.test_lock import in_request
from tests.world import World
from wellspace.common.errors import NotFoundError, RefusedError
from wellspace.files import contract as files
from wellspace.files import disk, services
from wellspace.files.models import File
from wellspace.projects import contract as projects

VISIT = uuid4()
Commit = Callable[..., Any]


@pytest.fixture(autouse=True)
def roomy(monkeypatch: pytest.MonkeyPatch) -> None:
    """The computer that runs the tests may have less room than a server."""
    monkeypatch.setattr(disk, "free", lambda: 20 * services.GB)


def send(world: World, content: bytes = b"photo", number: UUID | None = None, **changes: Any) -> UUID:
    number = number or uuid4()
    purpose = files.Purpose(world.project.id, VISIT, "look")
    upload = SimpleUploadedFile("x", content)
    files.receive(number, replace(purpose, **changes), files.Kind.PHOTO, upload)
    return number


def on_disk() -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in disk.incoming().glob("*")}


def refusal(work: Callable[[], object]) -> str:
    with pytest.raises(RefusedError) as caught:
        work()
    [problem] = caught.value.problems
    return problem.code


@pytest.mark.promise("K1")
def test_the_same_file_sent_twice_is_stored_once(world: World) -> None:
    number = send(world)
    assert send(world, number=number) == number
    assert on_disk() == {str(number): b"photo"}
    row = File.objects.get()
    assert (row.visit, row.question, row.kind, row.state) == (VISIT, "look", "photo", "arrived")
    assert (row.bytes, row.submission, row.project_id) == (5, None, world.project.id)


@pytest.mark.promise("K1")
@pytest.mark.parametrize("change", [{"content": b"other"}, {"question": "else"}])
def test_the_same_number_for_something_else_is_refused(world: World, change: dict[str, Any]) -> None:
    number = send(world)
    assert refusal(lambda: send(world, number=number, **change)) == "another_file"
    assert on_disk() == {str(number): b"photo"}


@pytest.mark.promise("K1")
def test_a_file_never_answers_to_another_visit(world: World) -> None:
    number = send(world)
    with pytest.raises(NotFoundError):
        send(world, number=number, visit=uuid4())


@pytest.mark.promise("K1")
def test_sending_again_works_also_when_there_is_no_room_any_more(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    number = send(world)
    monkeypatch.setattr(services, "MOST_PER_VISIT", 1)
    assert send(world, number=number) == number


@pytest.mark.promise("K1")
@pytest.mark.parametrize(
    ("twin", "outcome"),
    [
        ({}, None),
        ({"content": b"other"}, RefusedError),
        ({"question": "else"}, RefusedError),
        ({"visit": uuid4()}, NotFoundError),
    ],
)
def test_two_at_the_same_moment(
    world: World, monkeypatch: pytest.MonkeyPatch, twin: dict[str, Any], outcome: type[Exception] | None
) -> None:
    """The other one arrives after the first look, just before this one is stored."""
    number = uuid4()
    check = services._check_space

    def meanwhile(purpose: files.Purpose, size: int) -> None:
        monkeypatch.setattr(services, "_check_space", check)
        send(world, number=number, **twin)

    monkeypatch.setattr(services, "_check_space", meanwhile)
    with pytest.raises(outcome) if outcome else nullcontext():
        send(world, number=number)
    assert on_disk() == {str(number): twin.get("content", b"photo")}
    assert File.objects.count() == 1


@pytest.mark.promise("K1")
def test_a_number_of_another_project_looks_unknown(world: World) -> None:
    """The lock of the database hides the row, so only the insert notices."""
    number = send(world)
    other = projects.create(world.owner, "Bern").project.id

    def work() -> None:
        projects.access(world.owner, other)
        with pytest.raises(NotFoundError):
            send(world, number=number, project=other)

    in_request(work)
    assert on_disk() == {str(number): b"photo"}


@pytest.mark.promise("K3")
def test_an_answer_gets_all_its_files_or_none(world: World) -> None:
    first, second, answer = send(world), send(world), uuid4()
    lost = refusal(lambda: attempt([first, uuid4()], answer))
    assert lost == "file_missing"
    assert not File.objects.exclude(submission=None).exists()
    files.claim(answer, VISIT, "look", [first, second])
    assert File.objects.filter(submission=answer).count() == 2


def attempt(numbers: list[UUID], answer: UUID, visit: UUID = VISIT, question: str = "look") -> None:
    with transaction.atomic():
        files.claim(answer, visit, question, numbers)


@pytest.mark.promise("K3")
def test_a_file_belongs_to_one_answer_of_its_visit_and_question(world: World) -> None:
    number = send(world)
    assert refusal(lambda: attempt([number], uuid4(), visit=uuid4())) == "file_missing"
    assert refusal(lambda: attempt([number], uuid4(), question="else")) == "file_missing"
    attempt([number], uuid4())
    with pytest.raises(RefusedError) as caught:
        attempt([number], uuid4())
    assert caught.value.problems[0].where == "answers.look"


@pytest.mark.promise("K9")
def test_the_files_of_an_answer_go_with_it(world: World, django_capture_on_commit_callbacks: Commit) -> None:
    gone, stays, answer = send(world), send(world), uuid4()
    files.claim(answer, VISIT, "look", [gone])
    with django_capture_on_commit_callbacks() as later:
        files.forget([answer])
    assert [row.pk for row in File.objects.all()] == [stays]
    assert len(on_disk()) == 2, "The database may still change its mind"
    for work in later:
        work()
    assert set(on_disk()) == {str(stays)}


def aged(path: Path, hours: float) -> None:
    then = (timezone.now() - timedelta(hours=hours)).timestamp()
    os.utime(path, (then, then))


@pytest.mark.promise("K10")
def test_only_files_without_an_answer_are_deleted_after_a_day(
    world: World, django_capture_on_commit_callbacks: Commit
) -> None:
    _, answered, new = send(world), send(world), send(world)
    files.claim(uuid4(), VISIT, "look", [answered])
    late, early = (timezone.now() - timedelta(hours=hours) for hours in (24.1, 23.9))
    File.objects.exclude(pk=new).update(created_at=late)
    File.objects.filter(pk=new).update(created_at=early)
    with django_capture_on_commit_callbacks(execute=True):
        files.sweep()
    assert set(on_disk()) == {str(answered), str(new)}


@pytest.mark.promise("K10")
def test_what_a_crash_left_is_deleted_after_a_day(world: World) -> None:
    known = disk.incoming() / str(send(world))
    left, writing = disk.incoming() / f"{uuid4()}.part", disk.incoming() / f"{uuid4()}.part"
    for path, hours in ((left, 24.1), (writing, 23.9), (known, 24.1)):
        path.touch()
        aged(path, hours)
    files.sweep()
    assert set(on_disk()) == {known.name, writing.name}


@pytest.mark.promise("K12")
@pytest.mark.parametrize(
    ("limit", "value", "code"),
    [
        ("LARGEST", {files.Kind.PHOTO: 5}, "upload_too_large"),
        ("MOST_PER_VISIT", 1, "too_many_files"),
        ("MOST_BYTES_PER_VISIT", 11, "too_many_files"),
        ("MOST_BYTES_WAITING", 11, "no_space"),
        ("MOST_BYTES_PER_PROJECT", 11, "no_space"),
        ("KEPT_FREE", 20 * services.GB - 6, "no_space"),
    ],
)
def test_what_does_not_fit_is_refused(
    world: World, monkeypatch: pytest.MonkeyPatch, limit: str, value: Any, code: str
) -> None:
    before = send(world)
    monkeypatch.setattr(services, limit, value)
    assert refusal(lambda: send(world, b"larger!")) == code
    assert set(on_disk()) == {str(before)}
    assert File.objects.count() == 1


@pytest.mark.promise("K12")
@pytest.mark.parametrize("count", [1, 2])
def test_exactly_the_limit_still_fits(world: World, monkeypatch: pytest.MonkeyPatch, count: int) -> None:
    for name in ("MOST_BYTES_PER_VISIT", "MOST_BYTES_WAITING", "MOST_BYTES_PER_PROJECT"):
        monkeypatch.setattr(services, name, count)
    monkeypatch.setattr(services, "MOST_PER_VISIT", count)
    monkeypatch.setattr(services, "KEPT_FREE", 20 * services.GB - 1)
    monkeypatch.setattr(services, "LARGEST", {files.Kind.PHOTO: 1})
    for _ in range(count):
        send(world, b"x")
    assert File.objects.count() == count


@pytest.mark.promise("K12")
def test_an_empty_file_is_refused(world: World) -> None:
    assert refusal(lambda: send(world, b"")) == "upload_too_large"


@pytest.mark.promise("K14")
def test_erasing_a_project_leaves_no_file_of_it(
    world: World, django_capture_on_commit_callbacks: Commit
) -> None:
    other = projects.create(world.owner, "Bern")
    send(world)
    stays = send(world, project=other.project.id)
    with django_capture_on_commit_callbacks(execute=True):
        files.erase(world.project.id)
    assert set(on_disk()) == {str(stays)}
    assert [row.pk for row in File.objects.all()] == [stays]


def test_the_free_room_is_that_of_the_disk(
    monkeypatch: pytest.MonkeyPatch, settings: Settings, tmp_path: Path
) -> None:
    monkeypatch.undo()
    settings.DATA = tmp_path / "not" / "there yet"
    assert disk.free() > 0
    assert disk.free() > 0


def test_a_file_that_is_gone_already_can_be_deleted() -> None:
    disk.delete(uuid4())


def test_older_means_older(world: World) -> None:
    path = disk.incoming() / str(send(world))
    os.utime(path, (100, 100))
    assert list(disk.older_than(100)) == []
    assert list(disk.older_than(101)) == [path]
