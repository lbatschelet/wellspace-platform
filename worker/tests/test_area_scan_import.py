"""Contract E: a laser scan as part of an import."""

import httpx
import numpy as np
import pytest

from tests.scans import Piece, catalogue, copc, crown, field, item, leading_to, served
from tests.services import BOUNDARY, Service
from wellspace_worker.area.importer import import_area
from wellspace_worker.scene import Floats


class WithScan(Service):
    """swisstopo with a laser scan of the area."""

    def __init__(self, files: dict[str, bytes]) -> None:
        super().__init__()
        self.scan = served(files)

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "data.geo.admin.ch":
            return self.scan(request)
        return super().handle_request(request)


LISTED = [
    (2681588.85, 1249193.12),
    (2681556.29, 1249209.26),
    (2681572.32, 1249201.03),
    (2681550.69, 1249089.24),
]
"""Trees of the recorded list. The last one stands outside the window."""


GROUND = field(125, height=403) + np.array([2681430, 1248900, 0, 0])


def scanned(*pieces: Floats, finer: Floats | None = None) -> WithScan:
    """What is finer needs more detail than we ask for."""
    found: dict[Piece, Floats] = {(0, 0, 0, 0): np.concatenate(pieces)}
    if finer is not None:
        # Pieces are cubes: this one is 32 m wide.
        place: Piece = (5, int(finer[0, 0]) % 1000 // 32, int(finer[0, 1]) % 1000 // 32, 12)
        found |= {**leading_to(place), place: finer}
    tile = copc((2681000, 1249000), found)
    name = "swisssurface3d_2024_2681-1249_2056_5728.copc.laz"
    return WithScan({"items": catalogue(item(2024, "2681-1249", ".copc.laz")), name: tile})


def leaves(east: float, north: float) -> Floats:
    return np.asarray(crown(east - 100, north - 200, 6, 10, foot=403))


@pytest.mark.promise("E4", "E8", "E9")
def test_the_scan_measures_the_listed_trees_and_adds_clear_ones(coarse_ground: None) -> None:
    """Of the third listed tree the scan shows too little. One tree is not on the list, but stands free."""
    del coarse_ground
    unlisted = (2681600, 1249160)
    here = [leaves(*place) for place in (LISTED[0], LISTED[1], LISTED[3], unlisted)]
    service = scanned(GROUND, *here, finer=leaves(*LISTED[2]))
    imported = import_area({"kind": "area", "source": "swisstopo", "boundary": BOUNDARY}, service)
    places = np.concatenate([copies.places for copies in imported.scene.copies[::2]])
    e, n, _ = imported.description.origin
    assert places[np.argsort(-places[:, 0]), :2] + [e, n] == pytest.approx(
        np.array([unlisted, *LISTED[:2]]), abs=0.01
    )
    assert places[:, 4] == pytest.approx([10, 10, 10], abs=0.1)
    (credit,) = imported.description.credits
    assert (
        credit["text"]
        == "© swisstopo (terrain 2025, aerial image 2025, buildings 2026, trees 2025, laser scan 2024)"
    )
    heights = imported.description.shade_map
    assert heights is not None
    # 40 m around the boundary are drawn, and 100 m more count for shade.
    assert (heights.west, heights.south, heights.solid.shape) == (2681440, 1249010, (630, 650))
    assert np.nanmax(heights.highest_leaf) == pytest.approx(413, abs=0.1)


@pytest.mark.promise("E8")
def test_a_scan_without_leaves_means_that_there_are_no_trees(coarse_ground: None) -> None:
    del coarse_ground
    imported = import_area({"kind": "area", "source": "swisstopo", "boundary": BOUNDARY}, scanned(GROUND))
    assert imported.scene.copies == []


@pytest.mark.promise("E8")
def test_a_scan_without_ground_leaves_the_list_as_it_is(coarse_ground: None) -> None:
    del coarse_ground
    imported = import_area(
        {"kind": "area", "source": "swisstopo", "boundary": BOUNDARY}, scanned(leaves(*LISTED[0]))
    )
    assert sum(len(copies.places) for copies in imported.scene.copies[::2]) == 6
    assert imported.description.shade_map is None
