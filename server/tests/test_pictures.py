"""Pictures that a project shows to participants, such as logos."""

from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from tests.test_files import aged, refusal
from tests.test_kept_files import helper
from tests.world import World, codes, document, read_to_the_end, send
from wellspace.common.errors import NotAllowedError, NotFoundError, RefusedError
from wellspace.files import contract as files
from wellspace.files import disk, pictures, services
from wellspace.files.models import File, Picture
from wellspace.projects import contract as projects
from wellspace.surveys import contract as surveys
from wellspace.surveys.models import Survey

NAME = {"de": "Universität Bern", "en": "University of Bern"}


def add(world: World, content: bytes = b"logo") -> UUID:
    return files.add_picture(world.access, SimpleUploadedFile("logo.png", content)).id


def ready(world: World) -> UUID:
    number = add(world)
    helper(number, ".webp")
    files.collect_results()
    return number


def state(number: UUID) -> str:
    return Picture.objects.get(pk=number).state


def get(client: Client, number: UUID) -> Any:
    reply: Any = client.get(f"/pictures/{number}")
    reply.whole = read_to_the_end(reply)
    return reply


@pytest.mark.promise("K17")
def test_a_picture_is_seen_only_once_it_was_cleaned(world: World) -> None:
    client = world.client(world.owner)
    upload = {"file": SimpleUploadedFile("logo.png", b"logo")}
    reply = client.post(world.url("/pictures"), upload)
    assert reply.status_code == 201
    sent = reply.json()
    number = UUID(sent["id"])
    assert sent == {"id": str(number), "state": "arrived", "url": f"/pictures/{number}"}
    assert disk.arrived(number, "picture").read_bytes() == b"logo"
    assert Picture.objects.get().bytes == 4
    assert get(client, number).status_code == 404
    helper(number, ".webp")
    files.collect_results()
    assert not disk.arrived(number, "picture").exists()
    assert client.get(world.url(f"/pictures/{number}")).json()["state"] == "ready"
    seen = get(client, number)
    assert (seen.status_code, seen.whole) == (200, b"clean copy")
    assert (seen["Content-Type"], seen["X-Content-Type-Options"]) == ("image/webp", "nosniff")
    assert seen["Cache-Control"] == "private, max-age=31536000, immutable"
    [change] = projects.changes(world.access, slice(0, 1))[0]
    assert (change.action, change.subject) == ("picture.added", str(number))


@pytest.mark.promise("K17")
def test_the_same_picture_again_gets_another_number(world: World) -> None:
    assert add(world) != add(world)


@pytest.mark.promise("K17")
def test_what_is_no_picture_is_unreadable(world: World) -> None:
    number, other = add(world), add(world)
    helper(number, ".unreadable", b"")
    # Not even a clean copy of another kind.
    helper(other, ".jpg")
    files.collect_results()
    assert (state(number), state(other)) == ("unreadable", "unreadable")
    assert files.ready_pictures(world.project.id, [number, other]) == set()


def test_a_project_has_several_pictures(world: World) -> None:
    first, second, third = ready(world), ready(world), add(world)
    assert [files.picture(world.access, number).id for number in (first, second)] == [first, second]
    assert files.ready_pictures(world.project.id, [second, third]) == {second}
    assert files.unlock_picture(second) == world.project.id


def test_only_owners_add_pictures_and_only_members_ask_for_them(world: World) -> None:
    number = add(world)
    rita = projects.access(world.member("Rita", "reviewer"), world.project.id)
    with pytest.raises(NotAllowedError):
        files.add_picture(rita, SimpleUploadedFile("x", b"x"))
    assert files.picture(rita, number).state == "arrived"
    other = projects.create(world.owner, "Bern")
    with pytest.raises(NotFoundError):
        files.picture(other, number)
    assert files.ready_pictures(other.project.id, [ready(world)]) == set()


@pytest.mark.parametrize("content", [b"", b"larger"])
def test_a_picture_that_is_empty_or_too_large_is_refused(
    world: World, monkeypatch: pytest.MonkeyPatch, content: bytes
) -> None:
    monkeypatch.setattr(pictures, "LARGEST", 5)
    client = world.client(world.owner)
    reply = client.post(world.url("/pictures"), {"file": SimpleUploadedFile("x", content)})
    # Django itself refuses an upload without content.
    assert reply.status_code == 422
    assert refusal(lambda: add(world, content)) == "upload_too_large"
    assert not Picture.objects.exists()
    add(world, b"right")


def test_the_limit_is_said(world: World) -> None:
    with pytest.raises(RefusedError) as refused:
        add(world, b"")
    [problem] = refused.value.problems
    assert (problem.message, problem.where) == ("The file must not be larger than 20 MB.", "file")


def test_pictures_and_files_share_the_room_of_a_project(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    add(world, b"12345")
    File.objects.create(id=uuid4(), project_id=world.project.id, visit=uuid4(), question="q", bytes=5)
    monkeypatch.setattr(services, "MOST_BYTES_PER_PROJECT", 12)
    with pytest.raises(RefusedError) as refused:
        add(world, b"123")
    [problem] = refused.value.problems
    assert (problem.code, problem.where) == ("no_space_for_picture", "file")
    add(world, b"12")


@pytest.mark.promise("K14")
@pytest.mark.django_db(transaction=True)
def test_erasing_a_project_leaves_no_picture_of_it(world: World) -> None:
    mine = ready(world)
    first = world.access
    world.access = projects.create(world.owner, "Bern")
    other = ready(world)
    files.erase(first.project.id)
    assert not disk.kept(mine, "picture").exists()
    assert disk.kept(other, "picture").exists()
    assert [row.pk for row in Picture.objects.all()] == [other]


@pytest.mark.promise("K7")
def test_pictures_stay_and_those_that_got_lost_end_as_unreadable(world: World) -> None:
    kept, lost, new = ready(world), add(world), add(world)
    Picture.objects.exclude(pk=new).update(created_at=timezone.now() - timedelta(hours=24.1))
    aged(disk.kept(kept, "picture"), 24.1)
    for number in (lost, new):
        disk.arrived(number, "picture").unlink()
    files.sweep()
    assert (state(kept), state(lost), state(new)) == ("ready", "unreadable", "arrived")
    assert disk.kept(kept, "picture").exists()


@pytest.mark.django_db(transaction=True)
def test_the_caretaker_takes_pictures_over(world: World) -> None:
    number = add(world)
    helper(number, ".webp")
    call_command("caretaker", "--once")
    assert state(number) == "ready"


@pytest.mark.promise("S12")
def test_a_picture_is_public_only_through_a_survey_that_shows_it(world: World, visitor: Client) -> None:
    number, unused = ready(world), ready(world)
    survey = world.draft(logos=[{"picture": str(number), "name": NAME}])
    stranger, rita = world.client(world.person("Stranger")), world.client(world.member("Rita", "reviewer"))
    assert [get(client, number).status_code for client in (visitor, stranger, rita)] == [404, 404, 200]
    surveys.publish(world.access, survey.id, survey.revision)
    seen = get(visitor, number)
    assert (seen.status_code, seen["Cache-Control"]) == (200, "public, max-age=31536000, immutable")
    assert get(visitor, unused).status_code == 404
    assert visitor.get("/api/survey/hitze").json()["logos"] == [{"url": f"/pictures/{number}", "name": NAME}]
    surveys.set_open(world.access, survey.id, is_open=False)
    assert get(visitor, number).status_code == 200, "for one more hour"
    Survey.objects.update(closed_at=timezone.now() - timedelta(hours=2))
    assert get(visitor, number).status_code == 404


def test_a_picture_that_does_not_exist_is_not_found(world: World, visitor: Client) -> None:
    assert get(visitor, uuid4()).status_code == 404
    number = ready(world)
    disk.kept(number, "picture").unlink()
    assert get(world.client(world.owner), number).status_code == 404


@pytest.mark.promise("S13")
def test_publishing_waits_for_every_picture(world: World) -> None:
    waiting, there = add(world), ready(world)
    logos = [{"picture": str(there), "name": NAME}, {"picture": str(waiting), "name": {"de": "Stadt"}}]
    survey = world.draft(logos=logos)
    client, url = world.client(world.owner), world.url(f"/surveys/{survey.id}")
    found = client.get(f"{url}/problems").json()["problems"]
    assert [(problem["code"], problem["where"]) for problem in found] == [
        ("text_missing", "logos.2.name.en"),
        ("picture_not_ready", "logos.2"),
    ]
    assert codes(send(client, "POST", f"{url}/publish", {"revision": 1})) == {
        "text_missing",
        "picture_not_ready",
    }
    helper(waiting, ".webp")
    files.collect_results()
    logos[1]["name"] = NAME
    changed = surveys.SurveyDocument.model_validate(document(place=survey.document.place, logos=logos))
    assert surveys.save_draft(world.access, survey.id, 1, changed).document.pictures() == [there, waiting]
    assert surveys.publish(world.access, survey.id, 2).open
