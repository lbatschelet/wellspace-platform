"""Contract D: what a finished place promises the 3D view."""

import json
from pathlib import Path

import numpy as np
import pytest

from tests.builders import SPOT, as_glb, block, bumpy, model_task, picture
from tests.viewing import document, pieces, tap, triangles
from wellspace_worker import contracts, place_write
from wellspace_worker.model import import_model
from wellspace_worker.place_write import FIRST_VIEW_LIMIT, Description, Written, write_place
from wellspace_worker.problems import Refused
from wellspace_worker.scene import Material, Part, Scene

RING = [(SPOT[0], SPOT[1]), (SPOT[0] + 100, SPOT[1]), (SPOT[0] + 100, SPOT[1] + 100)]
DESCRIPTION = Description(SPOT, RING, [{"text": "Test"}])


@pytest.mark.promise("D1")
def test_a_place_has_the_same_form_whatever_it_was_made_from(
    tmp_path: Path, area: tuple[Path, Written]
) -> None:
    data = as_glb(Scene([block((0, 0, 0), (20, 10, 6))]))
    (tmp_path / "model.glb").write_bytes(data)
    model = import_model(model_task(data), tmp_path)
    write_place(model.scene, model.description, tmp_path / "own")
    own, official = document(tmp_path / "own", "place.json"), document(area[0], "place.json")
    for place in (own, official):
        contracts.check("place", place)
    assert own.keys() == official.keys()
    for folder in (tmp_path / "own", area[0]):
        tileset = document(folder, "tileset.json")
        assert tileset["asset"] == {"version": "1.1"}
        named = {tile["content"]["uri"] for tile in [tileset["root"], *tileset["root"].get("children", [])]}
        assert named | {"place.json", "tileset.json"} == {path.name for path in folder.iterdir()}


@pytest.mark.promise("D4", "E6")
def test_a_large_place_starts_with_a_coarse_view(tmp_path: Path) -> None:
    noise = Material(texture=picture(1500))
    wall = Part(
        np.array([[0, 0, 0], [100, 0, 0], [0, 0, 30.0]]), np.array([[0, 1, 2]]), noise, uvs=np.eye(3)[:, :2]
    )
    place = write_place(Scene([bumpy(300), wall]), DESCRIPTION, tmp_path).place
    size = place["size"]
    assert size["first_view_bytes"] <= FIRST_VIEW_LIMIT
    shown_first = (tmp_path / "first.glb").stat().st_size + (tmp_path / "tileset.json").stat().st_size
    assert size["first_view_bytes"] == shown_first
    root = document(tmp_path, "tileset.json")["root"]
    assert root["refine"] == "REPLACE"
    assert root["content"]["uri"] == "first.glb"
    assert len(root["children"]) > 1
    coarse, fine = pieces(tmp_path, finest=False), pieces(tmp_path)
    assert len(triangles(coarse)) < len(triangles(fine)) / 1.5
    # Coarse, but the same place.
    low, high = triangles(coarse).min(axis=(0, 1)), triangles(coarse).max(axis=(0, 1))
    assert low == pytest.approx(SPOT, abs=2)
    assert high == pytest.approx(SPOT + np.array([100, 100, 30]), abs=2)


@pytest.mark.promise("D4")
def test_the_coarse_view_is_reduced_until_it_is_small_enough(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(place_write, "FIRST_VIEW_LIMIT", 100_000)
    place = write_place(Scene([bumpy(150)]), DESCRIPTION, tmp_path).place
    assert place["size"]["first_view_bytes"] <= 100_000


@pytest.mark.promise("D3")
def test_reducing_and_cutting_into_pieces_keeps_taps_within_10_cm(tmp_path: Path) -> None:
    field = bumpy(200)
    write_place(Scene([field]), DESCRIPTION, tmp_path)
    parts = pieces(tmp_path)
    for corner in field.positions[1234::4321]:
        spot = corner + SPOT + [0.001, 0.001, 0]
        assert abs(tap(parts, spot[0], spot[1])[2] - spot[2]) < 0.1


@pytest.mark.promise("C3")
def test_a_place_that_stays_too_large_is_refused_with_advice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(place_write, "REFUSE_TOTAL", 200_000)
    with pytest.raises(Refused, match="smaller area") as refusal:
        write_place(Scene([bumpy(200)]), DESCRIPTION, tmp_path)
    assert refusal.value.code == "place_too_large"


def test_a_heavy_place_comes_with_a_warning(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(place_write, "WARN_TOTAL", 1000)
    (warning,) = write_place(Scene([bumpy(20)]), DESCRIPTION, tmp_path).warnings
    assert warning["code"] == "place_is_heavy"


def test_a_photograph_is_cut_into_pieces_without_moving(tmp_path: Path) -> None:
    """Left half red, right half blue: the pieces of the ground show the same."""
    image = picture(1).resize((400, 400))
    image.paste("red", (0, 0, 200, 400))
    image.paste("blue", (200, 0, 400, 400))
    side = 400.0
    ground = bumpy(20, side)
    uvs = ground.positions[:, :2] / side * [1, -1] + [0, 1]
    photo = Part(ground.positions, ground.faces, Material(texture=image, lit=False), uvs=uvs)
    write_place(Scene([photo]), DESCRIPTION, tmp_path)
    parts = pieces(tmp_path)
    assert len(parts) > 4
    for part in parts:
        assert part.uvs is not None
        assert part.material.texture is not None
        face = part.faces[0]
        x = part.positions[face, 0].mean() - SPOT[0]
        u, v = part.uvs[face].mean(axis=0) * part.material.texture.size
        red, _, blue = part.material.texture.convert("RGB").getpixel((int(u), int(v)))  # type: ignore[misc]  # may be a number or colours
        assert (red > blue) == (x < side / 2)


def test_the_same_scene_gives_the_same_files(tmp_path: Path) -> None:
    for name in ("a", "b"):
        write_place(Scene([bumpy(60)]), DESCRIPTION, tmp_path / name)
    for path in (tmp_path / "a").iterdir():
        assert path.read_bytes() == (tmp_path / "b" / path.name).read_bytes()
    assert json.loads((tmp_path / "a" / "place.json").read_text())["start_view"]["distance"] > 0


def test_where_nothing_stands_there_is_no_file(tmp_path: Path) -> None:
    """Two detailed corners of a large area, and a part without triangles."""
    far = bumpy(180)
    far = Part(far.positions + np.array([900, 900, 0]), far.faces)
    nothing = Part(np.zeros((0, 3)), np.zeros((0, 3), int))
    write_place(Scene([bumpy(180), far, nothing]), DESCRIPTION, tmp_path)
    assert {path.name for path in tmp_path.glob("piece-*")} == {"piece-0-0.glb", "piece-1-1.glb"}
