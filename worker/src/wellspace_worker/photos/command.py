"""The command `wellspace-photos`: waits for photos and leaves a clean copy of each.

incoming/<number>             as it came, written by the application
cleaned/<number>.jpg          the copy
cleaned/<number>.unreadable   instead, if there is no way to make one
"""

import argparse
import time
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from wellspace_worker.jobs import Limits, run_alone
from wellspace_worker.photos.one_photo import UNREADABLE

PAUSE_S = 1.0
MOST_ATTEMPTS = 3
"""After as many crashes the photo is given up. Until then it may have been our fault."""


class Cleaner:
    def __init__(self, exchange: Path, limits: Limits) -> None:
        self.incoming, self.cleaned = exchange / "incoming", exchange / "cleaned"
        self.limits = limits
        self.crashes: Counter[str] = Counter()
        self.cleaned.mkdir(parents=True, exist_ok=True)

    def waiting(self) -> list[Path]:
        """The oldest first. What the application is still writing has an ending."""
        done = {path.stem for path in self.cleaned.iterdir() if path.suffix != ".part"}
        photos = [path for path in self.incoming.glob("*") if not path.suffix and path.name not in done]
        return sorted(photos, key=lambda path: (_arrived(path), path.name))

    def clean(self, photo: Path) -> None:
        ended = self._in_own_process(photo)
        if ended == 0:
            return
        self.crashes[photo.name] += 1
        if ended == UNREADABLE or self.crashes[photo.name] >= MOST_ATTEMPTS:
            (self.cleaned / f"{photo.name}.unreadable").touch()

    def _in_own_process(self, photo: Path) -> int | None:
        copy = self.cleaned / f"{photo.name}.jpg"
        return run_alone("wellspace_worker.photos.one_photo", photo, copy, limits=self.limits)


def _arrived(photo: Path) -> float:
    try:
        return photo.stat().st_mtime
    except FileNotFoundError:
        # Somebody took the answer back just now.
        return 0


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="wellspace-photos", description="Cleans photos of participants.")
    parser.add_argument("exchange", type=Path, help="the folder shared with the application")
    parser.add_argument("--once", action="store_true", help="stop when nothing is waiting")
    parser.add_argument("--memory-mb", type=int, default=2500, help="most memory for one photo")
    parser.add_argument("--seconds", type=int, default=60, help="most time for one photo")
    options = parser.parse_args(arguments)
    cleaner = Cleaner(options.exchange, Limits(options.memory_mb, options.seconds))
    while True:
        for photo in cleaner.waiting():
            cleaner.clean(photo)
        if options.once and not cleaner.waiting():
            return
        time.sleep(PAUSE_S)
