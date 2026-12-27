"""The files that start the platform with Docker."""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


def services(name: str) -> dict[str, Any]:
    # `!reset` is a word of Docker's own.
    text = (ROOT / name).read_text().replace("!reset", "")
    found: dict[str, Any] = yaml.safe_load(text)["services"]
    return found


SERVICES = services("compose.yaml")
REAL = services("compose.production.yaml")
EVERY = {**SERVICES, "proxy": REAL["proxy"]}


def test_every_image_of_ours_is_built_by_exactly_one_service() -> None:
    """Two services that build the same image at the same moment can fail."""
    ours = {service["image"] for service in SERVICES.values() if service["image"].startswith("wellspace-")}
    built = [service["image"] for service in SERVICES.values() if "build" in service]
    assert sorted(built) == sorted(ours) == ["wellspace-server", "wellspace-worker"]


def test_whoever_opens_photos_has_no_network_and_sees_only_those_that_wait() -> None:
    """Promise K4. What had arrived can only be read there, never changed."""
    files = SERVICES["files"]
    assert files["network_mode"] == "none"
    assert "networks" not in files
    assert "environment" not in files or "WELLSPACE_DB_PASSWORD" not in files["environment"]
    assert files["volumes"] == ["incoming:/data/exchange/incoming:ro", "cleaned:/data/exchange/cleaned"]
    assert files["read_only"] is True


@pytest.mark.parametrize("name", EVERY)
def test_no_program_has_more_rights_than_it_needs_or_fills_the_disk_with_what_it_says(name: str) -> None:
    service = EVERY[name]
    assert service["cap_drop"] == ["ALL"]
    assert service["security_opt"] == ["no-new-privileges:true"]
    assert {"max-size", "max-file"} == set(service["logging"]["options"])


@pytest.mark.parametrize("name", [name for name in SERVICES if name != "db"])
def test_nobody_can_change_the_programs_that_run(name: str) -> None:
    assert SERVICES[name]["read_only"] is True


@pytest.mark.parametrize("found", [SERVICES, REAL])
def test_the_application_does_not_know_the_password_of_the_database(found: dict[str, Any]) -> None:
    settings = found["server"]["environment"]
    assert settings["WELLSPACE_DB_USER"] == "wellspace_server"
    assert not [value for value in settings.values() if "WELLSPACE_DB_PASSWORD" in value]
    assert "WELLSPACE_DB_USER" not in found["migrate"]["environment"]
    if found is SERVICES:
        assert "admit_server" in found["migrate"]["command"][-1]


def test_images_of_others_are_named_to_the_last_byte() -> None:
    """Otherwise a real server could get something that nobody tried on the test server."""
    stages = re.findall(r"^FROM (\S+)(?: AS (\S+))?", (ROOT / "Dockerfile").read_text(), re.MULTILINE)
    ours = {name for _, name in stages}
    others = [image for image, _ in stages if image not in ours]
    others += [s["image"] for s in EVERY.values() if not s["image"].startswith("wellspace-")]
    assert len(others) == 6
    assert not [image for image in others if not re.search(r"@sha256:[0-9a-f]{64}$", image)]
