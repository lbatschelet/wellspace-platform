"""Contract E: laser scans that swisstopo offers only as one packed file, as in Bern."""

import io
from collections.abc import Callable

import httpx
import numpy as np
import pytest

from tests.scans import CATALOGUE, GROUND, PLANTS, catalogue, copc, item, packed, served
from wellspace_worker.area import scans
from wellspace_worker.area.fetch import Fetcher
from wellspace_worker.area.window import Window
from wellspace_worker.problems import Failed

WINDOW = Window(2600990, 1200100, 2601010, 1200200)
ZIP, LAZ = ".las.zip", ".copc.laz"
WEST, EAST = "2600-1200", "2601-1200"
type Answers = Callable[[httpx.Request], httpx.Response]


def file_name(year: int, tile: str, ending: str = ZIP) -> str:
    return f"swisssurface3d_{year}_{tile}_2056_5728{ending}"


def tile(*points: tuple[float, float, float, int]) -> bytes:
    return packed(np.array(points, dtype=float))


FILES = {
    "items": catalogue(item(2023, WEST, ZIP), item(2022, EAST, ZIP)),
    file_name(2023, WEST): tile(
        (2600990, 1200100, 550.25, GROUND),
        (2600989.9, 1200150, 551, GROUND),
        (2600995, 1200200, 561.5, PLANTS),
        (2600995, 1200200.1, 552, GROUND),
    ),
    file_name(2022, EAST): tile((2601010, 1200150, 553, GROUND), (2601010.1, 1200150, 554, GROUND)),
}


def read(answers: Answers, window: Window = WINDOW) -> scans.Scan | None:
    with Fetcher({"data.geo.admin.ch"}, httpx.MockTransport(answers)) as fetcher:
        return scans.read_scan(fetcher, CATALOGUE, 0.5, window)


@pytest.mark.promise("E8")
def test_points_of_the_window_are_read_from_packed_tiles() -> None:
    scan = read(served(FILES))
    assert scan is not None
    expected = [[2600990, 1200100, 550.25], [2600995, 1200200, 561.5], [2601010, 1200150, 553]]
    assert scan.positions == pytest.approx(np.array(expected))
    assert scan.kinds.tolist() == [GROUND, PLANTS, GROUND]
    assert scan.date == "2023"


def test_a_large_tile_passes_through_in_parts(monkeypatch: pytest.MonkeyPatch) -> None:
    """Neither the file nor its points are ever in memory as a whole."""
    monkeypatch.setattr(scans, "AT_A_TIME", 20_000)
    monkeypatch.setattr(scans, "POINTS_AT_A_TIME", 700)
    points = np.random.default_rng(3).uniform(
        (2600980, 1200100, 500, GROUND), (2601000, 1200200, 600, GROUND), (9000, 4)
    )
    points = points.round(2)
    file = packed(points)
    asked: list[int] = []
    answers = served(FILES | {file_name(2023, WEST): file})

    def remember(request: httpx.Request) -> httpx.Response:
        response = answers(request)
        if request.url.path.endswith(file_name(2023, WEST)):
            asked.append(len(response.content))
        return response

    scan = read(remember, Window(2600980, 1200100, 2601000, 1200200))
    assert scan is not None
    assert scan.positions == pytest.approx(points[:, :3])
    assert 20_000 in asked
    assert max(asked) <= 2 * 20_000 < len(file)
    assert sum(asked) < len(file) + 3 * 20_000


@pytest.mark.promise("E8")
@pytest.mark.parametrize(("year", "height"), [(2022, 550.25), (2023, 700), (2024, 700)])
def test_of_the_same_year_the_file_that_can_be_read_in_pieces_counts(year: int, height: float) -> None:
    """It is smaller to fetch. But newer comes first."""
    window = Window(2600900, 1200000, 2601000, 1201000)
    pieces = copc((2600000, 1200000), {(0, 0, 0, 0): np.array([[2600990.0, 1200100, 700, GROUND]])})
    listed = [item(2023, WEST, ZIP), item(year, WEST, LAZ)]
    for items in (listed, listed[::-1]):
        scan = read(served(FILES | {"items": catalogue(*items), file_name(year, WEST, LAZ): pieces}), window)
        assert scan is not None
        assert scan.positions[0, 2] == height


@pytest.mark.promise("E5")
@pytest.mark.parametrize("content", [b"no scan" * 100, FILES[file_name(2023, WEST)][:-40], b"PK"])
def test_a_damaged_tile_stops_the_import(content: bytes) -> None:
    with pytest.raises(Failed, match="a laser scan cannot be read"):
        read(served(FILES | {file_name(2023, WEST): content}))


@pytest.mark.promise("E5")
def test_a_tile_that_has_gone_stops_the_import() -> None:
    with pytest.raises(Failed, match="no longer has a file we need"):
        read(served({"items": FILES["items"]}))


@pytest.mark.promise("E5")
def test_a_server_that_does_not_say_how_large_a_tile_is_is_noticed() -> None:
    def silent(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200) if request.method == "HEAD" else served(FILES)(request)

    with pytest.raises(Failed, match=r"data\.geo\.admin\.ch no longer has a file we need"):
        read(silent)


def test_a_file_that_knows_its_end_is_read_like_any_other() -> None:
    letters = served({"letters": b"abcdefghij"})
    with Fetcher({"data.geo.admin.ch"}, httpx.MockTransport(letters)) as fetcher:
        file = scans._RemoteWhole(fetcher, "https://data.geo.admin.ch/letters")
        assert (file.seek(-3, io.SEEK_END), file.read(2), file.read(5), file.read(5)) == (7, b"hi", b"j", b"")
        assert (file.seek(2), file.seek(3, io.SEEK_CUR), file.read(2)) == (2, 5, b"fg")
