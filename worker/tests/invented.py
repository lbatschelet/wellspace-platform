"""The sheet of an invented map service."""

from collections.abc import Callable
from datetime import date
from typing import Any

import httpx

from wellspace_worker.area.fetch import Fetcher

LAYER = {
    "name": "ground",
    "reader": "some",
    "address": "https://map.invalid/{z}",
    "credit": "© A",
    "credit_url": "u",
}
POINT = {"what": "corner", "layer": "ground", "position": [105, 205, 30], "tolerance_m": 0.3}
SHEET: dict[str, Any] = {
    "id": "invented",
    "name": "Invented",
    "owner": "A city",
    "kind": "city",
    "licence": "free",
    "licence_url": "https://map.invalid/free",
    "permission_by": "somebody",
    "permission_date": date(2026, 1, 2),
    "contact": "a@map.invalid",
    "checked": date(2026, 1, 3),
    "checked_by": "somebody else",
    "covers": [0, 0, 1000, 2000],
    "longest_side_m": 500,
    "layers": [LAYER | {"zoom": 9}],
    "known_points": [POINT] * 3,
}


def without(document: dict[str, Any], *fields: str) -> dict[str, Any]:
    return {key: value for key, value in document.items() if key not in fields}


def contacted(change: Callable[[httpx.Request], httpx.Response]) -> Fetcher:
    return Fetcher({"map.invalid"}, httpx.MockTransport(change))
