from dataclasses import replace
from pathlib import Path

import pytest

from tests.services import BOUNDARY, Service
from wellspace_worker.area import sheets
from wellspace_worker.area.importer import import_area
from wellspace_worker.place_write import Written, write_place


@pytest.fixture
def coarse_ground(monkeypatch: pytest.MonkeyPatch) -> None:
    """The swisstopo sheet with a coarser terrain, so that a few recorded files are enough."""
    sheet = sheets.find("swisstopo")
    layers = [
        replace(layer, options={**layer.options, "zoom": 16}) if layer.name == "terrain" else layer
        for layer in sheet.layers
    ]
    monkeypatch.setattr(sheets, "find", lambda _: replace(sheet, layers=tuple(layers)))


@pytest.fixture
def area(tmp_path: Path, coarse_ground: None) -> tuple[Path, Written]:
    del coarse_ground
    task = {"kind": "area", "source": "swisstopo", "boundary": BOUNDARY}
    imported = import_area(task, Service())
    return tmp_path / "area", write_place(imported.scene, imported.description, tmp_path / "area")


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--promise", help="run only the tests that name this promise, such as A7")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    promise = config.getoption("--promise")
    if promise:
        items[:] = [item for item in items if any(promise in m.args for m in item.iter_markers("promise"))]
