"""How trees are drawn: which shape a tree gets, and that the shapes are sound."""

from pathlib import Path
from typing import Any

import numpy as np
import pytest

from wellspace_worker.area import tree
from wellspace_worker.scene import Floats, Material, Part

APPROVED = Path(__file__).parent / "recorded" / "tree-shapes.npz"
OUTLINES = {"low": tree.LOW, "round": tree.ROUND, "slender": tree.SLENDER}
SIZES = {"low": (3, 4), "round": (6, 10), "slender": (3, 10)}


def drawn(name: str, *, near: bool = True) -> dict[str, Part]:
    """What one tree of this kind is made of."""
    groups = tree.trees(np.array([[10, 20, 400, *SIZES[name]]]))
    parts = [group.shape if near else group.from_afar for group in groups]
    return {"inside": parts[0] or Part(*NOTHING), "leaves": parts[1] or Part(*NOTHING)}


NOTHING = np.zeros((0, 3)), np.zeros((0, 3), int)


def everything() -> dict[str, Part]:
    return {
        f"{name}, {what}, {distance}": part
        for name in OUTLINES
        for distance in ("near", "afar")
        for what, part in drawn(name, near=distance == "near").items()
    }


def in_columns(part: Part) -> Floats:
    assert part.normals is not None
    assert part.colors is not None
    pictured = np.zeros((len(part.positions), 2)) if part.uvs is None else part.uvs
    return np.column_stack([part.positions, part.normals, part.colors, pictured])


@pytest.mark.parametrize("name", everything())
def test_a_tree_looks_the_way_it_was_approved(name: str) -> None:
    """After a wanted change: `uv run python -m tests.test_area_trees` records the new shapes."""
    with np.load(APPROVED) as approved:
        assert in_columns(everything()[name]) == pytest.approx(approved[name], abs=1e-4)
        assert everything()[name].faces.tolist() == approved[f"{name}, faces"].tolist()


def test_the_leaves_look_the_way_they_were_approved() -> None:
    picture = np.asarray(tree.twig(), dtype=int)
    assert (picture[:, :, :3] == 255).all()
    with np.load(APPROVED) as approved:
        assert np.abs(picture[:, :, 3] - approved["twig"]).max() <= 2


def test_leaves_are_cut_out_of_their_picture_and_the_rest_has_none() -> None:
    for name in OUTLINES:
        for near in (True, False):
            tree_parts = drawn(name, near=near)
            assert tree_parts["leaves"].material == Material(texture=tree.twig(), cutout=True)
            assert tree_parts["inside"].material == Material()


@pytest.mark.parametrize("name", OUTLINES)
@pytest.mark.parametrize("near", [True, False])
def test_a_tree_fills_one_metre_and_stands_in_the_ground(name: str, near: bool) -> None:
    corners = np.concatenate([part.positions for part in drawn(name, near=near).values()])
    low, high = corners.min(axis=0), corners.max(axis=0)
    assert low[2] == pytest.approx(-0.05)
    assert high[2] == pytest.approx(1, abs=0.1)
    # The corners of a twig's picture reach a little further, but are empty.
    assert high[:2] - low[:2] == pytest.approx([1, 1], abs=0.22)


@pytest.mark.parametrize("name", OUTLINES)
def test_trunk_crown_and_leaves_face_outwards(name: str) -> None:
    for part in (*drawn(name).values(), *drawn(name, near=False).values()):
        assert part.normals is not None
        a, b, c = np.moveaxis(part.positions[part.faces], 1, 0)
        across = np.cross(b - a, c - a)
        assert (np.linalg.norm(across, axis=1) > 0).all()
        assert (np.einsum("ij,ij->i", across, part.normals[part.faces].sum(axis=1)) > 0).all()


def test_a_tree_has_few_triangles_and_from_afar_even_fewer() -> None:
    for name in OUTLINES:
        near, far = (
            sum(len(part.faces) for part in drawn(name, near=near).values()) for near in (True, False)
        )
        assert (near, far) == (240, 136)


def test_the_measured_size_decides_on_the_shape() -> None:
    sizes = [(3, 4.4), (1, 4.4), (3, 4.5), (6, 11.9), (6, 12), (2, 15.0)]
    places = np.array([[number, 0, 400, *size] for number, size in enumerate(sizes)])
    found = tree.trees(places)
    assert [group.places[:, 0].tolist() for group in found] == [[0, 1]] * 2 + [[2, 3]] * 2 + [[4, 5]] * 2
    for group, name in zip(found[::2], OUTLINES, strict=True):
        assert group.shape.positions.tolist() == drawn(name)["inside"].positions.tolist()
    assert np.concatenate([group.places[:, :5] for group in found[::2]]).tolist() == places.tolist()


def test_shapes_nobody_needs_are_left_out() -> None:
    assert tree.trees(np.zeros((0, 5))) == []


def test_trees_are_turned_differently_but_always_the_same_way() -> None:
    places = np.array([[1, 2, 400, 5, 9], [2, 2, 400, 5, 9], [1, 3, 400, 5, 9], [1, 2, 500, 5, 9.0]])
    first, east, north, higher = tree.trees(places)[0].places[:, 5]
    assert first == pytest.approx(7.3 + 6.2 - 4 * np.pi)
    assert first == higher
    assert len({round(turn, 3) for turn in (first, east, north)}) == 3
    far = places * [100, 100, 1, 1, 1]
    assert (tree.trees(far)[0].places[:, 5] < 2 * np.pi).all()


if __name__ == "__main__":
    recorded: dict[str, Any] = {"twig": np.asarray(tree.twig())[:, :, 3]}
    for name, part in everything().items():
        recorded[name] = in_columns(part).astype(np.float32)
        recorded[f"{name}, faces"] = part.faces.astype(np.uint16)
    np.savez_compressed(APPROVED, **recorded)
