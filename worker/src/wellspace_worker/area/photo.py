"""Aerial images from a map tile service in Swiss coordinates."""

import io
import math
from dataclasses import dataclass

from PIL import Image

from wellspace_worker.area.fetch import Fetcher
from wellspace_worker.area.tiles3d import changed
from wellspace_worker.area.window import Window

TILE = 256
CORNER_E, CORNER_N = 2_420_000, 1_350_000
"""Where swisstopo's tiles in LV95 start counting."""


@dataclass(frozen=True)
class Photo:
    picture: Image.Image
    year: str


def read_photo(
    fetcher: Fetcher, address: str, zoom: tuple[int, float], years: list[str], window: Window
) -> Photo:
    """`zoom` is the level and how many metres one dot covers there."""
    level, dot = zoom
    side = TILE * dot
    first_column, last_column = (math.floor((e - CORNER_E) / side) for e in (window.west, window.east - dot))
    first_row, last_row = (math.floor((CORNER_N - n) / side) for n in (window.north, window.south + dot))
    places = [(c, r) for c in range(first_column, last_column + 1) for r in range(first_row, last_row + 1)]
    middle = places[len(places) // 2]
    year = _year(fetcher, address, level, years, middle)

    urls = [address.format(year=year, z=level, x=column, y=row) for column, row in places]
    whole = Image.new(
        "RGB", ((last_column - first_column + 1) * TILE, (last_row - first_row + 1) * TILE), "#d8d8d4"
    )
    for (column, row), data in zip(places, fetcher.get_all_there(urls), strict=True):
        if data is not None:
            whole.paste(_open(data), ((column - first_column) * TILE, (row - first_row) * TILE))

    left = (window.west - CORNER_E) / dot - first_column * TILE
    top = (CORNER_N - window.north) / dot - first_row * TILE
    width, height = (window.east - window.west) / dot, (window.north - window.south) / dot
    crop = (round(left), round(top), round(left + width), round(top + height))
    return Photo(whole.crop(crop), year)


def _open(data: bytes) -> Image.Image:
    try:
        return Image.open(io.BytesIO(data), formats=("JPEG", "PNG")).convert("RGB")
    except OSError as error:
        raise changed("the aerial images have a different format") from error


def _year(fetcher: Fetcher, address: str, level: int, years: list[str], place: tuple[int, int]) -> str:
    """The year the newest image here was taken: the service repeats an image until there is a newer one."""
    urls = [address.format(year=year, z=level, x=place[0], y=place[1]) for year in years]
    images = fetcher.get_all_there(urls)
    if images[0] is None:
        raise changed("the newest aerial images are missing")
    year = years[0]
    for older, image in zip(years[1:], images[1:], strict=True):
        if image != images[0]:
            break
        year = older
    return year
