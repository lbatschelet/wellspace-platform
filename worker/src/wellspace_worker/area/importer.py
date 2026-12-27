"""An area of an official map becomes a scene in Swiss coordinates."""

import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any

import httpx
import numpy as np

from wellspace_worker.area import crowns, lone, photo, scans, sheets, skyline, terrain, tiles3d
from wellspace_worker.area.fetch import Fetcher
from wellspace_worker.area.sheets import Layer, Sheet
from wellspace_worker.area.tree import trees
from wellspace_worker.area.window import Window
from wellspace_worker.model import Imported
from wellspace_worker.place_write import Description
from wellspace_worker.problems import Failed, Refused
from wellspace_worker.scene import Floats, Material, Part, Scene
from wellspace_worker.shade_map import ShadeMap

EDITION = re.compile(r"/(\d{4})(\d{2})(\d{2})/")


@dataclass
class Collected:
    """What the layers of a sheet have contributed so far, in LV95 and LN02."""

    window: Window
    keep_partly_inside: bool = False
    ground: Part | None = None
    photo: Material | None = None
    buildings: list[Part] = field(default_factory=list)
    trees: Floats = field(default_factory=lambda: np.zeros((0, 5)))
    shade_map: ShadeMap | None = None
    contributions: list["Contribution"] = field(default_factory=list)

    def wants(self, building: Floats) -> bool:
        """Whole buildings only: one cut open would look broken. One that reaches into the boundary stays
        even if it sticks out of the window."""
        if self.keep_partly_inside:
            low, high = building.min(axis=0), building.max(axis=0)
            return self.window.meets(low, high)
        inside, inner = self.window.holds(building), self.window.inner.holds(building)
        return bool(inside.all() or inner.any())


def import_area(task: dict[str, Any], transport: httpx.BaseTransport | None = None) -> Imported:
    sheet = sheets.find(task["source"])
    boundary = np.array(task["boundary"])
    check_size(sheet, boundary)
    collected = Collected(Window.around(boundary))
    with Fetcher({layer.host for layer in sheet.layers}, transport) as fetcher:
        for layer in sheet.layers:
            READERS[layer.reader](fetcher, layer, collected)
    origin, scene = _assemble(collected)
    ring = [(float(e), float(n)) for e, n in boundary]
    owners = _credits(collected.contributions)
    return Imported(scene, Description(origin, ring, owners, shade_map=collected.shade_map), 0)


def check_size(sheet: Sheet, boundary: Floats) -> None:
    """Before anything is loaded."""
    west, south, east, north = sheet.covers
    low, high = boundary.min(axis=0), boundary.max(axis=0)
    if (low < [west, south]).any() or (high > [east, north]).any():
        raise Refused(
            "outside_the_source", f"{sheet.name} does not cover all of this area. Choose another source."
        )
    longest = float((high - low).max())
    if longest > sheet.longest_side_m:
        raise Refused(
            "area_too_large",
            f"The area is {longest:.0f} m long. At most {sheet.longest_side_m:.0f} m is possible, "
            "so that phones can show it. Draw a smaller boundary.",
        )


def _assemble(collected: Collected) -> tuple[Floats, Scene]:
    window, ground = collected.window, collected.ground
    if ground is None:
        raise Failed("source_changed", "The map source delivered no ground. We have to look into it.")
    origin = np.array([*np.floor(window.middle), np.floor(ground.positions[:, 2].min())])
    ground = terrain.cut(replace(ground, positions=ground.positions - origin), _shifted(window, origin))
    at_origin = _shifted(window, origin)
    parts = [terrain.base(ground, at_origin, Material(tiles3d.from_hex("#d9d2c5")))]
    parts.append(terrain.drape(ground, at_origin, collected.photo) if collected.photo else ground)
    parts += [replace(part, positions=part.positions - origin) for part in collected.buildings]
    return origin, Scene(parts, trees(collected.trees - [*origin, 0, 0]))


def _shifted(window: Window, origin: Floats) -> Window:
    e, n = float(origin[0]), float(origin[1])
    return Window(window.west - e, window.south - n, window.east - e, window.north - n)


# Readers. A sheet names one for each layer.


@dataclass(frozen=True)
class Contribution:
    """What a layer added, and how old that data is: a day, or only a year."""

    layer: Layer
    date: str


def _credits(contributions: list[Contribution]) -> list[dict[str, str]]:
    """One line per owner, such as "© swisstopo (terrain 2025, buildings 2026)"."""
    owners: dict[tuple[str, str], list[Contribution]] = {}
    for each in contributions:
        owners.setdefault((each.layer.credit, each.layer.credit_url), []).append(each)
    lines = []
    for (credit, url), group in owners.items():
        parts = ", ".join(f"{each.layer.name} {each.date[:4]}".strip() for each in group)
        days = [each.date for each in group if len(each.date) == len("2026-12-31")]
        newest = {"data_date": max(days)} if days else {}
        lines.append({"text": f"{credit} ({parts})", "url": url, **newest})
    return lines


def _edition(urls: list[str]) -> str:
    """swisstopo names the folder of an edition after its day."""
    days = [f"{m[1]}-{m[2]}-{m[3]}" for url in urls if (m := EDITION.search(url))]
    return max(days, default="")


def _read_buildings(fetcher: Fetcher, layer: Layer, collected: Collected) -> None:
    urls = tiles3d.find_tiles(fetcher, layer.address, collected.window)
    for building in tiles3d.read_buildings(fetcher, urls, dict(layer.options["colors"])):
        if collected.wants(np.concatenate([part.positions for part in building])):
            collected.buildings += building
    collected.contributions.append(Contribution(layer, _edition(urls)))


def _read_scan(fetcher: Fetcher, layer: Layer, collected: Collected) -> None:
    around = collected.window.wider(skyline.REACH_M)
    # More than the trees need: houses around the place throw shade too.
    scan = scans.read_scan(fetcher, layer.address, layer.options["metres_per_point"], around)
    if scan is None:
        return
    if leaves := crowns.leaves(scan):
        listed, taken = crowns.measured(collected.trees, leaves)
        trees = np.concatenate([listed, lone.lone_trees(leaves, taken)])
        collected.trees = trees[collected.window.holds(trees)]
    collected.shade_map = skyline.shade_map(scan, around)
    collected.contributions.append(Contribution(layer, scan.date))


def _read_trees(fetcher: Fetcher, layer: Layer, collected: Collected) -> None:
    urls = tiles3d.find_tiles(fetcher, layer.address, collected.window)
    found = tiles3d.read_trees(fetcher, urls)
    collected.trees = found[collected.window.holds(found)]
    collected.contributions.append(Contribution(layer, _edition(urls)))


def _read_terrain(fetcher: Fetcher, layer: Layer, collected: Collected) -> None:
    collected.ground = terrain.read_terrain(fetcher, layer.address, layer.options["zoom"], collected.window)
    collected.contributions.append(Contribution(layer, _edition([layer.address])))


def _read_photo(fetcher: Fetcher, layer: Layer, collected: Collected) -> None:
    options = layer.options
    zoom = (options["zoom"], options["metres_per_dot"])
    found = photo.read_photo(fetcher, layer.address, zoom, options["years"], collected.window)
    collected.photo = Material(texture=found.picture, lit=False)
    collected.contributions.append(Contribution(layer, found.year))


READERS: dict[str, Callable[[Fetcher, Layer, Collected], None]] = {
    "3d-tiles-buildings": _read_buildings,
    "3d-tiles-trees": _read_trees,
    "laser-scan": _read_scan,
    "quantized-mesh": _read_terrain,
    "wmts-photo": _read_photo,
}
