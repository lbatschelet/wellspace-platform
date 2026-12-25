from pathlib import Path

import pytest
from django.test import Client
from pytest_django.fixtures import Settings

from tests.world import World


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
