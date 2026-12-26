"""How the application starts, and the commands for whoever runs it."""

import json
import os
import runpy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from django.apps import apps
from django.contrib.sessions.models import Session
from django.core.management import CommandError, call_command
from django.test import Client
from django.utils import timezone
from pytest_django.fixtures import Settings
from whitenoise import WhiteNoise

from tests.world import PASSWORD
from wellspace.accounts import contract as accounts
from wellspace.config import maintenance
from wellspace.config import settings as ours
from wellspace.config.environment import MissingSettingError
from wellspace.config.management.commands.describe_api import description


def started(monkeypatch: pytest.MonkeyPatch, **changes: str) -> dict[str, Any]:
    """The settings as they would be with this environment."""
    for name in [name for name in os.environ if name.startswith("WELLSPACE_")]:
        monkeypatch.delenv(name)
    for name, value in changes.items():
        monkeypatch.setenv(name, value)
    return runpy.run_path(str(ours.__file__))


def test_a_real_server_does_not_start_without_its_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(MissingSettingError, match="WELLSPACE_SECRET_KEY"):
        started(monkeypatch)
    with pytest.raises(MissingSettingError, match="WELLSPACE_DB_PASSWORD"):
        started(monkeypatch, WELLSPACE_SECRET_KEY="x")


def test_with_https_nothing_travels_unprotected(monkeypatch: pytest.MonkeyPatch) -> None:
    secrets = {"WELLSPACE_SECRET_KEY": "x", "WELLSPACE_DB_PASSWORD": "y"}
    protected = ("SESSION_COOKIE_SECURE", "CSRF_COOKIE_SECURE", "SECURE_HSTS_SECONDS")
    here = started(monkeypatch, **secrets)
    assert not here["DEBUG"]
    assert not any(here[name] for name in protected)
    assert here["SECURE_PROXY_SSL_HEADER"] is None
    real = started(
        monkeypatch, **secrets, WELLSPACE_PUBLIC_URL="https://example.org/", WELLSPACE_BEHIND_PROXY="1"
    )
    assert real["PUBLIC_URL"] == "https://example.org"
    assert all(real[name] for name in protected)
    assert real["SECURE_PROXY_SSL_HEADER"] == ("HTTP_X_FORWARDED_PROTO", "https")


def test_built_files_are_served_and_kept_by_browsers_for_ever(settings: Settings, tmp_path: Path) -> None:
    built = tmp_path / "studio" / "dist" / "assets"
    built.mkdir(parents=True)
    (built / "index-Ab3_x-9Z.js").write_text("1")
    (built / "logo.svg").write_text("2")
    settings.WEB, settings.DEBUG = tmp_path, False
    application = runpy.run_module("wellspace.config.wsgi")["application"]
    assert isinstance(application, WhiteNoise)
    replies = {url: file.get_response("GET", {}) for url, file in application.files.items()}
    rules = {url: dict(reply.headers)["Cache-Control"] for url, reply in replies.items()}
    for reply in replies.values():
        reply.file.close()
    assert "immutable" in rules["/static/studio/assets/index-Ab3_x-9Z.js"]
    assert "immutable" not in rules["/static/studio/assets/logo.svg"]


@pytest.mark.django_db
def test_an_administrator_is_created_or_named(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("getpass.getpass", lambda: "short")
    with pytest.raises(CommandError, match="password"):
        call_command("create_administrator", "lea@example.org", "Lea")
    assert accounts.find("lea@example.org") is None
    lea = accounts.create("lea@example.org", "Lea", PASSWORD, can_create_projects=False)
    assert not lea.is_administrator
    call_command("create_administrator", "lea@example.org", "Lea")
    assert "is an administrator" in capsys.readouterr().out
    found = accounts.find("lea@example.org")
    assert found
    assert found.is_administrator


@pytest.mark.django_db
def test_a_session_can_be_opened_for_one_hour_but_not_for_an_administrator(
    client: Client, capsys: pytest.CaptureFixture[str]
) -> None:
    lea = accounts.create("lea@example.org", "Lea", PASSWORD, can_create_projects=True)
    call_command("open_session", "lea@example.org")
    session = capsys.readouterr().out.strip()
    client.cookies["sessionid"] = session
    assert client.get("/api/studio/projects").status_code == 200
    left = Session.objects.get(pk=session).expire_date - timezone.now()
    assert timedelta(minutes=59) < left <= timedelta(hours=1)
    with pytest.raises(CommandError, match="no such account"):
        call_command("open_session", "nobody@example.org")
    accounts.make_administrator(lea)
    with pytest.raises(CommandError, match="administrators"):
        call_command("open_session", "lea@example.org")


@pytest.mark.django_db(transaction=True)
def test_the_caretaker_goes_on_and_cleans_once_an_hour(monkeypatch: pytest.MonkeyPatch) -> None:
    cleaned: list[int] = []
    pauses = iter([None, None])

    def pause(_: float) -> None:
        if next(pauses, "over") == "over":
            raise KeyboardInterrupt

    monkeypatch.setattr("time.sleep", pause)
    monkeypatch.setattr(maintenance, "daily", lambda: cleaned.append(1))
    with pytest.raises(KeyboardInterrupt):
        call_command("caretaker")
    assert cleaned == [1]


def test_the_description_of_the_interface_is_written(settings: Settings, tmp_path: Path) -> None:
    settings.CONTRACTS = tmp_path
    call_command("describe_api")
    assert json.loads((tmp_path / "openapi.json").read_text()) == json.loads(description())


def test_every_row_has_a_name_for_people_who_look_for_a_fault() -> None:
    day = datetime(2027, 7, 1, tzinfo=UTC)
    ours = [m for m in apps.get_models() if m.__module__.startswith("wellspace.")]
    for model in ours:
        dates = {f.name: day for f in model._meta.fields if f.get_internal_type() == "DateTimeField"}
        name = str(model(**dates))
        assert " object (" not in name
    assert len(ours) > 10
