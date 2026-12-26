"""Writes the small place that the tests of the 3D view use: `uv run python -m tests.viewer_place`."""

import shutil
from pathlib import Path
from unittest.mock import patch

import numpy as np

from tests.builders import SPOT, block
from wellspace_worker import place_write
from wellspace_worker.area.tree import trees
from wellspace_worker.scene import Material, Scene

FOLDER = Path(__file__).parents[2] / "web/packages/viewer/testdata/house"


def write() -> None:
    """A meadow of 100 m with a house of two storeys and two trees, small enough to keep in the repository."""
    shutil.rmtree(FOLDER, ignore_errors=True)
    meadow = block((-50, -50, -1), (50, 50, 0), Material(color=(0.6, 0.7, 0.5, 1)))
    house = block((0, 0, 0), (20, 10, 6), Material(color=(0.8, 0.3, 0.2, 1)))
    attic = block((16, 6, 6), (20, 10, 9))
    wood = trees(np.array([[-20.0, -20, 0, 5, 8], [-30, 10, 0, 6, 10]]))
    corners = ((-40, -40), (40, -40), (40, 40), (-40, 40))
    description = place_write.Description(
        SPOT,
        [(SPOT[0] + x, SPOT[1] + y) for x, y in corners],
        [{"text": "© Office of Test Maps", "url": "https://example.com"}],
        [
            {"name": "Ground", "from": SPOT[2], "to": SPOT[2] + 3},
            {"name": "Attic", "from": SPOT[2] + 6, "to": SPOT[2] + 9},
        ],
    )
    # Small limits, so that even this little place is cut into pieces.
    with patch.multiple(place_write, PIECE_TRIANGLES=60, FIRST_VIEW_LIMIT=40_000):
        place_write.write_place(Scene([meadow, house, attic], wood), description, FOLDER)


if __name__ == "__main__":
    write()
