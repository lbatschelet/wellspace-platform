from pathlib import Path

import pytest
from django.test import Client
from pytest_django.fixtures import Settings

from tests.world import World
from wellspace.files import disk, services


@pytest.fixture(autouse=True)
def own_folder(settings: Settings, tmp_path: Path) -> Path:
    """Every test has its own files."""
    settings.DATA = tmp_path / "data"
    settings.WEB = tmp_path / "web"
    # Fast hashing: these tests are not about how hard a password is to guess.
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
    return tmp_path


@pytest.fixture
def world(db: None) -> World:
    return World()


@pytest.fixture
def visitor() -> Client:
    return Client()


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--promise", help="run only the tests that name this promise, such as A7")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    promise = config.getoption("--promise")
    if promise:
        items[:] = [item for item in items if any(promise in m.args for m in item.iter_markers("promise"))]


@pytest.fixture(autouse=True)
def roomy(monkeypatch: pytest.MonkeyPatch) -> None:
    """The computer that runs the tests may have less room than a server."""
    monkeypatch.setattr(disk, "free", lambda: 20 * services.GB)
