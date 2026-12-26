"""Own models: refusals, position, units."""

from pathlib import Path
from typing import Any

import numpy as np
import pytest

from tests.builders import SPOT, as_glb, block, house, job, model_task, picture, position, turned
from tests.viewing import document, pieces, tap
from wellspace_worker import model
from wellspace_worker.jobs import Limits, run
from wellspace_worker.model import Imported, import_model, outline
from wellspace_worker.place_write import Written, write_place
from wellspace_worker.problems import Problem, Refused
from wellspace_worker.scene import Material, Scene


def imported(folder: Path, data: bytes, task: dict[str, Any] | None = None) -> Imported:
    folder.mkdir(exist_ok=True)
    (folder / "model.glb").write_bytes(data)
    return import_model(task or model_task(data), folder)


def written(folder: Path, data: bytes, task: dict[str, Any] | None = None) -> Written:
    read = imported(folder / "input", data, task)
    return write_place(read.scene, read.description, folder / "place")


@pytest.mark.promise("D3", "D2")
@pytest.mark.parametrize("angle", [0.0, 0.7, 3.0])
@pytest.mark.parametrize("scale", [1.0, 0.001], ids=["metres", "millimetres"])
def test_a_tap_on_a_known_point_gives_its_swiss_coordinate(
    tmp_path: Path, angle: float, scale: float
) -> None:
    drawn = Scene([part.moved(np.diag([1 / scale, 1 / scale, 1 / scale, 1])) for part in house().parts])
    data = as_glb(drawn)
    points = [[x / scale, y / scale, z / scale] for x, y, z in ([0, 0, 0], [20, 0, 0], [20, 10, 6])]
    written(tmp_path, data, model_task(data, points, angle=angle, scale=scale))
    parts = pieces(tmp_path / "place")
    for known in ([5, 5, 6], [19, 9, 9], [1, 1, 6]):
        real = turned([value / scale for value in known], angle=angle, scale=scale)
        assert np.linalg.norm(tap(parts, real[0], real[1]) - real) < 0.1


@pytest.mark.promise("D2")
def test_metres_and_up_is_up(tmp_path: Path) -> None:
    place = written(tmp_path, as_glb(house())).place
    low, high = (np.array([place["extent"][end][key] for key in "enh"]) for end in ("min", "max"))
    assert high - low == pytest.approx([20, 10, 9], abs=0.05)
    assert low == pytest.approx(SPOT, abs=0.05)
    # The tower stands on the roof, not under the floor.
    parts = pieces(tmp_path / "place")
    assert tap(parts, SPOT[0] + 19, SPOT[1] + 9)[2] == pytest.approx(SPOT[2] + 9, abs=0.05)


@pytest.mark.promise("D2")
def test_a_model_that_was_drawn_with_z_up_stands_upright_too(tmp_path: Path) -> None:
    # Such a file says "y up" but means z: seen through the file's rules, the house lies on its side.
    lying = Scene(
        [
            part.moved(np.array([[1.0, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]]))
            for part in house().parts
        ]
    )
    data = as_glb(lying)
    task = model_task(data)
    task["up_axis"] = "z"
    for point, drawn in zip(task["reference_points"], ([0, 0, 0], [20, 0, 0], [20, 10, 6]), strict=True):
        point["model"] = drawn
    size = written(tmp_path, data, task).dimensions
    assert size == pytest.approx([20, 10, 9], abs=0.05)


def without_extension(data: bytes) -> bytes:
    return data.replace(b"EXT_meshopt_compression", b"XYZ_meshopt_compression")


REFUSALS: dict[str, tuple[bytes, str]] = {
    "unreadable_file": (b"PK not a model", "Export it again as GLB"),
    "unsupported_feature": (without_extension(as_glb(house())), "Switch it off"),
    "empty_model": (as_glb(Scene([])), "no surfaces"),
}


@pytest.mark.promise("C3")
@pytest.mark.parametrize("code", REFUSALS)
def test_a_bad_file_is_refused_with_advice(tmp_path: Path, code: str) -> None:
    data, advice = REFUSALS[code]
    result = run(job(tmp_path, data), Limits())
    assert result is not None
    assert result["outcome"] == "refused"
    assert result["problems"][0]["code"] == code
    assert advice in result["problems"][0]["message"]


@pytest.mark.promise("C3")
def test_points_on_top_of_each_other_leave_the_scale_open(tmp_path: Path) -> None:
    data = as_glb(house())
    with pytest.raises(Refused, match="far apart") as refusal:
        imported(tmp_path, data, model_task(data, [[1, 1, 0], [1, 1, 3], [1, 1, 6]]))
    assert refusal.value.code == "no_scale"


@pytest.mark.promise("C3")
def test_points_that_contradict_each_other_are_refused(tmp_path: Path) -> None:
    data = as_glb(house())
    task = model_task(data)
    task["reference_points"][0]["position"], task["reference_points"][1]["position"] = (
        task["reference_points"][1]["position"],
        task["reference_points"][0]["position"],
    )
    with pytest.raises(Refused, match="which way is up") as refusal:
        imported(tmp_path, data, task)
    assert refusal.value.code == "reference_points_do_not_fit"


@pytest.mark.promise("C3")
def test_a_model_outside_the_boundary_is_refused(tmp_path: Path) -> None:
    data = as_glb(house())
    task = model_task(data) | {
        "boundary": [[2_600_000, 1_200_000], [2_600_050, 1_200_000], [2_600_000, 1_200_050]]
    }
    with pytest.raises(Refused, match="outside the boundary") as refusal:
        imported(tmp_path, data, task)
    assert refusal.value.code == "model_outside_boundary"


def test_a_file_changed_on_the_way_is_noticed(tmp_path: Path) -> None:
    task = model_task(as_glb(house())) | {"sha256": "0" * 64}
    with pytest.raises(Problem, match="upload it again"):
        imported(tmp_path, as_glb(house()), task)


def test_slightly_wrong_points_do_not_change_the_size_of_a_model_in_metres(tmp_path: Path) -> None:
    data = as_glb(house())
    task = model_task(data)
    task["reference_points"][1]["position"]["e"] += 0.2
    assert written(tmp_path, data, task).dimensions == pytest.approx([20, 10, 9], abs=0.05)


def test_without_a_boundary_the_outline_of_the_model_counts(tmp_path: Path) -> None:
    ring = np.array(imported(tmp_path, as_glb(house())).description.boundary)
    expected = SPOT[:2] + np.array([[0, 0], [20, 0], [20, 10], [0, 10]])
    assert ring == pytest.approx(expected, abs=0.02)


def test_an_outline_is_given_in_whole_centimetres() -> None:
    corners = np.array([[0.123, 0], [5.0049, 0.001], [0, 5.0051]])
    assert outline(corners) == [(0, 5.01), (0.12, 0), (5, 0)]


def test_a_boundary_may_just_touch_the_model() -> None:
    parts, origin = house().parts, np.array([100.0, 200, 0])
    for corner, away in (([120.0, 210], 1), ([100.0, 200], -1)):
        e, n = corner
        ring = [[e, n], [e + 5 * away, n], [e, n + 5 * away]]
        assert model._boundary(ring, parts, origin) == [tuple(each) for each in ring]
        gap = [[east + 0.01 * away, north] for east, north in ring]
        with pytest.raises(Refused, match="outside the boundary"):
            model._boundary(gap, parts, origin)


def test_an_outline_of_a_line_is_refused() -> None:
    with pytest.raises(Refused, match="only a line"):
        outline(np.array([[0.0, 0], [1, 1], [2, 2]]))


@pytest.mark.promise("D1")
def test_pictures_and_glass_survive(tmp_path: Path) -> None:
    glass = Material(color=(0.5, 0.7, 1, 0.3), transparent=True)
    uvs = np.random.default_rng(3).random((8, 2))
    wall = block((0, 0, 0), (20, 10, 6), Material(texture=picture()))
    wall = type(wall)(wall.positions, wall.faces, wall.material, uvs=uvs)
    data = as_glb(Scene([wall, block((25, 0, 0), (30, 10, 6), glass)]))
    written(tmp_path, data)
    materials = {part.material.transparent: part.material for part in pieces(tmp_path / "place")}
    assert materials[False].texture is not None
    assert materials[True].color == pytest.approx(glass.color)
    assert document(tmp_path / "place", "place.json")["credits"] == [{"text": "Test model"}]


def test_positions_are_written_in_the_shared_form() -> None:
    assert position(SPOT) == {"e": SPOT[0], "n": SPOT[1], "h": SPOT[2]}


@pytest.mark.promise("C3")
def test_a_file_that_is_too_large_is_refused_unread(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data = as_glb(house())
    monkeypatch.setattr(model, "MOST_BYTES", len(data) - 1)
    with pytest.raises(Refused, match="Reduce the model") as refusal:
        imported(tmp_path, data)
    assert refusal.value.code == "file_too_large"


def test_a_boundary_that_was_drawn_stays_as_it_is(tmp_path: Path) -> None:
    ring = [(SPOT[0], SPOT[1]), (SPOT[0] + 9, SPOT[1]), (SPOT[0], SPOT[1] + 9)]
    data = as_glb(house())
    task = model_task(data) | {"boundary": ring}
    assert imported(tmp_path, data, task).description.boundary == ring
