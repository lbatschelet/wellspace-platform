"""Contract E5: a source that is unreachable or has changed leads to a clear stop."""

import struct

import httpx
import numpy as np
import pytest

from tests.services import BOUNDARY, SWITZERLAND, Answer, Service, answer, directory, recorded
from wellspace_worker.area import terrain, tiles3d
from wellspace_worker.area.fetch import Fetcher
from wellspace_worker.area.importer import import_area
from wellspace_worker.area.window import Window
from wellspace_worker.problems import Failed, Problem

TASK = {"kind": "area", "source": "swisstopo", "boundary": BOUNDARY}


def unreachable() -> httpx.Response:
    raise httpx.ConnectError("no answer")


def tile(kind: bytes, extra: bytes = b"") -> Answer:
    """A file with an empty description and nothing else."""
    return answer(200, struct.pack("<4s6I", kind, 1, 30 + len(extra), 2, 0, 0, 0) + extra + b"{}")


def packed_files(length: int, *files: bytes) -> bytes:
    """Several files in one."""
    return struct.pack("<4sIII", b"cmpt", 1, 16 + length, max(len(files), 1)) + b"".join(files)


TROUBLE: dict[str, tuple[str, Answer, str]] = {
    "no connection": ("tileset", unreachable, "source_unreachable"),
    "server fault": ("tileset", answer(500), "source_unreachable"),
    "list gone": ("tileset", answer(404), "source_changed"),
    "list not readable": ("tileset", answer(200, b"<html>"), "source_changed"),
    "list looks different": ("tileset", answer(200, b'{"tiles": []}'), "source_changed"),
    "list is a list": ("tileset", answer(200, b"[]"), "source_changed"),
    "buildings in another format": ("b3dm", answer(200, b"glTF" + b"\0" * 40), "source_changed"),
    "buildings with a damaged model": ("b3dm", tile(b"b3dm"), "source_changed"),
    "another kind of file": ("b3dm", tile(b"pnts"), "source_changed"),
    "a pack without contents": ("b3dm", answer(200, packed_files(0) + b"\0" * 20), "source_changed"),
    "a pack cut short": ("b3dm", answer(200, packed_files(0)), "source_changed"),
    "trees without places": ("i3dm", tile(b"i3dm", b"\1\0\0\0"), "source_changed"),
    "buildings cut short": ("b3dm", answer(200, b"b3dm"), "source_changed"),
    "trees in another format": ("i3dm", answer(200, recorded("buildings.b3dm")), "source_changed"),
    "ground in another format": ("terrain", answer(200, b"\0" * 20), "source_changed"),
    "ground gone": ("terrain", answer(404), "source_changed"),
    "images gone": ("jpeg", answer(404), "source_changed"),
    "images not readable": ("jpeg", answer(200, b"no image"), "source_changed"),
}


@pytest.mark.promise("E5")
@pytest.mark.parametrize("name", TROUBLE)
def test_trouble_at_the_source_stops_the_import_with_a_clear_message(coarse_ground: None, name: str) -> None:
    del coarse_ground
    pattern, reply, code = TROUBLE[name]
    with pytest.raises(Problem) as problem:
        import_area(TASK, Service({pattern: reply}))
    assert isinstance(problem.value, Failed)
    assert problem.value.code == code
    assert "already imported keep working" in problem.value.message


def test_a_short_hiccup_does_not_matter() -> None:
    replies = iter([httpx.Response(503), httpx.Response(200, content=b"fine")])
    service = Service({".": lambda: next(replies)})
    with Fetcher({"official.ch"}, service) as fetcher:
        assert fetcher.get("https://official.ch/a") == b"fine"


@pytest.mark.promise("E5")
def test_a_source_that_grows_without_end_is_stopped(monkeypatch: pytest.MonkeyPatch) -> None:
    window = Window.around(np.array(BOUNDARY))
    again = directory((SWITZERLAND, "tileset.json"))
    with Fetcher({"official.ch"}, Service({".": answer(200, again)})) as fetcher:
        with pytest.raises(Failed, match="much longer than expected"):
            tiles3d.find_tiles(fetcher, "https://official.ch/tileset.json", window)
        monkeypatch.setattr(terrain, "MOST_TILES", 1)
        with pytest.raises(Failed, match="many more pieces"):
            terrain.read_terrain(fetcher, "https://official.ch/{z}/{x}/{y}", 20, window)


@pytest.mark.promise("E5")
def test_ground_with_a_corner_that_does_not_exist_is_refused() -> None:
    header = struct.pack("<24x2f56xI", 0.0, 1.0, 1) + struct.pack("<3H", 0, 0, 0)
    broken = header + struct.pack("<I3H", 1, 0, 0, 9)
    with pytest.raises(Failed, match="ground has a different format"):
        terrain.terrain_in(broken, 16, 0, 0)
