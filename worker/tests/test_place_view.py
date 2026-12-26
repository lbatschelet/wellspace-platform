"""What is loaded first, and how the list of the pieces tells a phone when to load more."""

import numpy as np
import pytest
from PIL import Image

from tests.builders import block, picture
from wellspace_worker import place_write
from wellspace_worker.place_write import FIRST_VIEW_LIMIT, PIXELS_PER_ERROR
from wellspace_worker.scene import Material, Part, Scene

CUBE = Scene([block((10, 20, 5), (30, 60, 5))])
"""Flat, to see what happens to a side without any length."""


@pytest.mark.promise("R6")
def test_descriptions_are_written_the_same_way_every_time() -> None:
    assert place_write._encode({"b": "ü", "a": [1, 2]}) == '{"a":[1,2],"b":"ü"}'.encode()


@pytest.mark.promise("D4")
def test_the_coarse_view_gets_coarser_until_it_is_small_enough(monkeypatch: pytest.MonkeyPatch) -> None:
    tried: list[tuple[float, int]] = []
    pictures: list[int] = []
    limit = FIRST_VIEW_LIMIT * 0.95
    sizes = iter([FIRST_VIEW_LIMIT + 1, FIRST_VIEW_LIMIT, limit, limit, limit - 1])

    def coarse(scene: Scene, error: float, triangles: int) -> Scene:
        tried.append((error, triangles))
        return scene

    def small(scene: Scene, longest: int) -> Scene:
        pictures.append(longest)
        return scene

    monkeypatch.setattr(place_write, "FIRST_PICTURE", 514)
    monkeypatch.setattr(place_write, "_coarse", coarse)
    monkeypatch.setattr(place_write, "_with_small_pictures", small)
    monkeypatch.setattr(place_write, "write_glb", lambda _: b"x" * int(next(sizes)))
    data, error = place_write._first_view(CUBE, [b"", b""])
    start, most = place_write.COARSE_ERROR_M, place_write.FIRST_TRIANGLES
    assert tried == [(start * 2**n, most // 2**n) for n in range(5)]
    assert pictures == [514, 257, 128, 64, 64]
    assert data is not None
    assert (len(data), error) == (int(limit - 1), start * 16)


def test_a_single_piece_of_up_to_half_the_limit_comes_first_itself() -> None:
    small, large = b"x" * (int(FIRST_VIEW_LIMIT / 2) - 1), b"x" * int(FIRST_VIEW_LIMIT / 2)
    assert place_write._first_view(CUBE, [small]) == (None, 0)
    for pieces in ([large], [small, small]):
        assert place_write._first_view(CUBE, pieces)[0] is not None


@pytest.mark.promise("D4")
def test_the_list_of_pieces_says_how_exact_each_view_is() -> None:
    piece = Scene([block((10, 20, 5), (11.23456, 21, 6))])
    found = place_write._tileset(CUBE, {"a.glb": piece}, 0.123456, ["a.glb"])
    assert found == {
        "asset": {"version": "1.1"},
        "geometricError": 40 * PIXELS_PER_ERROR,
        "root": {
            "boundingVolume": {"box": [20, 40, 5, 10, 0, 0, 0, 20, 0, 0, 0, 0.01]},
            "refine": "REPLACE",
            "geometricError": round(0.123456 * PIXELS_PER_ERROR, 3),
            "content": {"uri": "first.glb"},
            "children": [
                {
                    "boundingVolume": {
                        "box": [10.617, 20.5, 5.5, pytest.approx(0.61728), 0, 0, 0, 0.5, 0, 0, 0, 0.5]
                    },
                    "geometricError": 0,
                    "content": {"uri": "a.glb"},
                }
            ],
        },
    }
    tiny = Scene([block((9, 9, 9), (9.1, 9.1, 9.1))])
    assert place_write._tileset(tiny, {}, 0, ["a.glb"])["geometricError"] == PIXELS_PER_ERROR
    odd = Scene([block((0, 0, 0), (1.2345678, 1, 1))])
    exact = round(1.2345678 * PIXELS_PER_ERROR, 3)
    assert place_write._tileset(odd, {}, 0, ["a.glb"])["geometricError"] == exact


def test_different_pictures_stay_different() -> None:
    uvs = np.zeros((3, 2))
    looks = [Material(texture=picture(side)) for side in (200, 300)]
    parts = [Part(np.eye(3), np.array([[0, 1, 2]]), look, uvs=uvs) for look in looks]
    [first, second] = place_write._with_small_pictures(Scene(parts), 250).parts
    assert first.material.texture is looks[0].texture
    assert second.material.texture is not None
    assert second.material.texture.size == (250, 250)
    bare = Part(np.eye(3), np.array([[0, 1, 2]]), Material(texture=Image.new("RGB", (999, 9))))
    assert place_write._with_small_pictures(Scene([bare]), 250).parts[0] is bare
