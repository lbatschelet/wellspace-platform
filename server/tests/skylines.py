"""Heights of invented houses and trees, as the 3D worker writes them for a finished place."""

import json
import zlib
from array import array
from uuid import UUID

from wellspace.places import files

SIDE = 100
NO_LEAF = 65535

type Cells = dict[tuple[int, int], float]
"""Heights above the ground, by metres from the west and from the south."""


def build(
    version: UUID,
    west: float,
    south: float,
    houses: Cells,
    ground: float = 400,
    leaves: dict[tuple[int, int], tuple[float, float]] | None = None,
) -> None:
    """100 by 100 metres, in cells of one metre."""
    solid, low, high = (array("H", [start] * SIDE**2) for start in (0, NO_LEAF, NO_LEAF))
    for (e, n), height in houses.items():
        solid[n * SIDE + e] = round(height * 10)
    for (e, n), (lowest, highest) in (leaves or {}).items():
        low[n * SIDE + e], high[n * SIDE + e] = round(lowest * 10), round(highest * 10)
    folder = files.finished(version)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "shade.bin").write_bytes(zlib.compress((solid + low + high).tobytes()))
    place = folder / "place.json"
    known = json.loads(place.read_text()) if place.exists() else {}
    size = {"columns": SIDE, "rows": SIDE, "cell": 1, "lowest": ground, "scanned": "2024"}
    files.write_json(
        place, known | {"shade_map": {"file": "shade.bin", "west": west, "south": south, **size}}
    )
