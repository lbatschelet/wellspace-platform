"""Photos and recordings of participants in the download."""

import io
import zipfile
from typing import Any
from uuid import UUID

import pytest
from django.test import Client

from tests.test_f_download import unpack
from tests.test_kept_files import CLEAN, cleaned, helper, see, stored, with_photo
from tests.test_photo_answers import asking_for_a_photo
from tests.world import World
from wellspace.answers import contract as answers
from wellspace.common.errors import NotAllowedError
from wellspace.export.contract import download
from wellspace.files import contract as files
from wellspace.files import disk
from wellspace.files.models import File
from wellspace.projects import contract as projects
from wellspace.surveys import contract as surveys


@pytest.fixture
def survey(world: World) -> surveys.Version:
    return asking_for_a_photo(world)


def files_in(world: World, survey_id: UUID, shelf: answers.Shelf = "all") -> dict[str, bytes]:
    content = b"".join(download(world.access, survey_id, shelf, with_files=True).content)
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        return {name: archive.read(name) for name in archive.namelist() if name.startswith("files/")}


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
    assert files_in(world, survey.survey) == {f"files/{visit.last}_view.jpg": CLEAN}
    assert files_in(world, survey.survey, "set_aside") == {f"files/{test_run.last}_view.jpg": CLEAN}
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
    url = world.url(f"/surveys/{survey.survey}/download?files=true")
    reply: Any = world.client(world.owner).get(url)
    disk.kept(vanishes, "photo").unlink()
    with django_assert_num_queries(0):
        content = b"".join(reply.streaming_content)
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        assert archive.namelist() == [
            "wellspace-hitze-submissions.csv", "wellspace-hitze-answers.csv", "wellspace-hitze-codebook.csv",
            f"files/{visits[0][0].last}_view.jpg", "wellspace-hitze-files.csv",
        ]  # fmt: skip
        lines = archive.read("wellspace-hitze-files.csv").decode("utf-8-sig").splitlines()
    at = stored(removed).removed_at
    assert at
    expected = [
        (ready, f"files/{visits[0][0].last}_view.jpg", "ready", ""),
        (removed, "", "removed", at.strftime("%Y-%m-%dT%H:%M:%S+00:00")),
        (vanishes, "", "ready", ""),
        (waits, "", "arrived", ""),
    ]
    assert lines[0] == "id,question_key,kind,number,file,state,removed_at_utc"
    assert lines[1:] == [
        f"{visit.last},view,photo,{number},{file},{state},{when}"
        for (visit, _), (number, file, state, when) in zip(visits, expected, strict=True)
    ]
    recorded, _ = projects.changes(world.access, slice(0, 1))
    assert [change.details for change in recorded] == [{"selection": "all", "files": True}]


def test_a_recording_keeps_its_own_ending(world: World, survey: surveys.Version, visitor: Client) -> None:
    visit, number = with_photo(visitor)
    File.objects.filter(pk=number).update(kind=files.Kind.VOICE)
    helper(number, ".m4a")
    files.collect_results()
    assert files_in(world, survey.survey) == {f"files/{visit.last}_view.m4a": CLEAN}


def test_photos_come_only_if_an_owner_asks_for_them(
    world: World, survey: surveys.Version, visitor: Client
) -> None:
    cleaned(with_photo(visitor)[1])
    assert set(unpack(world, survey.survey)) == {"submissions", "answers", "codebook"}
    rita = projects.access(world.member("Rita", "reviewer"), world.project.id)
    download(rita, survey.survey)
    with pytest.raises(NotAllowedError):
        download(rita, survey.survey, with_files=True)
