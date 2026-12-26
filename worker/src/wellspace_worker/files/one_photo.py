"""Writes one photo anew. Runs as a process of its own, so that a harmful file cannot hurt anything else."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from wellspace_worker.files.alone import UnusableError, start
from wellspace_worker.files.faces import Pixels, cover

MOST_PIXELS = 12_000_000
QUALITY = 85


def rewrite(source: Path, target: Path) -> None:
    """Only the pixels go over: no place, no time, no device, no comment."""
    try:
        pixels = _read(source)
    except (OSError, SyntaxError, ValueError) as error:
        raise UnusableError(f"{type(error).__name__}: {error}") from error
    cover(pixels)
    part = target.with_suffix(".part")
    Image.fromarray(pixels).save(part, "JPEG", quality=QUALITY)
    part.replace(target)


def _read(source: Path) -> Pixels:
    # The app sends nothing but JPEG. Every other format would be one more way in.
    with Image.open(source, formats=["JPEG"]) as picture:
        if picture.width * picture.height > MOST_PIXELS:
            raise ValueError("The photo is too large")
        # The hidden data also says which side is up.
        return np.array(ImageOps.exif_transpose(picture).convert("RGB"))


if __name__ == "__main__":
    start(rewrite)
