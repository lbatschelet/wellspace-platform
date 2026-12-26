"""A stand-in for a map service, with files recorded from swisstopo's (© swisstopo) on 25 December 2026."""

import io
import json
import re
from collections.abc import Callable
from pathlib import Path

import httpx
from PIL import Image

type Answer = Callable[[], httpx.Response]

RECORDED = Path(__file__).parent / "recorded"
BUILDINGS, TREES = "ch.swisstopo.swissbuildings3d.3d", "ch.swisstopo.vegetation.3d"
SWITZERLAND = [0.1, 0.79, 0.19, 0.84, 100, 5000]
ELSEWHERE = [0.11, 0.80, 0.12, 0.81, 100, 5000]
BOUNDARY = [[2681580.0, 1249150.0], [2681625.0, 1249150.0], [2681625.0, 1249185.0], [2681580.0, 1249185.0]]
"""Around the house at Schiffbauplatz that the recorded files show."""


def directory(*contents: tuple[list[float], str]) -> bytes:
    children = [{"boundingVolume": {"region": region}, "content": {"uri": uri}} for region, uri in contents]
    return json.dumps({"root": {"boundingVolume": {"region": SWITZERLAND}, "children": children}}).encode()


def photo(color: str) -> bytes:
    file = io.BytesIO()
    Image.new("RGB", (256, 256), color).save(file, "JPEG")
    return file.getvalue()


def recorded(name: str) -> bytes:
    return (RECORDED / name).read_bytes()


def answer(status: int, content: bytes = b"") -> Answer:
    return lambda: httpx.Response(status, content=content)


class Service(httpx.BaseTransport):
    """Answers like swisstopo. `changes` replaces single answers: a pattern for the address and the reply."""

    def __init__(self, changes: dict[str, Callable[[], httpx.Response]] | None = None) -> None:
        self.changes = changes or {}
        self.asked: list[str] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        self.asked.append(url)
        for pattern, answer in self.changes.items():
            if re.search(pattern, url):
                return answer()
        data = self._file(url)
        return httpx.Response(403) if data is None else httpx.Response(200, content=data)

    def _file(self, url: str) -> bytes | None:
        for pattern, content in FILES.items():
            if match := re.search(pattern, url):
                return content(*match.groups())
        return None


def _terrain(tile: str) -> bytes | None:
    file = RECORDED / f"terrain-{tile.replace('/', '-')}.terrain"
    return file.read_bytes() if file.exists() else None


FILES: dict[str, Callable[..., bytes | None]] = {
    f"{BUILDINGS}/v1/tileset.json": lambda: directory(
        (SWITZERLAND, "20261116/tileset.json"), (ELSEWHERE, "20261116/far-away.json")
    ),
    f"{BUILDINGS}/v1/20261116/tileset.json": lambda: directory((SWITZERLAND, "1621.b3dm")),
    f"{TREES}/v1/tileset.json": lambda: directory((SWITZERLAND, "20250728/807.i3dm")),
    r"/1621\.b3dm": lambda: recorded("buildings.b3dm"),
    r"/807\.i3dm": lambda: recorded("trees.i3dm"),
    r"/ch\.swisstopo\.swisssurface3d/items\?": lambda: b'{"features": []}',
    r"/(\d+/\d+/\d+)\.terrain": _terrain,
    # Flown in 2025: the service repeats that image for 2026.
    r"/default/202[56]/.*\.jpeg": lambda: photo("#808080"),
    r"\.jpeg": lambda: photo("#202020"),
}
