"""What becomes of photos after they arrived. The helper that cleans them is played by `helper`."""

import io
import os
import zipfile
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from tests.test_f_download import unpack
from tests.test_gone import listed
from tests.test_photo_answers import asking_for_a_photo, seen
from tests.world import Visit, World, codes, read_to_the_end, send
from wellspace.answers import contract as answers
from wellspace.common.errors import NotAllowedError, NotFoundError
from wellspace.config import gone
from wellspace.export.contract import download
from wellspace.files import contract as files
from wellspace.files import disk, kept
from wellspace.files.models import File
from wellspace.projects import contract as projects
from wellspace.surveys import contract as surveys

CLEAN = b"clean copy"


@pytest.fixture
def survey(world: World) -> surveys.Version:
    return asking_for_a_photo(world)


@pytest.fixture
def photo(survey: surveys.Version, visitor: Client) -> UUID:
    """The number of a photo that came with an answer."""
    return with_photo(visitor)[1]


def with_photo(visitor: Client) -> tuple[Visit, UUID]:
    visit, number = Visit(visitor), uuid4()
    assert visit.file("view", number).status_code == 204
    assert visit.submit(view=seen(number, "Ein Baum")).status_code == 200
    return visit, number


def helper(number: object, ending: str = ".jpg", content: bytes = CLEAN) -> None:
    disk.cleaned().mkdir(parents=True, exist_ok=True)
    (disk.cleaned() / f"{number}{ending}").write_bytes(content)


def cleaned(number: UUID) -> None:
    helper(number)
    files.collect_results()


def everything() -> set[str]:
    """All files of participants, wherever they lie."""
    folders = (disk.incoming(), disk.cleaned(), disk.kept(uuid4()).parent)
    return {f"{folder.name}/{path.name}" for folder in folders for path in folder.glob("*")}


def stored(number: UUID) -> files.Stored:
    row = File.objects.get(pk=number)
    assert row.submission
    [found] = files.of([row.submission])
    return found


def see(world: World, number: UUID, person: Any = None) -> Any:
    reply: Any = world.client(person or world.owner).get(world.url(f"/files/{number}"))
    read_to_the_end(reply)
    return reply


@pytest.mark.promise("K6")
def test_only_the_clean_copy_is_seen_and_what_arrived_is_deleted(world: World, photo: UUID) -> None:
    assert see(world, photo).status_code == 404
    assert (stored(photo).state, stored(photo).path) == ("arrived", None)
    helper(photo, ".part")
    files.collect_results()
    assert stored(photo).state == "arrived"
    cleaned(photo)
    assert everything() == {f"cleaned/{photo}.part", f"files/{photo}.jpg"}
    row = File.objects.get()
    assert (row.state, row.bytes) == ("ready", len(CLEAN))
    assert stored(photo).path == disk.kept(photo)
    assert disk.kept(photo).read_bytes() == CLEAN
    reply = see(world, photo)
    assert reply["Content-Length"] == str(len(CLEAN))
    assert (reply["Content-Type"], reply["Cache-Control"]) == ("image/jpeg", "no-store")
    assert reply["X-Content-Type-Options"] == "nosniff"


@pytest.mark.promise("K6")
def test_only_members_see_a_photo_and_only_with_its_answer(
    world: World, photo: UUID, visitor: Client
) -> None:
    cleaned(photo)
    rita, stranger = world.member("Rita", "reviewer"), world.person("Stranger")
    assert see(world, photo, rita).status_code == 200
    assert see(world, photo, stranger).status_code == 404
    other = projects.create(world.owner, "Bern")
    with pytest.raises(NotFoundError):
        files.locate(other, photo)
    with pytest.raises(NotFoundError):
        files.remove(other, photo, "x")
    alone = uuid4()
    Visit(visitor).file("view", alone)
    cleaned(alone)
    assert see(world, alone).status_code == 404
    with pytest.raises(NotFoundError):
        files.remove(world.access, alone, "x")


def test_nobody_is_looked_up_while_nothing_is_removed(photo: UUID, django_assert_num_queries: Any) -> None:
    submission = File.objects.get(pk=photo).submission
    assert submission
    with django_assert_num_queries(1):
        files.of([submission])


def test_the_folders_are_the_ones_the_helper_gets(settings: Any) -> None:
    exchange = settings.DATA / "exchange"
    assert (disk.incoming(), disk.cleaned()) == (exchange / "incoming", exchange / "cleaned")


def test_a_photo_that_vanished_is_not_there(world: World, photo: UUID) -> None:
    cleaned(photo)
    disk.kept(photo).unlink()
    assert see(world, photo).status_code == 404


@pytest.mark.promise("K7")
@pytest.mark.parametrize("trouble", ["no photo", "too large", "a link"])
def test_what_cannot_be_used_is_unreadable_and_the_answer_stays(
    world: World,
    survey: surveys.Version,
    photo: UUID,
    monkeypatch: pytest.MonkeyPatch,
    trouble: str,
) -> None:
    if trouble == "a link":
        secret = disk.incoming() / "secret"
        secret.write_text("password")
        disk.cleaned().mkdir(parents=True)
        (disk.cleaned() / f"{photo}.jpg").symlink_to(secret)
    elif trouble == "too large":
        monkeypatch.setattr(kept, "LARGEST_COPY", len(CLEAN) - 1)
        helper(photo)
    else:
        helper(photo, ".unreadable", b"")
    files.collect_results()
    assert everything() <= {"incoming/secret"}
    row = File.objects.get()
    assert (row.state, row.bytes) == ("unreadable", 0)
    assert len(answers.submissions(world.access, survey.survey)) == 1


@pytest.mark.promise("K7")
def test_a_link_put_there_after_the_check_is_not_followed(photo: UUID) -> None:
    disk.cleaned().mkdir(parents=True)
    link = disk.cleaned() / f"{photo}.jpg"
    link.symlink_to(disk.incoming() / str(photo))
    with pytest.raises(OSError, match="symbolic links"):
        disk.take_over(link, photo)
    assert not disk.kept(photo).exists()


@pytest.mark.promise("K7")
def test_a_copy_of_exactly_the_largest_size_is_used(photo: UUID, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(kept, "LARGEST_COPY", len(CLEAN))
    cleaned(photo)
    assert stored(photo).state == "ready"


@pytest.mark.promise("K7")
def test_what_was_lost_before_it_was_cleaned_ends_as_unreadable(
    survey: surveys.Version,
    visitor: Client,
) -> None:
    lost, slow, new, ready = (with_photo(visitor)[1] for _ in range(4))
    cleaned(ready)
    File.objects.exclude(pk=new).update(created_at=timezone.now() - timedelta(hours=24.1))
    for number in (lost, new):
        (disk.incoming() / str(number)).unlink()
    files.sweep()
    states = {number: stored(number).state for number in (lost, slow, new, ready)}
    assert states == {lost: "unreadable", slow: "arrived", new: "arrived", ready: "ready"}
    assert File.objects.get(pk=lost).bytes == 0


@pytest.mark.promise("K15")
@pytest.mark.django_db(transaction=True)
def test_a_result_that_comes_too_late_is_thrown_away(
    world: World,
    survey: surveys.Version,
    visitor: Client,
) -> None:
    (visit, taken_back), (_, removed) = with_photo(visitor), with_photo(visitor)
    visit.withdraw()
    files.remove(world.access, removed, "Gesicht")
    for number in (taken_back, removed, uuid4(), "not-a-number", "nor-this"):
        helper(number)
    files.collect_results()
    assert everything() == set()
    assert stored(removed).state == "removed"


@pytest.mark.promise("K8")
@pytest.mark.django_db(transaction=True)
def test_an_owner_removes_a_photo_for_good(world: World, survey: surveys.Version, visitor: Client) -> None:
    (_, photo), (_, other) = with_photo(visitor), with_photo(visitor)
    for number in (photo, other):
        cleaned(number)
    client, url = world.client(world.owner), world.url(f"/files/{photo}/removal")
    assert codes(send(client, "POST", url, {"reason": "  "})) == {"reason_missing"}
    assert send(client, "POST", url, {"reason": " Gesicht "}).status_code == 204
    assert everything() == {f"files/{other}.jpg"}
    assert see(world, photo).status_code == 404
    # Not even while its copy still lies there.
    disk.kept(photo).write_bytes(CLEAN)
    assert see(world, photo).status_code == 404
    disk.kept(photo).unlink()
    # The answer stays as it was, and says what happened.
    found = client.get(world.url(f"/surveys/{survey.survey}/submissions?shelf=all")).json()["items"]
    [shown] = [item for item in found if item["files"][0]["id"] == str(photo)]
    [view] = [answer for answer in shown["answers"] if answer["question"] == "view"]
    assert view["value"] == {"photo": str(photo), "words": "Ein Baum", "lost": False}
    [file] = shown["files"]
    at = file.pop("removed_at")
    assert file == {
        "id": str(photo), "question": "view", "state": "removed", "removed_by": "Olga", "reason": "Gesicht",
    }  # fmt: skip
    # A second time changes nothing, not even the reason.
    send(client, "POST", url, {"reason": "other"})
    assert stored(photo).reason == "Gesicht"
    removed_at = stored(photo).removed_at
    assert removed_at
    assert at[:19] == removed_at.isoformat()[:19]
    recorded, _ = projects.changes(world.access, slice(0, 1))
    assert [(change.action, change.subject, change.details) for change in recorded] == [
        ("file.removed", str(photo), {"reason": "Gesicht"})
    ]
    assert File.objects.get(pk=photo).bytes == 0


@pytest.mark.promise("K8")
def test_reviewers_remove_nothing(world: World, photo: UUID) -> None:
    rita = projects.access(world.member("Rita", "reviewer"), world.project.id)
    with pytest.raises(NotAllowedError):
        files.remove(rita, photo, "x")


@pytest.mark.promise("K8")
@pytest.mark.django_db(transaction=True)
def test_a_removed_photo_does_not_come_back_with_a_backup(
    world: World,
    survey: surveys.Version,
    visitor: Client,
) -> None:
    (_, photo), (_, other) = with_photo(visitor), with_photo(visitor)
    for number in (photo, other):
        cleaned(number)
    files.remove(world.access, photo, "Gesicht")
    text = listed()
    assert text == f"file {photo}\n"
    # The older backup knows the photo as it was before.
    File.objects.filter(pk=photo).update(state="ready", removed_at=None, removed_by=None, reason="")
    disk.kept(photo).write_bytes(CLEAN)
    gone.delete_again(text.splitlines())
    assert everything() == {f"files/{other}.jpg"}
    again = stored(photo)
    assert (again.state, again.removed_by, again.reason) == ("removed", None, None)
    assert again.removed_at
    gone.delete_again(text.splitlines())
    assert stored(photo) == again


@pytest.mark.promise("K8")
def test_a_photo_that_a_crash_left_after_its_removal_goes_too(world: World, photo: UUID) -> None:
    """The disk is cleared after the database. In between the server may stop."""
    cleaned(photo)
    files.remove(world.access, photo, "Gesicht")
    old = (timezone.now() - timedelta(hours=24.1)).timestamp()
    os.utime(disk.kept(photo), (old, old))
    files.sweep()
    assert everything() == set()


def test_what_is_kept_stays_however_old_it_is(photo: UUID) -> None:
    cleaned(photo)
    old = (timezone.now() - timedelta(days=400)).timestamp()
    os.utime(disk.kept(photo), (old, old))
    left = disk.kept(photo).with_suffix(".part")
    left.touch()
    os.utime(left, (old, old))
    files.sweep()
    assert everything() == {f"files/{photo}.jpg"}


@pytest.mark.django_db(transaction=True)
def test_the_caretaker_takes_over_what_the_helper_made(photo: UUID) -> None:
    helper(photo)
    call_command("caretaker", "--once")
    assert stored(photo).state == "ready"


def photos_in(world: World, survey_id: UUID, shelf: answers.Shelf = "all") -> dict[str, bytes]:
    content = b"".join(download(world.access, survey_id, shelf, with_photos=True).content)
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        return {name: archive.read(name) for name in archive.namelist() if name.startswith("photos/")}


@pytest.mark.promise("K16")
def test_photos_of_answers_set_aside_come_only_with_those(
    world: World,
    survey: surveys.Version,
    visitor: Client,
) -> None:
    (visit, first), (test_run, second) = with_photo(visitor), with_photo(visitor)
    for number in (first, second):
        cleaned(number)
    answers.set_aside(world.access, survey.survey, [test_run.last], "Testlauf")
    assert photos_in(world, survey.survey) == {f"photos/{visit.last}_view.jpg": CLEAN}
    assert photos_in(world, survey.survey, "set_aside") == {f"photos/{test_run.last}_view.jpg": CLEAN}
    assert see(world, second).status_code == 200


def test_the_download_says_which_photo_belongs_where(
    world: World,
    survey: surveys.Version,
    visitor: Client,
    django_assert_num_queries: Any,
) -> None:
    visits = [with_photo(visitor) for _ in range(4)]
    (ready, removed, vanishes, waits) = (number for _, number in visits)
    for number in (ready, removed, vanishes):
        cleaned(number)
    files.remove(world.access, removed, "Gesicht")
    url = world.url(f"/surveys/{survey.survey}/download?photos=true")
    reply: Any = world.client(world.owner).get(url)
    disk.kept(vanishes).unlink()
    with django_assert_num_queries(0):
        content = b"".join(reply.streaming_content)
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        assert archive.namelist() == [
            "wellspace-hitze-submissions.csv", "wellspace-hitze-answers.csv", "wellspace-hitze-codebook.csv",
            f"photos/{visits[0][0].last}_view.jpg", "wellspace-hitze-photos.csv",
        ]  # fmt: skip
        lines = archive.read("wellspace-hitze-photos.csv").decode("utf-8-sig").splitlines()
    at = stored(removed).removed_at
    assert at
    expected = [
        (ready, f"photos/{visits[0][0].last}_view.jpg", "ready", ""),
        (removed, "", "removed", at.strftime("%Y-%m-%dT%H:%M:%S+00:00")),
        (vanishes, "", "ready", ""),
        (waits, "", "arrived", ""),
    ]
    assert lines[0] == "id,question_key,photo,file,state,removed_at_utc"
    assert lines[1:] == [
        f"{visit.last},view,{number},{file},{state},{when}"
        for (visit, _), (number, file, state, when) in zip(visits, expected, strict=True)
    ]
    recorded, _ = projects.changes(world.access, slice(0, 1))
    assert [change.details for change in recorded] == [{"selection": "all", "photos": True}]


def test_photos_come_only_if_an_owner_asks_for_them(
    world: World, survey: surveys.Version, photo: UUID
) -> None:
    cleaned(photo)
    assert set(unpack(world, survey.survey)) == {"submissions", "answers", "codebook"}
    rita = projects.access(world.member("Rita", "reviewer"), world.project.id)
    download(rita, survey.survey)
    with pytest.raises(NotAllowedError):
        download(rita, survey.survey, with_photos=True)
