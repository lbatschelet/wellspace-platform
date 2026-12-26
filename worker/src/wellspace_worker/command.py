"""The command `wellspace-worker`."""

import argparse
import sys
import time
from collections.abc import Sequence
from pathlib import Path

from wellspace_worker.jobs import Limits, run, waiting

PAUSE_S = 2.0


def main(arguments: Sequence[str] | None = None) -> int:
    options = _parse(arguments)
    if options.check_source:
        return _check_source(options.check_source)
    limits = Limits(options.memory_mb, options.seconds)
    options.jobs.mkdir(parents=True, exist_ok=True)
    while True:
        for folder in waiting(options.jobs, options.only):
            result = run(folder, limits)
            if result is not None:
                _say(f"{result['job']}: {result['outcome']}")
        if options.once:
            return 0
        time.sleep(PAUSE_S)


def _parse(arguments: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="wellspace-worker", description=__doc__)
    parser.add_argument("jobs", type=Path, nargs="?", default=Path("../data/jobs"), help="the shared folder")
    parser.add_argument("--once", action="store_true", help="stop when nothing is waiting")
    parser.add_argument("--only", choices=["area", "model"], help="leave the other kind to another worker")
    parser.add_argument("--memory-mb", type=int, default=Limits.memory_mb, help="most memory for one job")
    parser.add_argument("--seconds", type=int, default=Limits.seconds, help="most time for one job")
    parser.add_argument("--check-source", metavar="ID", help="compare a map source with its known points")
    return parser.parse_args(arguments)


def _check_source(source: str) -> int:
    from wellspace_worker.area.check import check_known_points  # noqa: PLC0415 - only needed here
    from wellspace_worker.area.sheets import find  # noqa: PLC0415 - only needed here

    results = check_known_points(find(source))
    for result in results:
        verdict = "fits" if result.fits else "DOES NOT FIT"
        _say(f"{result.point.what}: {result.distance_m:.2f} m away, {verdict}")
    return 0 if all(result.fits for result in results) else 1


def _say(text: str) -> None:
    sys.stdout.write(text + "\n")
    sys.stdout.flush()
