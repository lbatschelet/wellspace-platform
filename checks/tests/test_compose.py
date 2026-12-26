"""The files that start the platform with Docker."""

from pathlib import Path

import yaml

SERVICES = yaml.safe_load((Path(__file__).resolve().parents[2] / "compose.yaml").read_text())["services"]


def test_every_image_of_ours_is_built_by_exactly_one_service() -> None:
    """Two services that build the same image at the same moment can fail."""
    ours = {service["image"] for service in SERVICES.values() if service["image"].startswith("wellspace-")}
    built = [service["image"] for service in SERVICES.values() if "build" in service]
    assert sorted(built) == sorted(ours) == ["wellspace-server", "wellspace-worker"]


def test_whoever_opens_photos_has_no_network_and_sees_only_those_that_wait() -> None:
    """Promise K4. What had arrived can only be read there, never changed."""
    photos = SERVICES["photos"]
    assert photos["network_mode"] == "none"
    assert "networks" not in photos
    assert "environment" not in photos or "WELLSPACE_DB_PASSWORD" not in photos["environment"]
    assert photos["volumes"] == ["incoming:/data/exchange/incoming:ro", "cleaned:/data/exchange/cleaned"]
    assert photos["read_only"] is True
