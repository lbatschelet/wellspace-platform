"""Source sheets: one file per official map, in `sources/`. How to add one: see ADDING_A_SOURCE.md there."""

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from wellspace_worker.problems import Refused

FOLDER = Path(__file__).resolve().parents[1] / "sources"
FEWEST_KNOWN_POINTS = 3
OFFICIAL = {"city", "canton", "swisstopo"}


@dataclass(frozen=True)
class Layer:
    """One kind of content with its own address. `options` belong to the reader."""

    name: str
    reader: str
    address: str
    credit: str
    credit_url: str
    options: Mapping[str, Any]

    @property
    def host(self) -> str:
        return urlsplit(self.address).hostname or ""


@dataclass(frozen=True)
class KnownPoint:
    """A corner measured in the official survey map, and how far away the import may put it."""

    what: str
    layer: str
    position: tuple[float, float, float]
    tolerance_m: float


@dataclass(frozen=True)
class Sheet:
    id: str
    name: str
    owner: str
    kind: str
    licence: str
    licence_url: str
    permission_by: str
    permission_date: date
    contact: str
    checked: date
    checked_by: str
    covers: tuple[float, float, float, float]
    longest_side_m: float
    layers: tuple[Layer, ...]
    known_points: tuple[KnownPoint, ...]


def parse(document: dict[str, Any]) -> Sheet:
    """Raises `ValueError` or `TypeError` with the reason if anything is missing."""
    fields = dict(document)
    layers = tuple(_layer(layer) for layer in fields.pop("layers", []))
    points = tuple(_known_point(point) for point in fields.pop("known_points", []))
    sheet = Sheet(
        **{**fields, "covers": tuple(fields.get("covers", ())), "layers": layers, "known_points": points}
    )
    _check(sheet)
    return sheet


def _layer(document: dict[str, Any]) -> Layer:
    fields = dict(document)
    own = {key: fields.pop(key, "") for key in ("name", "reader", "address", "credit", "credit_url")}
    return Layer(**own, options=fields)


def _known_point(document: dict[str, Any]) -> KnownPoint:
    e, n, h = document["position"]
    return KnownPoint(document["what"], document["layer"], (e, n, h), document["tolerance_m"])


def _check(sheet: Sheet) -> None:
    empty = [name for name, value in vars(sheet).items() if value in ("", (), None)]
    empty += [f"{layer.name}.{n}" for layer in sheet.layers for n, v in vars(layer).items() if v == ""]
    if empty:
        raise ValueError(f"Missing on the sheet {sheet.id}: {', '.join(empty)}")
    if sheet.kind not in OFFICIAL:
        raise ValueError("Map data comes only from cities, cantons or swisstopo")
    if any(not layer.address.startswith("https://") for layer in sheet.layers):
        raise ValueError("Addresses start with https://")
    if len(sheet.known_points) < FEWEST_KNOWN_POINTS:
        raise ValueError(f"At least {FEWEST_KNOWN_POINTS} known points are needed")


@cache
def all_sheets() -> Mapping[str, Sheet]:
    sheets = [parse(tomllib.loads(path.read_text())) for path in sorted(FOLDER.glob("*.toml"))]
    return {sheet.id: sheet for sheet in sheets}


def find(source: str) -> Sheet:
    sheet = all_sheets().get(source)
    if sheet is None:
        raise Refused("unknown_source", f"There is no map source called {source}. Choose one from the list.")
    return sheet
