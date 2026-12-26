"""Heights of houses and crowns, from which the server computes shade."""

import zlib

import numpy as np
import pytest

from tests.scans import PLANTS, field
from wellspace_worker.area import skyline
from wellspace_worker.area.scans import Scan
from wellspace_worker.area.window import Window
from wellspace_worker.scene import Floats
from wellspace_worker.shade_map import ShadeMap

HOUSE, BRIDGE, WIRE = 6, 17, 14
WINDOW = Window(100, 200, 120, 210)


def points(*rows: tuple[float, float, float, int]) -> Floats:
    """East and north are counted from the corner of the window."""
    return np.asarray(np.array(rows) + np.array([100, 200, 0, 0]))


BARE = field(20)[field(20)[:, 1] < 210]


def mapped(*parts: Floats) -> ShadeMap:
    everything = np.concatenate(parts)
    found = skyline.shade_map(Scan(everything[:, :3], everything[:, 3], "2024"), WINDOW)
    assert found is not None
    return found


@pytest.mark.promise("E9")
def test_each_cell_knows_its_highest_solid_thing() -> None:
    roof = points(
        (3.1, 1.2, 412, HOUSE), (3.3, 1.4, 409, HOUSE), (8.2, 4.2, 405, BRIDGE), (9.2, 4.2, 420, WIRE)
    )
    found = mapped(BARE, roof)
    expected = np.full((20, 40), 400.0)
    expected[2, 6], expected[8, 16] = 412, 405
    assert found.solid.tolist() == expected.tolist()
    assert (found.west, found.south, found.cell, found.scanned) == (100, 200, 0.5, "2024")
    assert np.isnan(found.lowest_leaf).all()
    assert np.isnan(found.highest_leaf).all()


@pytest.mark.promise("E9")
def test_each_cell_knows_where_its_leaves_begin_and_end() -> None:
    leaves = points(
        *[(5.1, 6.1, height, PLANTS) for height in (401.9, 402, 407, 445, 445.1)],
        (7.1, 6.1, 401.5, PLANTS),
        (9.1, 6.1, 404, HOUSE),
    )
    found = mapped(BARE, leaves)
    assert np.argwhere(np.isfinite(found.lowest_leaf)).tolist() == [[12, 10]]
    assert np.argwhere(np.isfinite(found.highest_leaf)).tolist() == [[12, 10]]
    assert (found.lowest_leaf[12, 10], found.highest_leaf[12, 10]) == (402, 445)


def test_gaps_get_the_height_of_what_is_around_them() -> None:
    slope = field(20, slope=0.5)
    slope = slope[(slope[:, 1] < 210) & ~((slope[:, 0] > 105) & (slope[:, 0] < 106))]
    found = mapped(slope)
    assert found.solid[3, 8:14] == pytest.approx([402.19, 402.44, 402.78, 403.11, 403.19, 403.44], abs=0.4)
    assert np.isfinite(found.solid).all()


def test_the_far_edge_belongs_to_the_last_cell() -> None:
    found = mapped(BARE, points((20, 10, 430, HOUSE)))
    assert found.solid.shape == (20, 40)
    assert found.solid[19, 39] == 430


def test_without_ground_there_is_nothing_to_stand_on() -> None:
    roof = points((3, 1, 412, HOUSE))
    assert skyline.shade_map(Scan(roof[:, :3], roof[:, 3], "2024"), WINDOW) is None


@pytest.mark.promise("E9")
def test_the_file_holds_all_three_grids_as_the_contract_says() -> None:
    nothing = np.nan
    found = ShadeMap(
        west=2681000,
        south=1249000,
        cell=0.5,
        solid=np.array([[400.26, 401, 402], [403, 404, 405]]),
        lowest_leaf=np.array([[nothing, 403, nothing], [nothing] * 3]),
        highest_leaf=np.array([[nothing, 409.94, nothing], [nothing] * 3]),
        scanned="2024",
    )
    assert found.entry() == {
        "file": "shade.bin",
        "west": 2681000,
        "south": 1249000,
        "columns": 3,
        "rows": 2,
        "cell": 0.5,
        "lowest": 400,
        "scanned": "2024",
    }
    data = zlib.decompress(found.packed())
    numbers = [low + 256 * high for low, high in zip(data[::2], data[1::2], strict=True)]
    none = 65535
    assert numbers[:6] == [3, 10, 20, 30, 40, 50]
    assert numbers[6:12] == [none, 30, none, none, none, none]
    assert numbers[12:] == [none, 99, none, none, none, none]
