"""Voice memos of participants. What holds for every file is tested with photos."""

from uuid import UUID, uuid4

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from tests.test_kept_files import CLEAN, everything, helper, see, stored
from tests.world import World
from wellspace.common.errors import RefusedError
from wellspace.files import contract as files
from wellspace.files import disk, services


def arrived(world: World, content: bytes = b"voice") -> UUID:
    """The number of a recording that came with an answer."""
    number, visit = uuid4(), uuid4()
    purpose = files.Purpose(world.project.id, visit, "wish")
    files.receive(number, purpose, files.Kind.VOICE, SimpleUploadedFile("x", content))
    files.claim(uuid4(), visit, "wish", [number])
    return number


@pytest.mark.promise("K6")
def test_a_clean_recording_is_heard_and_what_arrived_is_deleted(world: World) -> None:
    number = arrived(world)
    assert everything() == {f"incoming/{number}.voice"}
    helper(number, ".m4a")
    files.collect_results()
    assert everything() == {f"files/{number}.m4a"}
    assert (stored(number).kind, stored(number).path) == ("voice", disk.kept(number, "voice"))
    reply = see(world, number)
    assert (reply.status_code, reply["Content-Type"]) == (200, "audio/mp4")
    assert reply["Content-Length"] == str(len(CLEAN))


@pytest.mark.promise("K7")
def test_a_copy_of_another_kind_is_not_taken(world: World) -> None:
    number = arrived(world)
    helper(number, ".jpg")
    files.collect_results()
    assert everything() == set()
    assert stored(number).state == "unreadable"


@pytest.mark.promise("K8")
@pytest.mark.django_db(transaction=True)
def test_a_removed_recording_is_gone_from_the_disk(world: World) -> None:
    number = arrived(world)
    helper(number, ".m4a")
    files.collect_results()
    files.remove(world.access, number, "Name")
    assert everything() == set()


@pytest.mark.promise("K12")
def test_a_recording_may_have_six_megabytes(world: World) -> None:
    arrived(world, bytes(6 * services.MB))
    with pytest.raises(RefusedError, match="6 MB"):
        arrived(world, bytes(6 * services.MB + 1))
