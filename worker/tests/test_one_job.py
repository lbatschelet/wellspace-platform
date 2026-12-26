"""The process that does one job, looked at from inside. test_jobs.py runs it for real."""

import json
import os
import resource
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from jsonschema import ValidationError

from tests.builders import JOB_ID, SPOT, as_glb, house, job, model_task
from tests.services import BOUNDARY
from tests.viewing import document
from wellspace_worker import confined, contracts, one_job
from wellspace_worker.area import contract as area
from wellspace_worker.model import Imported, import_model, outline
from wellspace_worker.place_write import Description
from wellspace_worker.problems import Refused


@pytest.fixture(autouse=True)
def hooks(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """What was asked to watch this process. A real hook could never be taken away again."""
    found: list[Any] = []
    monkeypatch.setattr(sys, "addaudithook", found.append)
    return found


@pytest.mark.promise("C6", "C9")
def test_an_upload_is_written_and_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, hooks: list[Any]
) -> None:
    clock = iter([100.0, 112.34])
    monkeypatch.setattr(time, "monotonic", lambda: next(clock))
    data = as_glb(house())
    task = model_task(data)
    task["reference_points"][0]["position"]["e"] += 0.3
    folder = job(tmp_path, data, task)
    result = one_job.do(document(folder, "job.json"), folder)
    contracts.check("job-result", result)
    error = result["report"].pop("reference_error_m")
    assert 0.1 < error < 0.3
    assert error == round(error, 3) != round(error, 2)
    assert result["report"].pop("dimensions_m") == pytest.approx([20, 10, 9], abs=0.1)
    assert result == {
        "format": 1,
        "job": JOB_ID,
        "outcome": "finished",
        "problems": [],
        # Two blocks, of which the smaller one stands on the larger one.
        "report": {
            "input_bytes": len(data),
            "triangles": 24,
            "seconds": 12.3,
        },
    }
    assert document(folder / "output", "place.json")["credits"] == [{"text": "Test model"}]
    assert hooks == [confined.refuse_internet]


@pytest.mark.promise("C6", "C9")
def test_an_area_keeps_the_internet_and_has_no_reference_points(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, hooks: list[Any]
) -> None:
    asked = {"kind": "area", "source": "swisstopo", "boundary": BOUNDARY}

    def import_area(task: dict[str, Any]) -> Imported:
        assert task == asked
        ring = [(e, n) for e, n in BOUNDARY]
        return Imported(house(), Description(SPOT, ring, [{"text": "Test"}]), 0)

    monkeypatch.setattr(area, "import_area", import_area)
    result = one_job.do({"id": JOB_ID, "task": asked}, tmp_path)
    assert (result["outcome"], result["report"]["reference_error_m"]) == ("finished", None)
    assert hooks == []


@pytest.mark.promise("C8")
def test_the_limits_hold_for_memory_and_time(monkeypatch: pytest.MonkeyPatch) -> None:
    done: list[Any] = []
    monkeypatch.setattr(resource, "setrlimit", lambda what, both: done.append((what, both)))
    monkeypatch.setattr(os, "nice", done.append)
    confined.limit(100, 60)
    mebibytes_100 = 104_857_600
    assert done == [
        (resource.RLIMIT_AS, (mebibytes_100, mebibytes_100)),
        (resource.RLIMIT_CPU, (60, 60)),
        10,
    ]


@pytest.mark.promise("C1", "C8")
def test_the_process_limits_itself_first_and_then_leaves_a_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = job(tmp_path, as_glb(house()))
    steps: list[Any] = []
    result = {"format": 1, "job": JOB_ID, "outcome": "finished", "problems": [], "report": {}}

    def do(asked: dict[str, Any], where: Path) -> dict[str, Any]:
        steps.append((asked["id"], where))
        return result

    monkeypatch.setattr(sys, "argv", ["one_job", str(folder), "4000", "60"])
    monkeypatch.setattr(one_job, "limit", lambda *limits: steps.append(limits))
    monkeypatch.setattr(one_job, "do", do)
    one_job.main()
    assert steps == [(4000, 60), (JOB_ID, folder)]
    assert document(folder, "child-result.json") == result


@pytest.mark.promise("C1")
def test_a_result_that_breaks_the_contract_is_not_left_behind(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = job(tmp_path, as_glb(house()))
    monkeypatch.setattr(sys, "argv", ["one_job", str(folder), "4000", "60"])
    monkeypatch.setattr(one_job, "limit", lambda *_: None)
    monkeypatch.setattr(one_job, "do", lambda *_: {"format": 1, "job": JOB_ID, "outcome": "splendid"})
    with pytest.raises(ValidationError):
        one_job.main()
    assert not (folder / "child-result.json").exists()


# Own models


@pytest.mark.promise("C3")
@pytest.mark.parametrize(
    ("west", "south", "fits"),
    [
        *((0, 0, True), (19, 9, True), (-9.9, 0, True), (0, -9.9, True), (19.9, 9.9, True)),
        *((-11, 0, False), (0, -11, False), (21, 0, False), (0, 11, False)),
    ],
)
def test_a_boundary_has_to_touch_the_model_on_both_axes(
    tmp_path: Path, west: float, south: float, fits: bool
) -> None:
    """The house is 20 m wide and 10 m deep, the boundary 10 m each way."""
    data = as_glb(house())
    (tmp_path / "model.glb").write_bytes(data)
    e, n = SPOT[0] + west, SPOT[1] + south
    task = model_task(data) | {"boundary": [[e, n], [e + 10, n], [e + 10, n + 10], [e, n + 10]]}
    if fits:
        assert len(import_model(task, tmp_path).description.boundary) == 4
        return
    with pytest.raises(Refused) as refusal:
        import_model(task, tmp_path)
    assert refusal.value.code == "model_outside_boundary"


def test_a_file_of_exactly_the_largest_size_is_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data = as_glb(house())
    (tmp_path / "model.glb").write_bytes(data)
    monkeypatch.setattr("wellspace_worker.model.MOST_BYTES", len(data))
    assert import_model(model_task(data), tmp_path).input_bytes == len(data)


def test_an_outline_leaves_out_dents_and_spots_inside() -> None:
    corners = [(0.0, 0.0), (0.3, 0.0), (0.4, 0.2), (0.1, 0.4)]
    others = [(0.2, 0.1), (0.15, 0.0), (0.2, 0.2), (0.004, 0.001)]
    assert outline(np.array(others + corners)) == corners
    assert outline(np.array([(0.0, 0.0), (3.0, 0.0), (0.0, 4.0)])) == [(0, 0), (3, 0), (0, 4)]


@pytest.mark.parametrize(("spots", "corners"), [(500, 500), (501, 251)])
def test_a_round_outline_has_at_most_500_corners(spots: int, corners: int) -> None:
    angles = np.arange(spots) / spots * 2 * np.pi
    circle = np.column_stack([np.cos(angles), np.sin(angles)]) * 10_000
    ring = outline(circle)
    assert len(ring) == corners
    assert np.hypot(*np.array(ring).T) == pytest.approx(10_000, abs=0.01)


def test_the_contracts_may_lie_elsewhere(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("WELLSPACE_CONTRACTS", raising=False)
    assert json.loads((contracts.folder() / "job.schema.json").read_text())
    monkeypatch.setenv("WELLSPACE_CONTRACTS", str(tmp_path))
    assert contracts.folder() == tmp_path
