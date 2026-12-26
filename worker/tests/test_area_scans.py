"""Contract E: reading a laser scan and using its trees."""

import io
from collections.abc import Callable
from typing import Any

import httpx
import numpy as np
import pytest

from tests.scans import (
    CATALOGUE,
    GROUND,
    PLANTS,
    Piece,
    catalogue,
    copc,
    crown,
    field,
    item,
    leading_to,
    served,
)
from tests.services import BOUNDARY, Service
from wellspace_worker.area import scans
from wellspace_worker.area.fetch import Fetcher
from wellspace_worker.area.importer import import_area
from wellspace_worker.area.window import Window
from wellspace_worker.problems import Failed
from wellspace_worker.scene import Floats

WINDOW = Window(2681100, 1249200, 2681200, 1249300)
LAZ = ".copc.laz"
ITEMS = "items"


def spots(*places: tuple[float, float, float], kind: int = GROUND) -> Floats:
    return np.array([[*place, kind] for place in places], dtype=float)


def file_name(year: int, tile: str) -> str:
    return f"swisssurface3d_{year}_{tile}_2056_5728{LAZ}"


TILE = copc((2681000, 1249000), {(0, 0, 0, 0): spots((2681150, 1249250, 403.25))})
SCAN = {ITEMS: catalogue(item(2024, "2681-1249", LAZ)), file_name(2024, "2681-1249"): TILE}


def read(
    files: dict[str, bytes] | Callable[[httpx.Request], httpx.Response], window: Window = WINDOW
) -> scans.Scan | None:
    answers = served(files) if isinstance(files, dict) else files
    with Fetcher({"data.geo.admin.ch"}, httpx.MockTransport(answers)) as fetcher:
        return scans.read_scan(fetcher, CATALOGUE, 0.5, window)


# Reading


@pytest.mark.promise("E8")
def test_points_of_the_window_are_read_with_what_they_hit() -> None:
    inside = np.concatenate(
        [spots((2681100, 1249200, 403.25)), spots((2681200, 1249300, 415.5), kind=PLANTS)]
    )
    outside = spots((2681099.9, 1249250, 403), (2681200.1, 1249250, 403), (2681150, 1249300.1, 403))
    tile = copc((2681000, 1249000), {(0, 0, 0, 0): np.concatenate([inside, outside])})
    scan = read(SCAN | {file_name(2024, "2681-1249"): tile})
    assert scan is not None
    assert scan.positions == pytest.approx(inside[:, :3])
    assert scan.kinds.tolist() == [GROUND, PLANTS]
    assert scan.date == "2024"


FINE_PIECE = (5, 3, 6, 13)


def test_only_the_needed_pieces_of_a_tile_are_fetched() -> None:
    """Pieces that lie elsewhere or show more detail than asked for are left where they are."""
    many = np.random.default_rng(1).uniform((0, 0, 400, 0), (500, 500, 500, 0), (50_000, 4))
    many[:, 3] = GROUND
    here = spots(*[(2681100 + step, 1249200 + step, 420) for step in range(10)])
    tile = copc(
        (2681000, 1249000),
        {
            (0, 0, 0, 0): here,
            **leading_to(FINE_PIECE),
            (4, 1, 3, 6): here + np.array([10, 0, 0, 0]),
            FINE_PIECE: here + np.array([0, 10, 0, 0]),
            (1, 1, 1, 0): many + np.array([2681512, 1249512, 0, 0]),
        },
    )
    sent: list[int] = []
    answers = served(SCAN | {file_name(2024, "2681-1249"): tile})

    def counted(request: httpx.Request) -> httpx.Response:
        response = answers(request)
        sent.append(len(response.content))
        return response

    scan = read(counted)
    assert scan is not None
    assert scan.positions[:, 0].tolist() == [2681100 + step for step in range(20)]
    assert sum(sent) < len(tile) / 10
    assert len(sent) < 10


def test_a_file_on_a_server_is_read_like_any_other() -> None:
    letters = served({"letters": b"abcdefghij"})
    with Fetcher({"data.geo.admin.ch"}, httpx.MockTransport(letters)) as fetcher:
        file = scans._Remote(fetcher, "https://data.geo.admin.ch/letters")
        assert (file.read(2), file.read(2), file.tell()) == (b"ab", b"cd", 4)
        assert (file.seek(2, io.SEEK_CUR), file.read(2)) == (6, b"gh")
        assert (file.seek(1), file.read(2)) == (1, b"bc")
        assert (file.seek(8), file.read(5), file.tell()) == (8, b"ij", 10)


def test_the_catalogue_is_asked_for_the_window_in_degrees() -> None:
    asked: list[httpx.URL] = []

    def remember(request: httpx.Request) -> httpx.Response:
        asked.append(request.url)
        return httpx.Response(200, content=catalogue())

    assert read(remember) is None
    (url,) = asked
    assert str(url).startswith(CATALOGUE)
    assert url.params["limit"] == "100"
    west, south, east, north = map(float, url.params["bbox"].split(","))
    assert (west, south) == pytest.approx((8.5123, 47.3874), abs=2e-3)
    assert (east - west, north - south) == pytest.approx((0.00134, 0.00092), abs=5e-5)


@pytest.mark.promise("E8")
def test_the_newest_scan_that_can_be_read_in_pieces_counts() -> None:
    old = copc((2681000, 1249000), {(0, 0, 0, 0): spots((2681150, 1249250, 100))})
    items = [
        item(2024, "2681-1249", LAZ),
        item(2018, "2681-1249", LAZ),
        item(2030, "2681-1249", ".las.zip"),
        item(2031, "without-a-corner", LAZ),
    ]
    for listed in (items, items[::-1]):
        files = SCAN | {ITEMS: catalogue(*listed), file_name(2018, "2681-1249"): old}
        scan = read(files)
        assert scan is not None
        assert (scan.date, scan.positions[0, 2]) == ("2024", 403.25)


def test_a_window_that_ends_with_a_tile_does_not_need_the_next_one() -> None:
    corner = copc((2681000, 1249000), {(0, 0, 0, 0): spots((2681950, 1249950, 400))})
    files = SCAN | {file_name(2024, "2681-1249"): corner}
    for window in (Window(2681900, 1249900, 2682000, 1250000), Window(2681000, 1249000, 2682000, 1250000)):
        scan = read(files, window)
        assert scan is not None
        assert len(scan.positions) == 1


@pytest.mark.promise("E8")
def test_a_window_across_tiles_needs_all_of_them() -> None:
    window = Window(2680990, 1248990, 2681010, 1249010)
    tiles = {(e, n): f"{e}-{n}" for e in (2680, 2681) for n in (1248, 1249)}
    years = dict(zip(tiles, (2024, 2022, 2023, 2024), strict=True))
    files = {
        file_name(years[corner], name): copc(
            (corner[0] * 1000, corner[1] * 1000),
            {
                (0, 0, 0, 0): spots(
                    (2681000 + (corner[0] - 2680.5) * 4, 1249000 + (corner[1] - 1248.5) * 4, 400)
                )
            },
        )
        for corner, name in tiles.items()
    }
    items = [item(years[corner], name, LAZ) for corner, name in tiles.items()]
    scan = read({**files, ITEMS: catalogue(*items)}, window)
    assert scan is not None
    assert sorted(scan.positions[:, :2].tolist()) == [
        [e, n] for e in (2680998, 2681002) for n in (1248998, 1249002)
    ]
    assert scan.date == "2024"
    for missing in range(4):
        fewer = [each for number, each in enumerate(items) if number != missing]
        assert read({**files, ITEMS: catalogue(*fewer)}, window) is None


WRONG_CATALOGUES: list[Any] = [
    b"<html>",
    b"[]",
    b'{"features": 1}',
    b'{"features": [{"id": "a_2681-1249"}]}',
    b'{"features": [{"id": 5}]}',
    b'{"features": ["x"]}',
]


@pytest.mark.promise("E5")
@pytest.mark.parametrize("content", WRONG_CATALOGUES)
def test_another_kind_of_catalogue_stops_the_import(content: bytes) -> None:
    with pytest.raises(Failed, match="list of laser scans looks different"):
        read({ITEMS: content})


@pytest.mark.promise("E5")
@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (b"no scan" * 100, "a laser scan cannot be read"),
        (TILE[:300], "does not answer"),
        (TILE[:-40], "does not answer"),
    ],
)
def test_a_damaged_scan_stops_the_import(content: bytes, reason: str) -> None:
    with pytest.raises(Failed, match=reason):
        read(SCAN | {file_name(2024, "2681-1249"): content})


@pytest.mark.promise("E5")
def test_a_server_that_always_sends_whole_files_is_noticed() -> None:
    large = copc((2681000, 1249000), {(0, 0, 0, 0): np.random.default_rng(2).uniform(0, 9, (20_000, 4))})

    def whole(request: httpx.Request) -> httpx.Response:
        found = SCAN if request.url.path.endswith("items") else {file_name(2024, "2681-1249"): large}
        return httpx.Response(200, content=found[request.url.path.rsplit("/", 1)[-1]])

    with pytest.raises(Failed, match="no longer sends parts of a file"):
        read(whole)


@pytest.mark.promise("E5")
def test_a_scan_that_has_gone_stops_the_import() -> None:
    with pytest.raises(Failed, match="no longer has a file we need"):
        read({ITEMS: SCAN[ITEMS]})


# As part of an import


class WithScan(Service):
    """swisstopo with a laser scan of the area."""

    def __init__(self, files: dict[str, bytes]) -> None:
        super().__init__()
        self.scan = served(files)

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "data.geo.admin.ch":
            return self.scan(request)
        return super().handle_request(request)


@pytest.mark.promise("E4", "E8", "E9")
def test_scanned_trees_take_the_place_of_the_listed_ones(coarse_ground: None) -> None:
    """One tree stands inside, one at the edge of the window, and one a little outside. A fourth can only be
    seen in more detail than we ask for."""
    del coarse_ground
    west, south = 2681540, 1249110
    ground = field(125, height=403) + np.array([west - 110, south - 210, 0, 0])
    trees = [
        crown(x, y, 6, 10, foot=403) + np.array([west - 100, south - 200, 0, 0])
        for x, y in ((60, 60), (1, 50), (-4, 90), (80, 90))
    ]
    # Pieces are cubes: this one is 32 m wide.
    fine: Piece = (5, (west + 80) % 1000 // 32, (south + 90) % 1000 // 32, 12)
    pieces = {(0, 0, 0, 0): np.concatenate([ground, *trees[:3]]), **leading_to(fine), fine: trees[3]}
    tile = copc((2681000, 1249000), pieces)
    service = WithScan(SCAN | {file_name(2024, "2681-1249"): tile})
    imported = import_area({"kind": "area", "source": "swisstopo", "boundary": BOUNDARY}, service)
    places = imported.scene.copies[0].places
    e, n, height = imported.description.origin
    assert places[np.argsort(places[:, 0]), :3] + [e, n, height] == pytest.approx(
        np.array([[west + 1, south + 50, 403], [west + 60, south + 60, 403]]), abs=0.3
    )
    assert places[:, 4] == pytest.approx([10, 10], abs=0.1)
    (credit,) = imported.description.credits
    assert credit["text"] == "© swisstopo (terrain 2025, aerial image 2025, buildings 2026, trees 2024)"
    assert not any("vegetation" in url for url in service.asked)
    heights = imported.description.shade_map
    assert heights is not None
    # 40 m around the boundary are drawn, and 100 m more count for shade.
    assert (heights.west, heights.south, heights.solid.shape) == (2681440, 1249010, (630, 650))
    assert np.nanmax(heights.highest_leaf) == pytest.approx(413, abs=0.1)


@pytest.mark.promise("E8")
def test_a_scan_without_trees_means_that_there_are_none(coarse_ground: None) -> None:
    del coarse_ground
    imported = import_area({"kind": "area", "source": "swisstopo", "boundary": BOUNDARY}, WithScan(SCAN))
    assert imported.scene.copies == []
