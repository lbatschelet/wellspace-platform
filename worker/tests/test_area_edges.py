"""Where the files of a map service are missing, unusual or end exactly at a limit."""

import json
import struct
import time

import httpx
import numpy as np
import pytest

from tests.invented import contacted
from tests.services import BOUNDARY, Service, answer, photo
from tests.test_area_files import HERE, buildings_file, photographed, tile_of, tile_window
from wellspace_worker.area import swiss, tiles3d
from wellspace_worker.area.importer import Collected, import_area
from wellspace_worker.area.window import Window
from wellspace_worker.problems import Failed
from wellspace_worker.scene import Part


def test_a_gap_in_the_photograph_is_light_grey() -> None:
    service = Service({"/700$": answer(200, photo("#ff0000")), ".": answer(404)})
    with pytest.raises(Failed, match="the newest aerial images are missing"):
        photographed(service, tile_window((8, 9), (699, 700)), ["2020"])
    found = photographed(service, tile_window((8, 9), (699, 701)), ["2020"])
    assert found.picture.size == (256, 512)
    assert found.picture.getpixel((5, 5)) == (0xD8, 0xD8, 0xD4)
    red = found.picture.getpixel((5, 300))
    assert isinstance(red, tuple)
    assert red[0] > 250


def test_the_search_area_is_the_smallest_ball_around_the_window() -> None:
    window = Window(HERE[0], HERE[1], HERE[0] + 30, HERE[1] + 40)
    box = tiles3d.Box.around(window, 400)
    assert box.radius == 25
    assert swiss.from_globe(box.centre[None])[0] == pytest.approx([HERE[0] + 15, HERE[1] + 20, 400], abs=0.01)
    # North on the globe and north on the Swiss map differ a little, so the sides reach slightly further.
    corners = np.degrees(box.lonlat)
    assert swiss.from_degrees(np.column_stack([corners, [0, 0]]))[:, :2] == pytest.approx(
        np.array([HERE[:2], HERE[:2] + np.array([30, 40])]), abs=1
    )


def test_a_directory_may_carry_a_key_in_its_address() -> None:
    everywhere = {"boundingVolume": {"region": [-3, -1.5, 3, 1.5, 0, 0]}}
    replies = iter(["next.json?key=a b", "x.b3dm?key=.json"])

    def listed(_: httpx.Request) -> httpx.Response:
        root = {**everywhere, "content": {"uri": next(replies)}}
        return httpx.Response(200, content=json.dumps({"root": root}))

    with contacted(listed) as fetcher:
        found = tiles3d.find_tiles(fetcher, "https://map.invalid/a.json", Window(*HERE[:2], *HERE[:2] + 9))
    assert found == ["https://map.invalid/x.b3dm?key=.json"]


def test_a_directory_may_describe_its_areas_as_balls() -> None:
    near, far = ([*swiss.to_globe(HERE[None] + away)[0], 100] for away in (0, np.array([40_000, 0, 0])))
    tiles = [
        {"boundingVolume": {"sphere": ball}, "content": {"uri": f"{name}.b3dm"}}
        for name, ball in (("near", near), ("far", far))
    ]
    listed = {"root": {"boundingVolume": {"sphere": near}, "children": tiles}}
    with contacted(lambda _: httpx.Response(200, content=json.dumps(listed))) as fetcher:
        found = tiles3d.find_tiles(fetcher, "https://map.invalid/a.json", Window(*HERE[:2], *HERE[:2] + 9))
    assert found == ["https://map.invalid/near.b3dm"]


def test_a_pack_may_contain_an_empty_pack() -> None:
    empty = struct.pack("<4sIII", b"cmpt", 1, 16, 0)
    assert tiles3d._inner_tiles(struct.pack("<4sIII", b"cmpt", 1, 32, 1) + empty) == []


def test_a_file_of_the_next_version_is_refused_even_if_it_looks_the_same() -> None:
    data = bytearray(buildings_file(np.zeros(3)))
    assert tiles3d.buildings_in(bytes(data), {})
    data[4] = 2
    with pytest.raises(Failed, match="a file has a different format"):
        tiles3d.buildings_in(bytes(data), {})


def test_without_a_centre_numbers_count_from_the_middle_of_the_earth() -> None:
    [globe] = swiss.to_globe(HERE[None]).astype("<f4")
    features = {
        "INSTANCES_LENGTH": 1,
        "POSITION": {"byteOffset": 0},
        "SCALE": {"byteOffset": 12},
    }
    numbers = np.array([*globe, 7], "<f4").tobytes()
    [tree] = tiles3d.trees_in(tile_of(b"i3dm", features, numbers, b""))
    assert tree == pytest.approx([*swiss.from_globe(globe[None].astype(float))[0], 4.34, 7], abs=1e-3)
    [part] = tiles3d.buildings_in(buildings_file(np.zeros(3), shared=False, numbered=False), {})[0]
    assert part.positions[0] == pytest.approx(tree[:3], abs=1e-3)


def test_very_dark_colours_follow_the_straight_part_of_the_curve() -> None:
    assert tiles3d.from_hex("#0a0500")[:3] == pytest.approx((10 / 255 / 12.92, 5 / 255 / 12.92, 0), rel=1e-12)


@pytest.mark.promise("E5")
def test_after_a_lost_connection_the_same_file_is_asked_for_again() -> None:
    replies = iter([False, True])

    def shaky(_: httpx.Request) -> httpx.Response:
        if next(replies):
            return httpx.Response(200, content=b"fine")
        raise httpx.ConnectError("lost")

    with contacted(shaky) as fetcher:
        assert fetcher.get("https://map.invalid/x") == b"fine"


@pytest.mark.promise("E5")
def test_once_a_file_is_missing_the_rest_is_not_loaded_any_more() -> None:
    asked = []

    def slow(request: httpx.Request) -> httpx.Response:
        asked.append(request.url.path)
        if request.url.path == "/0":
            return httpx.Response(404)
        time.sleep(0.01)
        return httpx.Response(200)

    with pytest.raises(Failed, match="no longer has a file"), contacted(slow) as fetcher:
        fetcher.get_all(f"https://map.invalid/{number}" for number in range(200))
    assert len(asked) < 100


def test_around_a_known_point_a_building_beyond_does_not_count() -> None:
    collected = Collected(Window(102, 202, 108, 208), keep_partly_inside=True)
    assert collected.wants(np.array([[107, 207, 5], [150, 250, 9], [150, 250, 9.0]]))
    assert not collected.wants(np.array([[109, 209, 5], [150, 250, 9], [150, 250, 9.0]]))


def test_an_area_brings_all_its_buildings_and_its_photograph(
    coarse_ground: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    del coarse_ground
    e, n = np.mean(BOUNDARY, axis=0)
    houses = [[Part(np.eye(3) + np.array([e + 5 * i, n, 400]), np.array([[0, 1, 2]]))] for i in range(3)]
    far = [Part(np.eye(3) + np.array([e + 900, n, 400]), np.array([[0, 1, 2]]))]
    monkeypatch.setattr(tiles3d, "read_buildings", lambda *_: [*houses, far])
    found = import_area({"source": "swisstopo", "boundary": BOUNDARY}, Service())
    _, ground, *built = found.scene.parts
    assert len(built) == 3
    assert ground.material.texture is not None
    assert ground.material.lit is False
    assert (found.input_bytes, found.reference_error) == (0, None)
