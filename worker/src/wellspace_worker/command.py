"""The command `wellspace-worker`."""

import argparse
import os
import sys
import time
from collections.abc import Sequence
from contextlib import nullcontext
from pathlib import Path

from wellspace_worker.jobs import Limits, run, taking_turns, waiting

PAUSE_S = 2.0


def main(arguments: Sequence[str] | None = None) -> int:
    options = _parse(arguments)
    if options.check_source:
        return _check_source(options.check_source)
    limits = Limits(options.memory_mb, options.seconds)
    options.jobs.mkdir(parents=True, exist_ok=True)
    while True:
        for folder in waiting(options.jobs, options.only):
            with taking_turns(options.jobs) if options.take_turns else nullcontext():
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
    parser.add_argument(
        "--take-turns",
        action="store_true",
        default=os.environ.get("WELLSPACE_TAKE_TURNS") == "1",
        help="wait while another worker is busy, for servers with little memory",
    )
    parser.add_argument("--check-source", metavar="ID", help="compare a map source with its known points")
    return parser.parse_args(arguments)


def _check_source(source: str) -> int:
    from wellspace_worker.area import contract as area  # noqa: PLC0415 - only needed here

    results = area.check_known_points(area.find(source))
    for result in results:
        verdict = "fits" if result.fits else "DOES NOT FIT"
        _say(f"{result.point.what}: {result.distance_m:.2f} m away, {verdict}")
    return 0 if all(result.fits for result in results) else 1


def _say(text: str) -> None:
    sys.stdout.write(text + "\n")
    sys.stdout.flush()
