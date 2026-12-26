"""Writing a place, step by step, with numbers that one can check in the head."""

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from tests.builders import SPOT, block, bumpy, house
from tests.viewing import document, pieces
from wellspace_worker import place_write
from wellspace_worker.place_write import Description, write_place
from wellspace_worker.problems import Refused
from wellspace_worker.scene import Copies, Floats, Material, Part, Scene
from wellspace_worker.shade_map import ShadeMap

E, N, H = SPOT.tolist()
RING = [(E, N), (E + 100.12345, N), (E + 100.12345, N + 60)]
CREDITS = [{"text": "Test"}]
PLAIN = Material()


def field(east: float, north: float, up: float, size: float = 10, material: Material = PLAIN) -> Part:
    """A flat square whose south-west corner lies there."""
    corners = np.array([[0, 0, 0], [size, 0, 0], [size, size, 0], [0, size, 0.0]])
    corners += np.array([east, north, up])
    return Part(corners, np.array([[0, 1, 2], [0, 2, 3]]), material)


@pytest.mark.promise("D1", "D2")
def test_a_place_is_described_exactly(tmp_path: Path) -> None:
    folder = tmp_path / "not" / "there yet"
    origin = SPOT + np.array([0.12345, 0, 0])
    found = write_place(house(), Description(origin, RING, CREDITS), folder)
    place = document(folder, "place.json")
    size = place.pop("size")
    assert H <= place["start_view"]["target"].pop("h") <= H + 9
    assert place == {
        "format": 1,
        "origin": {"e": E + 0.123, "n": N, "h": H},
        "boundary": [[E, N], [E + 100.123, N], [E + 100.123, N + 60]],
        "extent": {
            "min": {"e": E + 0.123, "n": N, "h": H},
            "max": {"e": E + 20.123, "n": N + 10, "h": H + 9},
        },
        "tileset": "tileset.json",
        "credits": CREDITS,
        # The middle of the boundary, far enough away to see its longest side.
        "start_view": {
            "target": {"e": round(E + 100.12345 / 2, 3), "n": N + 30},
            "distance": 130.2,
            "bearing": 0,
        },
        "floors": [],
    }
    # So small that its only piece comes first.
    assert size["first_view_bytes"] == size["total_bytes"] == _bytes(folder) - _bytes(folder, "place.json")
    assert document(folder, "tileset.json") == {
        "asset": {"version": "1.1"},
        "geometricError": 320.0,
        "root": {
            "boundingVolume": {"box": [10, 5, 4.5, 10, 0, 0, 0, 5, 0, 0, 0, 4.5]},
            "refine": "REPLACE",
            "geometricError": 0,
            "content": {"uri": "piece-0-0.glb"},
        },
    }
    assert (found.triangles, found.dimensions, found.warnings) == (24, [20, 10, 9], [])


def _bytes(folder: Path, name: str = "*") -> int:
    return sum(path.stat().st_size for path in folder.glob(name))


def test_a_tiny_boundary_is_still_seen_from_five_metres(tmp_path: Path) -> None:
    ring = [(E, N), (E + 2, N), (E, N + 2)]
    place = write_place(house(), Description(SPOT, ring, CREDITS), tmp_path).place
    assert place["start_view"]["distance"] == 5


def test_dimensions_are_given_in_whole_centimetres(tmp_path: Path) -> None:
    scene = Scene([block((0, 0, 0), (20.12345, 10, 6))])
    found = write_place(scene, Description(SPOT, RING, CREDITS), tmp_path)
    assert found.dimensions == [20.12, 10, 6]


def test_the_view_starts_at_the_height_of_the_ground_nearby() -> None:
    """Nine tenths of what is close are taken for buildings and trees, and what is far away does not count."""
    far = [field(-900 + 20 * i, -500, -50) for i in range(40)]
    near = [field(500 + 2 * i, 500, up, size=1) for i, up in enumerate([3, 3, 9, 9, 9])]
    middle = np.array([505.0, 500])
    assert place_write._ground(Scene(far + near), middle) == pytest.approx(3)
    assert place_write._ground(Scene([field(0, 0, 4)] * 5), np.array([0.0, 0])) == 4


@pytest.mark.promise("C3")
def test_the_limits_for_a_place_are_exact() -> None:
    assert place_write._judge(10_000_000) == []
    (warning,) = place_write._judge(12_500_001)
    assert "The place is 13 MB" in warning["message"]
    assert "Below 10 MB" in warning["message"]
    assert len(place_write._judge(30_000_000)) == 1
    with pytest.raises(Refused, match=r"the place is 31 MB\. At most 30 MB"):
        place_write._judge(30_600_000)


# Pieces


def test_a_detailed_place_is_cut_into_as_many_pieces_as_it_needs() -> None:
    def per_side(triangles: int, side: float, *, lit: bool = True) -> int:
        part = Part(np.zeros((3, 3)), np.zeros((triangles, 3), int), Material(lit=lit))
        return place_write._pieces_per_side(Scene([part, field(0, 0, 0)]), side)

    assert [per_side(count, 9999) for count in (0, 49_998, 49_999, 199_998, 199_999)] == [1, 1, 2, 2, 3]
    assert [per_side(1, side, lit=False) for side in (150, 151, 450, 9999)] == [1, 2, 3, 8]


def test_every_triangle_and_tree_goes_into_the_piece_it_stands_in(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(place_write, "_pieces_per_side", lambda *_: 2)
    fields = [field(-100, 300, 0), field(-40, 310, 0), field(-90, 360, 0), field(-10, 390, 0)]
    edge = np.array([[0, 320, 0], [0, 321, 0], [0, 320, 500.0]])
    trees = Copies(
        block((-1, -1, 0), (1, 1, 1)), np.array([[-80, 320, 0, 1, 1, 0], [-20, 320, 0, 1, 1, 0.0]])
    )
    shown = {
        cell: (
            sorted(part.positions[0, :2].tolist() for part in piece.parts),
            [copies.places[0, 0] for copies in piece.copies],
        )
        for cell, piece in place_write._pieces(Scene([*fields, Part(edge, np.array([[0, 1, 2]]))], [trees]))
    }
    assert shown == {
        (0, 0): ([[-100, 300]], [-80]),
        (1, 0): ([[-40, 310], [0, 320]], [-20]),
        (0, 1): ([[-90, 360]], []),
        (1, 1): ([[-10, 390]], []),
    }


@pytest.mark.promise("D4")
def test_trees_are_in_the_coarse_view_and_in_the_pieces(tmp_path: Path) -> None:
    trees = Copies(
        block((-1, -1, 0), (1, 1, 1)), np.array([[20, 20, 0, 30, 30, 0], [80, 80, 0, 30, 30, 0.0]])
    )
    found = write_place(Scene([bumpy(200)], [trees]), Description(SPOT, RING, CREDITS), tmp_path)
    assert document(tmp_path, "tileset.json")["root"]["content"] == {"uri": "first.glb"}
    for finest in (True, False):
        highest = max(part.positions[:, 2].max() for part in pieces(tmp_path, finest=finest))
        assert highest == pytest.approx(H + 30, abs=0.1)
    assert found.triangles > 24


@pytest.mark.promise("D4")
def test_the_coarse_view_draws_the_simpler_shape_of_a_tree(tmp_path: Path) -> None:
    place = np.array([[20, 20, 0, 30, 30, 0.0]])
    trees = Copies(block((-1, -1, 0), (1, 1, 1)), place, from_afar=block((-1, -1, 0), (1, 1, 2)))
    write_place(Scene([bumpy(200)], [trees]), Description(SPOT, RING, CREDITS), tmp_path)
    highest = [
        max(part.positions[:, 2].max() for part in pieces(tmp_path, finest=finest))
        for finest in (True, False)
    ]
    assert highest == pytest.approx([H + 30, H + 60], abs=0.1)


def test_the_coarse_view_leaves_out_edges_and_directions() -> None:
    rough = bumpy(50)
    ground = Part(rough.positions, rough.faces, normals=np.tile([0, 0, 1.0], (len(rough.positions), 1)))
    [close] = place_write._coarse(Scene([ground]), 0.001, 90_000).parts
    assert close.normals is None
    assert len(close.faces) > 4900
    [far] = place_write._coarse(Scene([ground]), 50.0, 40).parts
    # The edge has 200 corners. It gives way too, otherwise it would hold back 200 triangles.
    assert 20 < len(far.faces) <= 40


@pytest.mark.promise("D4")
def test_the_coarse_view_counts_as_coarse_as_a_dot_of_its_picture() -> None:
    photo = Material(texture=Image.new("RGB", (4, 4)), lit=False)
    ground = Part(np.array([[100, 0, 0], [612, 0, 0], [100, 200, 900.0]]), np.array([[0, 1, 2]]), photo)
    assert place_write._dot_size(Scene([ground]), 256) == 2
    assert place_write._dot_size(house(), 256) == 0


# Pictures


def test_pictures_only_shrink_and_keep_their_shape() -> None:
    picture = Image.effect_noise((400, 200), 90).convert("RGB")
    assert place_write._shrunk(picture, 400) is picture
    assert place_write._shrunk(picture, 500) is picture
    small = place_write._shrunk(picture, 100)
    assert small.tobytes() == picture.resize((100, 50), Image.Resampling.LANCZOS).tobytes()
    assert place_write._shrunk(Image.new("RGB", (1000, 1)), 100).size == (100, 1)


def corners_of_photo(uvs: Floats) -> Part:
    """100 by 50 dots. Red says how far right one is, green how far down."""
    x, y = np.meshgrid(np.arange(100), np.arange(50))
    colors = np.stack([x, y, np.zeros_like(x)], axis=2).astype(np.uint8)
    photo = Material(texture=Image.fromarray(colors), lit=False)
    return Part(np.eye(3), np.array([[0, 1, 2]]), photo, uvs=uvs)


def test_a_piece_of_a_photograph_shows_the_same_as_the_whole() -> None:
    part = corners_of_photo(np.array([[0.204, 0.4], [0.5, 0.4], [0.204, 0.9]]))
    [cut] = place_write._with_small_pictures(Scene([part]), 1000).parts
    picture = cut.material.texture
    assert picture is not None
    assert cut.uvs is not None
    # From dot 20 to 50 and from 20 to 45.
    assert picture.size == (30, 25)
    assert [picture.getpixel(at) for at in ((0, 0), (29, 24))] == [(20, 20, 0), (49, 44, 0)]
    assert cut.uvs == pytest.approx(np.array([[0.4 / 30, 0], [1, 0], [0.4 / 30, 1]]))


def test_a_photograph_ends_at_its_edges() -> None:
    [cut] = place_write._with_small_pictures(
        Scene([corners_of_photo(np.array([[-0.1, -0.1], [1.1, 0], [0, 1.1]]))]), 1000
    ).parts
    assert cut.material.texture is not None
    assert cut.material.texture.size == (100, 50)


def test_parts_that_share_a_picture_still_do_when_it_is_small() -> None:
    shared = Material(texture=Image.new("RGB", (400, 200)))
    parts = [Part(np.eye(3), np.array([[0, 1, 2]]), shared, uvs=np.zeros((3, 2))) for _ in range(2)]
    first, second = (p.material.texture for p in place_write._with_small_pictures(Scene(parts), 100).parts)
    assert first is second
    assert first is not None
    assert first.size == (100, 50)


@pytest.mark.promise("E9")
def test_heights_for_shade_go_along_with_a_place(tmp_path: Path) -> None:
    grid = np.full((2, 3), 400.0)
    heights = ShadeMap(E, N, 0.5, grid, grid, grid + 1, "2024")
    description = Description(SPOT, RING, CREDITS, shade_map=heights)
    place = write_place(house(), description, tmp_path / "with").place
    assert place["shade_map"] == heights.entry()
    assert (tmp_path / "with" / "shade.bin").read_bytes() == heights.packed()
    # Phones do not load it.
    assert (
        place["size"]
        == write_place(house(), Description(SPOT, RING, CREDITS), tmp_path / "without").place["size"]
    )
    assert not (tmp_path / "without" / "shade.bin").exists()
