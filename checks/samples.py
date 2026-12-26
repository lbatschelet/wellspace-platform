"""A model and a survey for the checks."""

import json
import struct
from typing import Any

CORNER = {"e": 2_681_350.0, "n": 1_249_430.0, "h": 402.0}
SPOT = {"e": 2_681_360.0, "n": 1_249_440.0, "h": 402.0}
"""In the middle of the block."""


def block(side: float = 20, height: float = 6) -> bytes:
    """A GLB file with one block. Y points up, as in every GLB file."""
    corners = [(x, y, -z) for y in (0, height) for x, z in ((0, 0), (side, 0), (side, side), (0, side))]
    faces = [
        0,
        2,
        1,
        0,
        3,
        2,
        4,
        5,
        6,
        4,
        6,
        7,
        0,
        1,
        5,
        0,
        5,
        4,
        1,
        2,
        6,
        1,
        6,
        5,
        2,
        3,
        7,
        2,
        7,
        6,
        3,
        0,
        4,
        3,
        4,
        7,
    ]
    points = b"".join(struct.pack("<3f", *corner) for corner in corners)
    data = points + struct.pack(f"<{len(faces)}H", *faces)
    document = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
        "buffers": [{"byteLength": len(data)}],
        "bufferViews": [
            {"buffer": 0, "byteLength": len(points)},
            {"buffer": 0, "byteOffset": len(points), "byteLength": len(data) - len(points)},
        ],
        "accessors": [
            {
                "bufferView": 0, "componentType": 5126, "count": 8, "type": "VEC3",
                "min": [0, 0, -side], "max": [side, height, 0],
            },
            {"bufferView": 1, "componentType": 5123, "count": len(faces), "type": "SCALAR"},
        ],
    }  # fmt: skip
    text = json.dumps(document).encode()
    text += b" " * (-len(text) % 4)
    chunks = struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(data), b"BIN\0") + data
    return struct.pack("<4sII", b"glTF", 2, 12 + len(chunks)) + chunks


def model_task(side: float = 20) -> str:
    def spot(x: float, z: float) -> dict[str, Any]:
        return {"model": [x, 0, -z], "position": {**CORNER, "e": CORNER["e"] + x, "n": CORNER["n"] + z}}

    points = [spot(0, 0), spot(side, 0), spot(0, side)]
    return json.dumps({"kind": "model", "up_axis": "y", "reference_points": points, "credit": "Check"})


def survey(place: str) -> dict[str, Any]:
    return {
        "title": {"en": "Check"},
        "languages": ["en"],
        "default_language": "en",
        "info": {"en": "About this survey"},
        "place": place,
        "questions": [
            {
                "key": "comfort",
                "type": "slider",
                "label": {"en": "How comfortable do you feel here?"},
                "low": {"en": "not at all"},
                "high": {"en": "very"},
            },
            {"key": "wish", "type": "text", "label": {"en": "What would you change?"}},
            {"key": "view", "type": "photo", "label": {"en": "What do you see?"}},
            {"key": "say", "type": "voice", "label": {"en": "What do you hear?"}},
        ],
        "questionnaires": [
            {
                "key": "main",
                "slots": [{"kind": "fixed", "question": key} for key in ("comfort", "wish", "view", "say")],
            }
        ],
        "default_questionnaire": "main",
        "marker_question": "comfort",
    }  # fmt: skip


def answers(visit: str, photo: str | None = None, voice: str | None = None) -> dict[str, Any]:
    given = [
        ("comfort", 80),
        ("wish", "More trees, please"),
        ("view", {"photo": photo, "words": None}),
        ("say", {"voice": voice, "words": None}),
    ]
    return {
        "visit": visit,
        "position": SPOT,
        "answers": [{"question": key, "state": "answered", "value": value} for key, value in given],
    }
