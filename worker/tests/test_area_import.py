"""From the sheet of a source to the scene, with a small invented map service."""

import gzip
import struct
from typing import Any

import httpx
import numpy as np
import pytest
from PIL import Image

from tests.builders import block
from tests.invented import LAYER, POINT, SHEET, contacted
from tests.services import Service, answer
from wellspace_worker.area import check, importer, sheets, swiss, terrain
from wellspace_worker.area.fetch import Fetcher
from wellspace_worker.area.importer import Collected, Contribution
from wellspace_worker.area.sheets import Layer
from wellspace_worker.area.window import Window
from wellspace_worker.problems import Failed, Refused
from wellspace_worker.scene import Floats, Material, Part

# The ground


def ground_file(
    heights: tuple[float, float], corners: list[list[int]], faces: list[int], wide: bool = False
) -> bytes:
    """`corners` in steps of the format, from 0 to 32767; `faces` as the format counts them."""
    steps = np.diff(np.array(corners).T, axis=1, prepend=0)
    coded = ((steps << 1) ^ (steps >> 31)).astype("<u2").tobytes()
    data = struct.pack("<24x2f56xI", *heights, len(corners)) + coded
    if wide:
        data += b"\0" * (-len(data) % 4)
    kind = "<u4" if wide else "<u2"
    return data + struct.pack("<I", len(faces) // 3) + np.array(faces, dtype=kind).tobytes()


FULL = 32767
SQUARE = [[0, 0, 0], [FULL, 0, 0], [FULL, FULL, FULL], [0, FULL, FULL]]
"""Rises to the north."""
TWO = [0, 0, 0, 2, 0, 2]
"""The triangles 0 1 2 and 1 3 1 in the way the format counts. See `expected_faces`."""


def expected_faces(codes: list[int]) -> list[int]:
    highest, faces = 0, []
    for code in codes:
        faces.append(highest - code)
        highest += code == 0
    return faces


@pytest.mark.promise("E3")
@pytest.mark.parametrize("zipped", [False, True])
def test_the_ground_lies_where_the_file_says(zipped: bool) -> None:
    data = ground_file((400, 500), SQUARE, TWO)
    zoom, x, y = 14, 17157, 12479
    positions, faces = terrain.terrain_in(gzip.compress(data) if zipped else data, zoom, x, y)
    west, south, width = -180 + x * 180 / 2**14, -90 + y * 180 / 2**14, 180 / 2**14
    corners = np.array([[0, 0, 400], [width, 0, 400], [width, width, 500], [0, width, 500]])
    assert positions == pytest.approx(swiss.from_degrees(corners + np.array([west, south, 0])), abs=1e-3)
    assert faces.tolist() == np.reshape(expected_faces(TWO), (-1, 3)).tolist()


def test_large_ground_files_count_their_corners_differently(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(terrain, "LARGE_TILE", 4)
    five = [*SQUARE, [5, 5, 5]]
    for corners, wide in ((five, True), ([*five, [6, 6, 6]], True), (SQUARE, False)):
        faces = terrain.terrain_in(ground_file((0, 1), corners, TWO, wide), 14, 17157, 12479)[1]
        assert faces.reshape(-1).tolist() == expected_faces(TWO)


def test_a_triangle_may_use_the_last_corner_but_none_beyond() -> None:
    def read(faces: list[int], corners: int = 4) -> Any:
        return terrain.terrain_in(ground_file((0, 1), SQUARE[:corners], faces), 14, 17157, 12479)

    assert read([0, 0, 0], 3)[1].tolist() == [[0, 1, 2]]
    assert len(read([])[1]) == 0
    for faces, corners in (([0, 0, 0, 0, 1, 1], 3), ([1, 0, 0], 4)):
        with pytest.raises(Failed, match="the ground has a different format"):
            read(faces, corners)


def test_neighbouring_pieces_of_ground_become_one(monkeypatch: pytest.MonkeyPatch) -> None:
    """Four pieces meet in the window. The height of each says which one it is."""
    zoom, x, y = 16, 68630, 49917
    corner = [-180 + (x + 1) * 180 / 2**zoom, -90 + (y + 1) * 180 / 2**zoom, 0]
    [(e, n, _)] = swiss.from_degrees(np.array([corner])).tolist()

    def piece(request: httpx.Request) -> httpx.Response:
        level, column, row = map(int, request.url.path.strip("/").split("/"))
        height = level * 100 + (column - x) * 10 + row - y
        return httpx.Response(200, content=ground_file((height, height), SQUARE, [0, 0, 0]))

    monkeypatch.setattr(terrain, "MOST_TILES", 4)
    with contacted(piece) as fetcher:
        window = Window(e - 20, n - 20, e + 20, n + 20)
        part = terrain.read_terrain(fetcher, "https://map.invalid/{z}/{x}/{y}", zoom, window)
    assert part.positions[part.faces][:, :, 2].tolist() == [[h] * 3 for h in (1600, 1601, 1610, 1611)]
    # The corner where all four meet.
    assert part.positions[[2, 5, 11, 12], :2] == pytest.approx(np.array([[e, n]] * 4), abs=1e-3)


# Putting it together


def flat(height: float, west: float = 60, south: float = 160) -> Part:
    corners = np.array([[0, 0, 0], [100, 0, 0], [100, 100, 0], [0, 100, 0.0]])
    corners += np.array([west, south, height])
    return Part(corners, np.array([[0, 1, 2], [0, 2, 3]]))


def test_the_layers_are_joined_around_the_middle() -> None:
    window = Window(80.5, 180.5, 120.0, 230.0)
    house = block((100, 200, 30), (105, 206, 40))
    trees = np.array([[101.0, 202, 31, 5, 8]])
    collected = Collected(window, ground=flat(30.7), buildings=[house], trees=trees)
    origin, scene = importer._assemble(collected)
    assert origin.tolist() == [100, 205, 30]
    walls, ground, built = scene.parts
    assert walls.material.color == pytest.approx((0.694, 0.645, 0.558, 1), abs=0.01)
    assert (ground.material, ground.uvs) == (Material(), None)
    assert ground.positions.min(axis=0) == pytest.approx([-19.5, -24.5, 0.7])
    assert ground.positions.max(axis=0) == pytest.approx([20, 25, 0.7])
    assert walls.positions.min(axis=0) == pytest.approx([-19.5, -24.5, 0.7 - 6])
    assert built.positions.tolist() == (house.positions - origin).tolist()
    assert built.material == house.material
    assert [copies.places[0, :5].tolist() for copies in scene.copies] == [[1, -3, 1, 5, 8]] * 2


def test_the_photograph_covers_the_ground_exactly() -> None:
    photo = Material(texture=Image.new("RGB", (4, 4)), lit=False)
    collected = Collected(Window(80, 180, 120, 230), ground=flat(30), photo=photo)
    _, ground = importer._assemble(collected)[1].parts
    assert ground.material is photo
    assert ground.uvs is not None
    share = np.column_stack([(ground.positions[:, 0] + 20) / 40, (25 - ground.positions[:, 1]) / 50])
    assert ground.uvs == pytest.approx(share)


@pytest.mark.promise("E7")
def test_the_size_and_the_reach_of_a_source_are_exact() -> None:
    sheet = sheets.parse(SHEET)

    def box(west: float, south: float, east: float, north: float) -> Floats:
        return np.array([[west, south], [east, south], [east, north]])

    importer.check_size(sheet, box(0, 0, 500, 500))
    importer.check_size(sheet, box(500, 1500, 1000, 2000))
    with pytest.raises(Refused, match=r"^The area is 502 m long\. At most 500 m is possible"):
        importer.check_size(sheet, box(0, 0, 10, 501.6))
    for outside in (box(-1, 0, 9, 9), box(0, -1, 9, 9), box(900, 0, 1001, 9), box(0, 1900, 9, 2001)):
        with pytest.raises(Refused, match=r"^Invented does not cover all of this area"):
            importer.check_size(sheet, outside)


@pytest.mark.promise("E4")
def test_every_owner_gets_one_line_with_the_age_of_the_data() -> None:
    def layer(name: str, credit: str, url: str = "u") -> Layer:
        return Layer(name, "", "", credit, url, {})

    lines = importer._credits(
        [
            Contribution(layer("ground", "© A"), "2025-02-01"),
            Contribution(layer("photo", "© B", "b"), "2024"),
            Contribution(layer("trees", "© A"), "2026-01-31"),
            Contribution(layer("houses", "© A"), ""),
        ]
    )
    assert lines == [
        {"text": "© A (ground 2025, trees 2026, houses)", "url": "u", "data_date": "2026-01-31"},
        {"text": "© B (photo 2024)", "url": "b"},
    ]


def test_the_newest_edition_counts() -> None:
    urls = [
        "https://map.invalid/20250102/x",
        "https://map.invalid/20260304/x",
        "https://map.invalid/20240506/x",
        "https://map.invalid/x",
    ]
    assert importer._edition(urls) == "2026-03-04"
    assert importer._edition(["https://map.invalid/x"]) == ""


# Known points


@pytest.mark.promise("E3")
def test_known_points_are_compared_with_their_own_layer(monkeypatch: pytest.MonkeyPatch) -> None:
    """The invented service puts the ground 2 m too low and a house at the right spot, and has no trees."""

    def ground(fetcher: Fetcher, layer: Layer, collected: Collected) -> None:
        assert fetcher.get("https://map.invalid/9") == b"asked"
        assert layer.options == {"zoom": 9}
        assert collected.window == Window(102, 202, 108, 208)
        assert collected.keep_partly_inside
        collected.ground = flat(28)

    def houses(_fetcher: Fetcher, _layer: Layer, collected: Collected) -> None:
        collected.buildings = [flat(50), flat(30.25)]

    readers = {"some": ground, "houses": houses, "trees": lambda *_: None}
    monkeypatch.setattr(check, "READERS", readers)
    layers = [LAYER | {"zoom": 9}, *(LAYER | {"name": name, "reader": name} for name in ("houses", "trees"))]
    points = [POINT | {"layer": name} for name in ("ground", "houses", "trees")]
    sheet = sheets.parse(SHEET | {"layers": layers, "known_points": points})
    found = check.check_known_points(sheet, Service({".": answer(200, b"asked")}))
    assert [each.distance_m for each in found] == [2, 0.25, float("inf")]
    assert [each.fits for each in found] == [False, True, False]
    assert [each.point for each in found] == list(sheet.known_points)
    assert check.Checked(sheet.known_points[0], 0.3).fits
