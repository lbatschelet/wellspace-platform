"""Contract E: what a map source has to bring, and what happens when it does not."""

import re
import struct
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pytest

from tests.services import BOUNDARY, Service, photo, recorded
from tests.viewing import document, pieces, tap
from wellspace_worker.area import check, sheets
from wellspace_worker.area.fetch import Fetcher
from wellspace_worker.area.importer import READERS, import_area
from wellspace_worker.area.swiss import to_globe
from wellspace_worker.area.terrain import cut
from wellspace_worker.area.tiles3d import Box, trees_in
from wellspace_worker.area.window import Window
from wellspace_worker.command import main
from wellspace_worker.place_write import Written
from wellspace_worker.problems import Failed, Problem, Refused
from wellspace_worker.scene import Part

SHEET_FILES = sorted(sheets.FOLDER.glob("*.toml"))
TASK = {"kind": "area", "source": "swisstopo", "boundary": BOUNDARY}
type Answer = Callable[[], httpx.Response]


def example() -> dict[str, Any]:
    return tomllib.loads((sheets.FOLDER / "swisstopo.toml").read_text())


@pytest.mark.promise("E1")
@pytest.mark.parametrize("path", SHEET_FILES, ids=lambda path: path.stem)
def test_every_sheet_is_complete(path: Path) -> None:
    sheet = sheets.parse(tomllib.loads(path.read_text()))
    assert sheet.id == path.stem


@pytest.mark.promise("E1")
@pytest.mark.parametrize(
    "field", ["permission_by", "permission_date", "licence", "contact", "owner", "checked"]
)
def test_a_sheet_without_an_essential_field_is_not_accepted(field: str) -> None:
    sheet = example()
    del sheet[field]
    with pytest.raises(TypeError, match=field):
        sheets.parse(sheet)
    with pytest.raises(ValueError, match=field):
        sheets.parse(example() | {field: ""})


@pytest.mark.promise("E1")
def test_only_official_sources_are_accepted() -> None:
    with pytest.raises(ValueError, match="cities, cantons or swisstopo"):
        sheets.parse(example() | {"kind": "community"})


@pytest.mark.promise("E1", "E3")
def test_a_sheet_needs_three_known_points_and_credits() -> None:
    sheet = example()
    with pytest.raises(ValueError, match="3 known points"):
        sheets.parse(sheet | {"known_points": sheet["known_points"][:2]})
    del sheet["layers"][0]["credit"]
    with pytest.raises(ValueError, match=r"terrain\.credit"):
        sheets.parse(sheet)


@pytest.mark.promise("E2")
def test_everything_comes_from_the_addresses_on_the_sheet(coarse_ground: None) -> None:
    del coarse_ground
    service = Service()
    import_area(TASK, service)
    hosts = {httpx.URL(url).host for url in service.asked}
    assert hosts == {"3d.geo.admin.ch", "wmts.geo.admin.ch"}
    assert not any("far-away" in url for url in service.asked)


@pytest.mark.promise("E2")
@pytest.mark.parametrize(
    "url", ["https://example.com/a", "http://official.ch/a", "https://official.ch.evil.com/a"]
)
def test_other_addresses_are_not_even_asked(url: str) -> None:
    service = Service()
    with Fetcher({"official.ch"}, service) as fetcher, pytest.raises(Failed, match="not on its sheet"):
        fetcher.get(url)
    assert service.asked == []


@pytest.mark.promise("E2")
def test_a_source_that_sends_us_elsewhere_is_not_followed() -> None:
    service = Service({".": lambda: httpx.Response(302, headers={"Location": "https://example.com/"})})
    with Fetcher({"official.ch"}, service) as fetcher, pytest.raises(Failed):
        fetcher.get("https://official.ch/a")
    assert {httpx.URL(url).host for url in service.asked} == {"official.ch"}


@pytest.mark.promise("E3")
def test_the_import_agrees_with_the_official_survey_map() -> None:
    results = check.check_known_points(sheets.find("swisstopo"), Service())
    assert len(results) >= 3
    assert all(result.fits for result in results), results


@pytest.mark.promise("E3")
def test_the_known_points_would_notice_a_wrong_height(monkeypatch: pytest.MonkeyPatch) -> None:
    right = READERS["3d-tiles-buildings"]

    def too_high(fetcher: Any, layer: Any, collected: Any) -> None:
        right(fetcher, layer, collected)
        collected.buildings = [
            Part(part.positions + np.array([0, 0, 1.0]), part.faces, part.material)
            for part in collected.buildings
        ]

    monkeypatch.setitem(READERS, "3d-tiles-buildings", too_high)
    results = check.check_known_points(sheets.find("swisstopo"), Service())
    assert not all(result.fits for result in results)


@pytest.mark.promise("D3", "E3")
def test_a_tap_on_a_roof_gives_its_swiss_coordinate(area: tuple[Path, Written]) -> None:
    e, n, ridge = 2681609.07, 1249160.11, 414.85
    assert tap(pieces(area[0]), e, n)[2] == pytest.approx(ridge, abs=0.1)


@pytest.mark.promise("D7", "E4")
def test_credit_and_date_are_passed_on(area: tuple[Path, Written]) -> None:
    (credit,) = document(area[0], "place.json")["credits"]
    assert credit == {
        "text": "© swisstopo (terrain 2025, aerial image 2025, buildings 2026, trees 2025)",
        "url": "https://www.swisstopo.admin.ch",
        "data_date": "2026-11-16",
    }


def unreachable() -> httpx.Response:
    raise httpx.ConnectError("no answer")


def answer(status: int, content: bytes = b"") -> Answer:
    return lambda: httpx.Response(status, content=content)


TROUBLE: dict[str, tuple[str, Answer, str]] = {
    "no connection": ("tileset", unreachable, "source_unreachable"),
    "server fault": ("tileset", answer(500), "source_unreachable"),
    "list gone": ("tileset", answer(404), "source_changed"),
    "list not readable": ("tileset", answer(200, b"<html>"), "source_changed"),
    "list looks different": ("tileset", answer(200, b'{"tiles": []}'), "source_changed"),
    "list is a list": ("tileset", answer(200, b"[]"), "source_changed"),
    "buildings in another format": ("b3dm", answer(200, b"glTF" + b"\0" * 40), "source_changed"),
    "buildings cut short": ("b3dm", answer(200, b"b3dm"), "source_changed"),
    "trees in another format": ("i3dm", answer(200, recorded("buildings.b3dm")), "source_changed"),
    "ground in another format": ("terrain", answer(200, b"\0" * 20), "source_changed"),
    "ground gone": ("terrain", answer(404), "source_changed"),
    "images gone": ("jpeg", answer(404), "source_changed"),
    "images not readable": ("jpeg", answer(200, b"no image"), "source_changed"),
}


@pytest.mark.promise("E5")
@pytest.mark.parametrize("name", TROUBLE)
def test_trouble_at_the_source_stops_the_import_with_a_clear_message(coarse_ground: None, name: str) -> None:
    del coarse_ground
    pattern, reply, code = TROUBLE[name]
    with pytest.raises(Problem) as problem:
        import_area(TASK, Service({pattern: reply}))
    assert isinstance(problem.value, Failed)
    assert problem.value.code == code
    assert "already imported keep working" in problem.value.message


def test_a_short_hiccup_does_not_matter() -> None:
    replies = iter([httpx.Response(503), httpx.Response(200, content=b"fine")])
    service = Service({".": lambda: next(replies)})
    with Fetcher({"official.ch"}, service) as fetcher:
        assert fetcher.get("https://official.ch/a") == b"fine"


@pytest.mark.promise("E6")
def test_a_finished_place_needs_nothing_from_its_source(area: tuple[Path, Written]) -> None:
    """Every file it names lies beside it, and no file contains the address of a service."""
    folder = area[0]
    for path in folder.iterdir():
        content = path.read_bytes()
        assert not re.search(rb"(3d|wmts)\.geo\.admin\.ch", content)
        assert not re.search(rb'"uri"\s*:\s*"(https?:|/|\.\.)', content)
    assert pieces(folder)


@pytest.mark.promise("E7")
def test_an_area_that_is_too_large_is_refused_before_anything_is_loaded() -> None:
    e, n, side = 2_681_000, 1_249_000, 5000
    ring = [[e, n], [e + side, n], [e + side, n + side], [e, n + side]]
    service = Service()
    with pytest.raises(Refused, match="Draw a smaller boundary") as refusal:
        import_area(TASK | {"boundary": ring}, service)
    assert refusal.value.code == "area_too_large"
    assert service.asked == []


@pytest.mark.promise("C3")
def test_an_unknown_source_and_an_area_abroad_are_refused() -> None:
    with pytest.raises(Refused, match="no map source"):
        import_area(TASK | {"source": "somebody"})
    abroad = [[2_480_100, 1_070_100], [2_480_200, 1_070_100], [2_480_200, 1_070_200]]
    with pytest.raises(Refused, match="does not cover"):
        import_area(TASK | {"boundary": abroad})


def test_the_ground_is_cut_straight_and_has_a_base(area: tuple[Path, Written]) -> None:
    west, south = 2681540, 1249110
    ground = np.concatenate([part.positions for part in pieces(area[0]) if not part.material.lit])
    assert ground[:, 0].min() == pytest.approx(west, abs=0.05)
    assert ground[:, 1].min() == pytest.approx(south, abs=0.05)
    lowest = min(part.positions[:, 2].min() for part in pieces(area[0]))
    assert lowest == pytest.approx(ground[:, 2].min() - 6, abs=0.1)


def test_cutting_keeps_exactly_what_is_inside() -> None:
    big = Part(np.array([[-10.0, -10, 0], [30, -10, 0], [-10, 30, 0]]), np.array([[0, 1, 2]]))
    piece = cut(big, Window(0, 0, 5, 5))
    a, b, c = np.moveaxis(piece.positions[piece.faces], 1, 0)
    areas = np.cross(b - a, c - a)[:, 2] / 2
    assert areas.sum() == pytest.approx(25)
    assert (areas > 0).all()


def test_trees_stand_on_the_ground_and_have_sensible_sizes() -> None:
    trees = trees_in(recorded("trees.i3dm"))
    assert len(trees) > 10
    assert ((trees[:, 2] > 395) & (trees[:, 2] < 420)).all()
    assert ((trees[:, 3] > 1) & (trees[:, 3] < 40)).all()


def test_files_packed_into_one_are_all_read(coarse_ground: None) -> None:
    del coarse_ground
    trees = recorded("trees.i3dm")
    packed = struct.pack("<4sIII", b"cmpt", 1, 16 + 2 * len(trees), 2) + trees * 2
    single = import_area(TASK, Service()).scene.copies[0].places
    double = import_area(TASK, Service({"i3dm": answer(200, packed)})).scene.copies[0].places
    assert len(double) == 2 * len(single) > 0


@pytest.mark.parametrize("shift", [0, 50_000])
def test_a_list_may_describe_its_areas_as_boxes_or_balls(shift: float) -> None:
    window = Window.around(np.array(BOUNDARY))
    x, y, z = to_globe(np.array([[*window.middle + shift, 400.0]]))[0]
    box = Box.around(window, 400.0)
    assert box.touches({"sphere": [x, y, z, 100]}) == (shift == 0)
    assert box.touches({"box": [x, y, z, 0, 100, 0, 100, 0, 0, 0, 0, 100]}) == (shift == 0)


def test_a_missing_image_leaves_a_gap_but_does_not_stop_the_import(coarse_ground: None) -> None:
    del coarse_ground
    newest = iter([photo("#808080")] * 12)
    service = Service(
        {
            r"/default/2025/.*jpeg": lambda: next(
                (httpx.Response(200, content=c) for c in newest), httpx.Response(404)
            )
        }
    )
    assert import_area(TASK, service).scene.parts


def test_the_command_checks_a_source(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    ask = check.check_known_points
    monkeypatch.setattr(check, "check_known_points", lambda sheet: ask(sheet, Service()))
    assert main(["--check-source", "swisstopo"]) == 0
    assert "fits" in capsys.readouterr().out
