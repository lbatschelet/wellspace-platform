"""Work that nobody clicks for, and the files other parts are made from."""

from datetime import timedelta
from uuid import uuid4

import pytest
from django.apps import apps
from django.conf import settings
from django.contrib.sessions.models import Session
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.test import Client
from django.utils import timezone
from pytest_django.fixtures import Settings

from tests.world import Visit, World
from wellspace.accounts import contract as accounts
from wellspace.config import maintenance
from wellspace.config.management.commands.describe_api import description
from wellspace.files import contract as participants_files
from wellspace.files import disk
from wellspace.places import files
from wellspace.places.models import PlaceVersion
from wellspace.projects import contract as projects
from wellspace.projects.models import Project
from wellspace.wording import contract as wording

STAYS = {"User", "Attempts", "StandardText", "StoredReport"}


def rows_of_projects() -> dict[str, int]:
    models = [m for m in apps.get_models() if m.__module__.startswith("wellspace.")]
    return {m.__name__: m._default_manager.count() for m in models if m.__name__ not in STAYS}


@pytest.mark.django_db(transaction=True)
def test_a_deleted_project_is_erased_completely_after_30_days(
    visitor: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = World()
    text = wording.NewText(key="save", language="de", before="", text="Los")
    wording.change_for_project(world.access, [text])
    world.published()
    Visit(visitor).submit()
    version = PlaceVersion.objects.get().pk
    number = uuid4()
    purpose = participants_files.Purpose(world.project.id, uuid4(), "look")
    upload = SimpleUploadedFile("x", b"photo")
    monkeypatch.setattr(disk, "free", lambda: 2**40)
    participants_files.receive(number, purpose, participants_files.Kind.PHOTO, upload)
    projects.delete(world.access)
    call_command("caretaker", "--once")
    assert Project.objects.exists()
    Project.objects.update(deleted_at=timezone.now() - timedelta(days=30, minutes=1))
    call_command("caretaker", "--once")
    assert set(rows_of_projects().values()) == {0}
    assert not files.finished(version).exists()
    assert not disk.arrived(number, "photo").exists()


@pytest.mark.django_db
def test_an_administrator_gets_a_link_to_set_up_a_passkey(capsys: pytest.CaptureFixture[str]) -> None:
    for _again in range(2):
        call_command("create_administrator", "Lea@example.org", "Lea")
        said, link = capsys.readouterr().out.splitlines()
        lea = accounts.link_for(link.removeprefix(f"{settings.PUBLIC_URL}/studio/access#"))
        assert (lea.email, lea.is_administrator, lea.can_create_projects) == ("lea@example.org", True, True)
        assert said.startswith("lea@example.org is an administrator.")
    assert len(accounts.everybody()) == 1


@pytest.mark.django_db
def test_sessions_that_are_over_are_deleted() -> None:
    for days in (-1, 1):
        expires = timezone.now() + timedelta(days=days)
        Session.objects.create(session_key=str(days), session_data="", expire_date=expires)
    maintenance.daily()
    assert Session.objects.get().session_key == "1"


def test_the_description_of_the_interface_is_up_to_date() -> None:
    current = (settings.CONTRACTS / "openapi.json").read_text()
    assert current == description(), "Run `make api`."


def test_the_pages_are_served(client: Client) -> None:
    for app, addresses in {
        "survey": ["/s/x", "/s/x/bench", "/kiosk/x"],
        "studio": ["/studio", "/studio/a"],
    }.items():
        page = settings.WEB / app / "dist" / "index.html"
        page.parent.mkdir(parents=True)
        page.write_text(app)
        for address in addresses:
            assert client.get(address).content.decode() == app
    assert client.get("/")["Location"] == "/studio"


@pytest.mark.django_db
def test_the_example_can_be_published(
    client: Client, settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    settings.DEBUG = True
    for _again in range(2):
        call_command("demo")
        survey, link = capsys.readouterr().out.splitlines()
        assert survey == f"{settings.PUBLIC_URL}/s/turbinenplatz"
        demo = accounts.link_for(link.removeprefix(f"{settings.PUBLIC_URL}/studio/access#"))
        assert (demo.name, demo.is_administrator, demo.can_create_projects) == ("Demo", True, True)
    # Metres above the sea, or the trees of the map would stand far above the ground.
    assert PlaceVersion.objects.get().task["height"] == 403
    assert client.get("/api/survey/turbinenplatz").status_code == 200


def test_the_example_is_not_for_real_servers(settings: Settings) -> None:
    settings.DEBUG = False
    with pytest.raises(CommandError):
        call_command("demo")
