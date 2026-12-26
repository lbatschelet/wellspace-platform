"""Contract E1 and E5: what stands on a sheet, and how its service is asked."""

from dataclasses import replace

import httpx
import pytest

from tests.invented import SHEET, contacted, without
from tests.services import Service, answer
from wellspace_worker.area import fetch, sheets
from wellspace_worker.area.fetch import Fetcher
from wellspace_worker.area.sheets import KnownPoint, Layer
from wellspace_worker.problems import Failed

# Sheets


@pytest.mark.promise("E1")
def test_a_sheet_is_read_field_by_field() -> None:
    sheet = sheets.parse(SHEET)
    assert without(vars(sheet), "layers", "known_points", "covers") == without(
        SHEET, "layers", "known_points", "covers"
    )
    assert sheet.covers == (0, 0, 1000, 2000)
    assert sheet.layers == (Layer("ground", "some", "https://map.invalid/{z}", "© A", "u", {"zoom": 9}),)
    assert sheet.layers[0].host == "map.invalid"
    assert replace(sheet.layers[0], address="nowhere").host == ""
    assert sheet.known_points == (KnownPoint("corner", "ground", (105, 205, 30), 0.3),) * 3


@pytest.mark.promise("E1")
def test_all_that_a_sheet_lacks_is_named_at_once() -> None:
    bare = without(SHEET, "layers", "known_points") | {"covers": [], "owner": ""}
    with pytest.raises(
        ValueError, match=r"^Missing on the sheet invented: owner, covers, layers, known_points$"
    ):
        sheets.parse(bare)
    with pytest.raises(TypeError, match="not iterable"):
        sheets.parse(SHEET | {"covers": 5})
    with pytest.raises(ValueError, match=r"^Missing on the sheet invented: covers$"):
        sheets.parse(without(SHEET, "covers"))
    unnamed = {"layers": [{"zoom": 9}]}
    with pytest.raises(ValueError, match=r"invented: \.name, \.reader, \.address, \.credit, \.credit_url$"):
        sheets.parse(SHEET | unnamed)


# The service


@pytest.mark.promise("E5")
def test_a_service_is_asked_three_times_and_then_left_alone() -> None:
    service = Service({".": answer(500)})
    with Fetcher({"map.invalid"}, service) as fetcher:
        with pytest.raises(Failed, match=r"^map\.invalid does not answer at the moment"):
            fetcher.get("https://map.invalid/x")
        assert len(service.asked) == 3
        assert fetcher.client.timeout == httpx.Timeout(30)
    assert fetcher.client.is_closed


@pytest.mark.parametrize("status", [204, 403, 404])
def test_a_file_that_is_not_there_is_asked_for_only_once(status: int) -> None:
    service = Service({".": answer(status)})
    with Fetcher({"map.invalid"}, service) as fetcher:
        assert fetcher.get_all_there(["https://map.invalid/x"]) == [None]
        assert len(service.asked) == 1
        with pytest.raises(Failed, match=r"^map\.invalid no longer has a file we need"):
            fetcher.get("https://map.invalid/x")


def test_the_service_learns_who_asks_and_what_for() -> None:
    def echo(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, content=" ".join([request.headers["user-agent"], request.headers["accept"]])
        )

    with contacted(echo) as fetcher:
        assert fetcher.get("https://map.invalid/x", accept="one") == b"wellspace-worker one"
        assert fetcher.get_all_there(["https://map.invalid/x"], accept="two") == [b"wellspace-worker two"]
        assert fetcher.pool._max_workers == fetch.AT_ONCE
