"""Finds faces and makes them unrecognisable. It misses some, so people still look at each photo."""

from functools import cache
from pathlib import Path

import cv2
import numpy as np
import numpy.typing as npt

Pixels = npt.NDArray[np.uint8]
Box = tuple[float, float, float, float]
"""Left, top, right and bottom."""

MODEL = Path(__file__).with_name("centerface.onnx")
# Its names for: how likely a face has its middle here, how large it is, and where exactly.
LIKELY, SIZE, SHIFT = "537", "538", "539"
CELL = 4
"""It looks at squares of so many pixels."""
MULTIPLE = 32
"""The sides of what it looks at must be a multiple of this."""
# Rather a covered lamp than a face that was missed.
SURE_ENOUGH = 0.2
SHRUNK = (1, 4)
"""Whole for small faces, and a quarter for those that fill the picture."""
MARGIN = 0.15
"""Hair and ears tell something too. Part of the face's size, on every side."""
LEFT_OVER = 3
"""A covered face consists of so many squares each way. Nobody can calculate it back."""


def cover(picture: Pixels) -> int:
    """Covers the faces in this picture, and says how many times it found one."""
    found = [box for part in SHRUNK for box in _faces(picture, part)]
    for box in found:
        _cover(picture, box)
    return len(found)


@cache
def _network() -> cv2.dnn.Net:
    return cv2.dnn.readNetFromONNX(str(MODEL))


def _faces(picture: Pixels, shrunk: int) -> list[Box]:
    height, width = picture.shape[:2]
    seen = [max(1, round(side / shrunk / MULTIPLE)) * MULTIPLE for side in (width, height)]
    network = _network()
    network.setInput(cv2.dnn.blobFromImage(cv2.resize(picture, seen, interpolation=cv2.INTER_AREA)))
    likely, size, shift = (np.asarray(part)[0] for part in network.forward([LIKELY, SIZE, SHIFT]))
    rows, columns = np.nonzero(likely[0] > SURE_ENOUGH)
    down, across = (np.exp(size[:, rows, columns]) * CELL * (0.5 + MARGIN)).tolist()
    y = ((rows + shift[0, rows, columns] + 0.5) * CELL).tolist()
    x = ((columns + shift[1, rows, columns] + 0.5) * CELL).tolist()
    wide, high = width / seen[0], height / seen[1]
    return [
        ((x - a) * wide, (y - d) * high, (x + a) * wide, (y + d) * high)
        for x, y, a, d in zip(x, y, across, down, strict=True)
    ]


def _cover(picture: Pixels, box: Box) -> None:
    left, top, right, bottom = (max(0, round(side)) for side in box)
    face = picture[top:bottom, left:right]
    if face.size:
        few = cv2.resize(face, (LEFT_OVER, LEFT_OVER), interpolation=cv2.INTER_AREA)
        face[:] = cv2.resize(few, (face.shape[1], face.shape[0]), interpolation=cv2.INTER_NEAREST)
