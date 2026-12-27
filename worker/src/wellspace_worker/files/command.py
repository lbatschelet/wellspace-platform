"""The command `wellspace-files`: waits for photos and recordings and leaves a clean copy of each.

incoming/<number>.photo       as it came, written by the application. Or .voice, or .picture from the studio
cleaned/<number>.jpg          the copy. Or .m4a, or .webp
cleaned/<number>.unreadable   instead, if there is no way to make one
"""

import argparse
import time
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from wellspace_worker.files.alone import UNREADABLE
from wellspace_worker.jobs import Limits, run_alone

PAUSE_S = 1.0
KINDS = {
    ".photo": ("one_photo", ".jpg"),
    ".voice": ("one_recording", ".m4a"),
    ".picture": ("one_picture", ".webp"),
}
"""By the ending of what came: who writes it anew, and the ending of the copy."""
MOST_ATTEMPTS = 3
"""After as many crashes the file is given up. Until then it may have been our fault."""


class Cleaner:
    def __init__(self, exchange: Path, limits: Limits) -> None:
        self.incoming, self.cleaned = exchange / "incoming", exchange / "cleaned"
        self.limits = limits
        self.crashes: Counter[str] = Counter()
        self.cleaned.mkdir(parents=True, exist_ok=True)

    def waiting(self) -> list[Path]:
        """The oldest first. What the application is still writing has an ending."""
        done = {path.stem for path in self.cleaned.iterdir() if path.suffix != ".part"}
        files = [path for path in self.incoming.glob("*") if path.suffix in KINDS and path.stem not in done]
        return sorted(files, key=lambda path: (_arrived(path), path.name))

    def clean(self, file: Path) -> None:
        ended = self._in_own_process(file)
        if ended == 0:
            return
        self.crashes[file.name] += 1
        if ended == UNREADABLE or self.crashes[file.name] >= MOST_ATTEMPTS:
            (self.cleaned / f"{file.stem}.unreadable").touch()

    def _in_own_process(self, file: Path) -> int | None:
        module, ending = KINDS[file.suffix]
        copy = self.cleaned / f"{file.stem}{ending}"
        return run_alone(f"wellspace_worker.files.{module}", file, copy, limits=self.limits)


def _arrived(file: Path) -> float:
    try:
        return file.stat().st_mtime
    except FileNotFoundError:
        # Somebody took the answer back just now.
        return 0


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="wellspace-files", description="Cleans files of participants.")
    parser.add_argument("exchange", type=Path, help="the folder shared with the application")
    parser.add_argument("--once", action="store_true", help="stop when nothing is waiting")
    parser.add_argument("--memory-mb", type=int, default=2500, help="most memory for one file")
    parser.add_argument("--seconds", type=int, default=60, help="most time for one file")
    options = parser.parse_args(arguments)
    cleaner = Cleaner(options.exchange, Limits(options.memory_mb, options.seconds))
    while True:
        for file in cleaner.waiting():
            cleaner.clean(file)
        if options.once and not cleaner.waiting():
            return
        time.sleep(PAUSE_S)
