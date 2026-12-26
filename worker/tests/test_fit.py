"""Putting a model where it belongs."""

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from wellspace_worker.fit import UNITS_M, fit
from wellspace_worker.problems import Refused
from wellspace_worker.scene import Floats

SPOTS = np.array([[0.0, 0, 0], [30, 0, 0], [30, 20, 9], [0, 20, 9]])


def real(angle: float, scale: float, shift: Floats) -> Floats:
    turn = np.array([[np.cos(angle), np.sin(angle), 0], [-np.sin(angle), np.cos(angle), 0], [0, 0, 1]])
    return np.asarray(SPOTS @ turn * scale + shift)


@pytest.mark.promise("T4")
@given(st.floats(-3.1, 3.1), st.floats(0.05, 20), st.floats(-500, 500))
def test_a_model_is_turned_scaled_and_moved_into_place(angle: float, scale: float, shift: float) -> None:
    wanted = real(angle, scale, np.array([shift, -shift, 400]))
    found = fit(SPOTS, wanted)
    placed = SPOTS @ found.matrix[:3, :3].T + found.matrix[:3, 3]
    assert np.linalg.norm(placed - wanted, axis=1).max() == pytest.approx(found.error, abs=1e-9)
    # A scale that is nearly that of a unit counts as the unit.
    assert found.error < 0.031 * 40 * scale
    assert found.matrix[2, :2].tolist() == found.matrix[:2, 2].tolist() == [0, 0]
    assert found.matrix[2, 2] > 0
    assert found.matrix.shape == (4, 4)
    assert found.matrix[3].tolist() == [0, 0, 0, 1]


@pytest.mark.promise("T4")
@pytest.mark.parametrize("unit", UNITS_M.values(), ids=UNITS_M)
def test_a_common_unit_is_kept_exactly(unit: float) -> None:
    found = fit(SPOTS / unit, real(1, 1.02, np.zeros(3)))
    assert np.linalg.norm(found.matrix[:3, 0]) == pytest.approx(unit, rel=1e-12)


def advice(model: Floats, wanted: Floats) -> str:
    with pytest.raises(Refused) as refusal:
        fit(model, wanted)
    return refusal.value.code


@pytest.mark.promise("T5")
def test_spots_that_say_nothing_or_contradict_each_other_are_refused() -> None:
    wanted = real(0, 1, np.zeros(3))
    above_each_other = np.array([[0.0, 0, n] for n in range(4)])
    assert advice(above_each_other, wanted) == "no_scale"
    assert advice(SPOTS, above_each_other) == "no_scale"
    assert advice(SPOTS, wanted[[1, 0, 2, 3]]) == "reference_points_do_not_fit"
    lying = SPOTS[:, [0, 2, 1]]
    assert advice(lying, wanted) == "reference_points_do_not_fit"


@pytest.mark.promise("T5")
@pytest.mark.parametrize("far", [0.0, 2_600_000.0])
def test_real_spots_on_top_of_each_other_are_refused_wherever_they_are(far: float) -> None:
    assert advice(SPOTS, np.array([[far, far, n] for n in range(4)])) == "no_scale"


@pytest.mark.promise("T5")
@pytest.mark.parametrize(("size", "allowed"), [(30, 2.0), (200, 10.0)])
def test_large_places_may_be_off_by_a_twentieth_small_ones_by_two_metres(size: float, allowed: float) -> None:
    square = np.array([[0.0, 0, 0], [size, 0, 0], [size, size, 0], [0, size, 0]])
    # Two opposite corners up and two down: the error is exactly this, and no turn or scale helps.
    bent = square + np.array([[0, 0, 1], [0, 0, -1], [0, 0, 1], [0, 0, -1]]) * allowed
    assert fit(square, bent * [1, 1, 0.99]).error == pytest.approx(allowed * 0.99)
    # Heights far above the sea make a place no larger.
    assert advice(square, bent * [1, 1, 1.01] + [0, 0, 2_000]) == "reference_points_do_not_fit"
