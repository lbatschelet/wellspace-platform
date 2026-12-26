"""The files of a map service, put together by hand, so that every number in them is known."""

import io
import json
import struct
from typing import Any

import httpx
import numpy as np
import pytest
from PIL import Image

from tests.glbs import glb
from tests.services import Service, answer
from wellspace_worker.area import photo, swiss, tiles3d
from wellspace_worker.area.fetch import Fetcher
from wellspace_worker.area.window import Window
from wellspace_worker.problems import Failed
from wellspace_worker.scene import Material

HERE = np.array([2_681_600.0, 1_249_150.0, 410.0])
"""Near Turbinenplatz."""


# Photographs


class Photographs(httpx.BaseTransport):
    """Every dot says in its colour where it lies. An image changes only in the years it was `taken`."""

    def __init__(self, taken: tuple[int, ...] = (2020,), form: str = "PNG") -> None:
        self.taken, self.form = taken, form
        self.asked: list[tuple[int, ...]] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        year, level, column, row = map(int, request.url.path.strip("/").split("/"))
        self.asked.append((year, level, column, row))
        x, y = np.meshgrid(np.arange(256), np.arange(256))
        newest = max(each for each in self.taken if each <= year)
        colors = np.stack([x, y, np.full_like(x, (column % 8) * 8 + row % 8 + (newest % 4) * 64)], axis=2)
        file = io.BytesIO()
        Image.fromarray(colors.astype(np.uint8)).save(file, self.form)
        return httpx.Response(200, content=file.getvalue())


def photographed(service: httpx.BaseTransport, window: Window, years: list[str]) -> photo.Photo:
    with Fetcher({"official.ch"}, service) as fetcher:
        return photo.read_photo(fetcher, "https://official.ch/{year}/{z}/{x}/{y}", (28, 0.5), years, window)


def tile_window(columns: tuple[int, int], rows: tuple[int, int]) -> Window:
    """The window that these tiles fill exactly. A tile is 128 m wide."""
    west, north = photo.CORNER_E + columns[0] * 128, photo.CORNER_N - rows[0] * 128
    return Window(west, north - (rows[1] - rows[0]) * 128, west + (columns[1] - columns[0]) * 128, north)


def test_every_dot_of_the_photograph_lies_where_it_was_taken() -> None:
    service = Photographs()
    # Tiles 2000 to 2002 and 700 to 701, without 10 m in the west and 20 m in the south.
    whole = tile_window((2000, 2003), (700, 702))
    found = photographed(
        service, Window(whole.west + 10, whole.south + 20, whole.east, whole.north), ["2020"]
    )
    assert found.picture.size == (3 * 256 - 20, 2 * 256 - 40)
    colors = np.asarray(found.picture).astype(int)
    for x, y in ((0, 0), (300, 100), (747, 0), (0, 471), (747, 471), (236, 256)):
        column, row = divmod(x + 20, 256), divmod(y, 256)
        assert colors[y, x].tolist() == [column[1], row[1], ((2000 + column[0]) % 8) * 8 + (700 + row[0]) % 8]
    # Not one tile more than needed. The one in the middle was asked first, for its year.
    needed = {(2020, 28, column, row) for column in (2000, 2001, 2002) for row in (700, 701)}
    assert set(service.asked) == needed


def test_the_year_is_when_the_middle_of_the_photograph_was_last_taken() -> None:
    service = Photographs(taken=(2015, 2018, 2019))
    found = photographed(service, tile_window((8, 11), (16, 19)), ["2021", "2020", "2019", "2018", "2017"])
    assert found.year == "2019"
    assert {asked[1:] for asked in service.asked[:5]} == {(28, 9, 17)}
    assert {asked[0] for asked in service.asked[5:]} == {2019}
    assert np.asarray(found.picture)[0, 0, 2] == (2019 % 4) * 64


def test_a_photograph_that_is_newer_than_all_others_keeps_its_year() -> None:
    window = tile_window((8, 9), (16, 17))
    assert photographed(Photographs(taken=(2020, 2021)), window, ["2021", "2020"]).year == "2021"


def test_only_the_usual_kinds_of_pictures_are_opened() -> None:
    window = tile_window((0, 1), (0, 1))
    grey = io.BytesIO()
    Image.new("L", (256, 256), 77).save(grey, "PNG")
    found = photographed(Service({".": answer(200, grey.getvalue())}), window, ["2020"])
    assert found.picture.getpixel((5, 5)) == (77, 77, 77)
    with pytest.raises(Failed) as failure:
        photographed(Photographs(form="GIF"), window, ["2020"])
    assert failure.value.code == "source_changed"


# Buildings


def tile_of(kind: bytes, features: dict[str, Any], numbers: bytes, model: bytes, version: int = 1) -> bytes:
    """With names of the objects between, which nobody needs."""
    text = json.dumps(features).encode()
    extra = struct.pack("<I", 1) if kind == b"i3dm" else b""
    sizes = (len(text), len(numbers), 7, 5)
    length = 28 + len(extra) + sum(sizes) + len(model)
    header = struct.pack("<4s6I", kind, version, length, *sizes)
    return header + extra + text + numbers + b"n" * 12 + model


def buildings_file(centre: np.ndarray, *, shared: bool = True, numbered: bool = True) -> bytes:
    """Two triangles in one mesh, 10 m apart in height: buildings 7 and 9, painted in red."""
    corners = np.concatenate([HERE + np.array([[0, 0, up], [8, 0, up], [0, 6, up]]) for up in (0, 10)])
    globe = swiss.to_globe(corners) - centre
    places = np.column_stack([globe[:, 0], globe[:, 2], -globe[:, 1]]).astype("<f4").tobytes()
    directions = np.tile(np.array([1, 0, 0], "<f4"), (6, 1)).tobytes()
    batch = np.array([7, 7, 7, 9, 9, 9], "<f4").tobytes()
    attributes = {"POSITION": 0, "NORMAL": 1} | ({"_BATCHID": 2} if numbered else {})
    vector = {"componentType": 5126, "type": "VEC3", "count": 6}
    red = [0xCF / 255, 0x3F / 255, 0x3F / 255, 1]
    document = {
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": attributes, "mode": 4, "material": 0}]}],
        "materials": [{"pbrMetallicRoughness": {"baseColorFactor": red}}],
        "accessors": [
            {"bufferView": 0, **vector},
            {"bufferView": 1, **vector},
            {"bufferView": 2, "componentType": 5126, "type": "SCALAR", "count": 6},
        ],
        "bufferViews": [
            {"buffer": 0, "byteLength": 72},
            {"buffer": 0, "byteOffset": 72, "byteLength": 72},
            {"buffer": 0, "byteOffset": 144, "byteLength": 24},
        ],
        "buffers": [{"byteLength": 168}],
    }
    features = {"RTC_CENTER": centre.tolist()} if shared else {}
    return tile_of(b"b3dm", features, b"12345678", glb(document, places + directions + batch))


def test_each_building_stands_alone_and_in_its_place() -> None:
    centre = swiss.to_globe(HERE[None])[0].round()
    low, high = tiles3d.buildings_in(buildings_file(centre), {"#cf3f3f": "#c9a596", "other": "#ffffff"})
    for up, (part,) in ((0, low), (10, high)):
        assert part.positions == pytest.approx(
            HERE + np.array([[0, 0, up], [8, 0, up], [0, 6, up]]), abs=0.01
        )
        assert part.normals is None
        assert part.material.color == tiles3d.from_hex("#c9a596")


def test_a_file_may_leave_out_its_centre_and_the_numbers_of_its_buildings() -> None:
    ((part,),) = tiles3d.buildings_in(buildings_file(np.zeros(3), shared=False, numbered=False), {})
    assert len(part.faces) == 2
    # Without a centre the file can only be exact to about half a metre.
    assert part.positions[0] == pytest.approx(HERE, abs=1)


@pytest.mark.parametrize("wrong", [{"kind": b"pnts"}, {"version": 2}], ids=str)
def test_another_kind_or_version_of_file_is_refused(wrong: dict[str, Any]) -> None:
    given: dict[str, Any] = {"kind": b"b3dm", "features": {}, "numbers": b"", "model": glb({}), **wrong}
    with pytest.raises(Failed, match="a file has a different format"):
        tiles3d.buildings_in(tile_of(**given), {})


@pytest.mark.parametrize(
    ("colors", "becomes"),
    [
        ({"#cf3f3f": "#0a80ff", "other": "#ffffff"}, "#0a80ff"),
        ({"other": "#0a80ff"}, "#0a80ff"),
        ({"#123456": "#ffffff"}, None),
    ],
)
def test_a_colour_becomes_the_one_on_the_sheet(colors: dict[str, str], becomes: str | None) -> None:
    red = Material(color=(0xCF / 255, 0x3F / 255, 0x3F / 255, 0.5))
    found = tiles3d._painted(red, colors).color
    assert found == (tiles3d.from_hex(becomes) if becomes else red.color)


def test_colours_become_amounts_of_light() -> None:
    """Values of the sRGB standard: 0x0a lies on its straight beginning, 0x80 on the curve."""
    assert tiles3d.from_hex("#0a80ff") == pytest.approx((0.0030353, 0.2158605, 1, 1), abs=1e-6)


# Trees


def test_trees_are_read_with_their_place_and_size() -> None:
    feet = HERE + np.array([[0, 0, 0], [10, 0, 1], [0, 20, 2.0]])
    centre = swiss.to_globe(HERE[None])[0].round()
    sizes = np.array([4, 5, 6.5], "<f4").tobytes()
    points = (swiss.to_globe(feet) - centre).astype("<f4").tobytes()
    features = {
        "INSTANCES_LENGTH": 3,
        "RTC_CENTER": centre.tolist(),
        "SCALE": {"byteOffset": 4},
        "POSITION": {"byteOffset": 16},
    }
    file = tile_of(b"i3dm", features, b"\0" * 4 + sizes + points, b"")
    assert tiles3d.trees_in(file) == pytest.approx(
        np.column_stack([feet, [2.48, 3.1, 4.03], [4, 5, 6.5]]), abs=0.01
    )


def test_where_no_trees_stand_there_are_none() -> None:
    with Fetcher({"official.ch"}, Service()) as fetcher:
        assert tiles3d.read_trees(fetcher, []).shape == (0, 5)


# Directories


@pytest.fixture
def box() -> tiles3d.Box:
    return tiles3d.Box(np.array([1000.0, 2000, 3000]), 50, np.array([[0.1, 0.2], [0.3, 0.4]]))


@pytest.mark.parametrize(("too_far", "touches"), [(-1, True), (1, False)])
@pytest.mark.parametrize("way", [0, 1, 2])
def test_a_ball_or_box_counts_until_it_is_out_of_reach(
    box: tiles3d.Box, way: int, too_far: int, touches: bool
) -> None:
    """Out of reach: farther than its own size, the window's and the highest mountain together."""
    direction = np.eye(3)[way]
    ball = box.centre + direction * (300 + 50 + tiles3d.HIGHEST + too_far)
    assert box.touches({"sphere": [*ball.tolist(), 300]}) == touches
    lengths = np.array([20, 0.5, 300])
    middle = box.centre - direction * (lengths[way] + 50 + tiles3d.HIGHEST + too_far)
    axes = np.diag(lengths).ravel().tolist()
    assert box.touches({"box": [*middle.tolist(), *axes]}) == touches


@pytest.mark.parametrize(
    ("region", "touches"),
    [
        *(([0.2, 0.3, 0.25, 0.35], True), ([0.3, 0.4, 0.5, 0.6], True), ([0, 0, 0.1, 0.2], True)),
        *(([0.0, 0.3, 0.09, 0.35], False), ([0.31, 0.3, 0.5, 0.35], False)),
        *(([0.2, 0.0, 0.25, 0.19], False), ([0.2, 0.41, 0.25, 0.5], False)),
    ],
)
def test_a_region_counts_if_it_shares_a_point(box: tiles3d.Box, region: list[float], touches: bool) -> None:
    assert box.touches({"region": [*region, 0, 100]}) == touches


def test_files_are_found_in_every_branch_of_a_directory() -> None:
    everywhere = {"boundingVolume": {"region": [-3, -1.5, 3, 1.5, 0, 0]}}
    branch = [{**everywhere, "children": [{**everywhere, "content": {"url": f"{n}.b3dm"}}]} for n in "abc"]
    listed = json.dumps({"root": {**everywhere, "children": branch}}).encode()
    window = Window(HERE[0], HERE[1], HERE[0] + 10, HERE[1] + 10)
    with Fetcher({"official.ch"}, Service({".": answer(200, listed)})) as fetcher:
        found = tiles3d.find_tiles(fetcher, "https://official.ch/v1/list.json", window)
    assert sorted(found) == [f"https://official.ch/v1/{n}.b3dm" for n in "abc"]
