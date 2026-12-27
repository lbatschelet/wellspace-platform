"""200 people answer at the same time. Saving an answer may take at most 0.3 s for 95 of 100 answers.

    python checks/speed.py --database wellspace_speed

Starts the application by itself, with an own, empty database for every measurement. The computers of GitHub
are shared: the same code took between 79 and 1012 ms there. So up to three measurements are made, and one
within the limit is enough. An application that is too slow itself is too slow every time.
"""

import argparse
import os
import random
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from collections.abc import Callable
from pathlib import Path

from client import Browser
from samples import answers

PEOPLE = 200
SECONDS = 15
PAUSE = (2.0, 6.0)
"""Seconds between two answers of one person. Real people are five times slower. With even shorter pauses,
the two processors of a slow computer at GitHub are full, and the measurement says nothing about us."""
LIMIT_S = 0.3
TRIES = 3
PORT = 4500
SURVEY = "/api/survey/turbinenplatz"
SERVER = Path(__file__).resolve().parents[1] / "server"
Measuring = Callable[[], tuple[list[float], list[str]]]
Starting = Callable[[str, str], subprocess.Popen]


def person(start: threading.Barrier, times: list[float], faults: list[str]) -> None:
    phone = Browser(f"http://127.0.0.1:{PORT}")
    try:
        start.wait()
        time.sleep(random.uniform(0, PAUSE[1]))
        visit = phone.send("POST", f"{SURVEY}/visits", {"language": "de", "consent": True})
        body = filled(visit)
        end = time.monotonic() + SECONDS
        while time.monotonic() < end:
            begun = time.perf_counter()
            phone.send("PUT", f"{SURVEY}/submissions/{uuid.uuid4()}", body)
            times.append(time.perf_counter() - begun)
            time.sleep(random.uniform(*PAUSE))
    except Exception as error:  # noqa: BLE001 - every fault counts
        faults.append(repr(error))


def filled(visit: dict) -> dict:
    given = {
        "comfort": 80,
        "heat": {"step": "hot"},
        "reasons": {"shade": 0.5, "wind": -0.5},
        "activity": {"options": ["resting"], "other": None},
        "sounds": {
            "steps": {"pleasant": "very", "lively": "slightly", "annoying": None},
            "order": ["lively", "annoying", "pleasant"],
        },
        "help": {
            "ranking": ["trees", "water", "benches"],
            "order": ["water", "sails", "benches", "meadow", "trees"],
        },
        "hottest": [{"e": 2_681_410, "n": 1_249_330, "h": 403, "reason": "Asphalt"}],
        "view": {"photo": None, "words": "Der Brunnen"},
        "say": {"voice": None, "words": "Den Brunnen"},
        "wish": "Mehr Bäume",
        "return": "Am Abend",
    }
    shown = [entry["question"] for entry in visit["shown"]]
    return {
        **answers(visit["id"]),
        "position": {"e": 2_681_400, "n": 1_249_340, "h": 403},
        "answers": [{"question": key, "state": "answered", "value": given[key]} for key in shown],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, help="is deleted and created again")
    database = parser.parse_args().database
    if not database.endswith("_speed"):
        raise SystemExit("The database is deleted, so its name must end in _speed.")
    if not fast_enough(lambda: with_new_application(database, start, measure)):
        raise SystemExit(f"Too slow {TRIES} times in a row: the limit is {LIMIT_S * 1000:.0f} ms.")


def fast_enough(measured: Measuring) -> bool:
    """Whether one of the measurements stays within the limit. A fault is never forgiven."""
    return any(slowest(*measured()) <= LIMIT_S for _ in range(TRIES))


def with_new_application(
    database: str, begin: Starting, measured: Measuring
) -> tuple[list[float], list[str]]:
    """One measurement. A second one of the same application would run into its limit for one address."""
    with tempfile.TemporaryDirectory() as data:
        server = begin(database, data)
        try:
            return measured()
        finally:
            server.terminate()
            server.wait()


def start(database: str, data: str) -> subprocess.Popen:
    host = os.environ.get("WELLSPACE_DB_HOST", "localhost")
    environment = {
        **os.environ,
        "WELLSPACE_DEBUG": "1",
        "WELLSPACE_DATA": data,
        "WELLSPACE_DB_NAME": database,
        "PGPASSWORD": "wellspace",
    }

    def run(*command: str) -> None:
        subprocess.run(command, cwd=SERVER, env=environment, check=True, stdout=subprocess.DEVNULL)

    fresh = (f"DROP DATABASE IF EXISTS {database}", f"CREATE DATABASE {database}")
    run("psql", "-q", "-h", host, "-U", "wellspace", "postgres", "-c", fresh[0], "-c", fresh[1])
    run("uv", "run", "manage.py", "migrate", "-v0")
    run("uv", "run", "manage.py", "demo")
    command = ["uv", "run", "gunicorn", "wellspace.config.wsgi", "--bind", f"127.0.0.1:{PORT}"]
    command += ["--log-level", "warning"]
    server = subprocess.Popen(command, cwd=SERVER, env={**environment, "WELLSPACE_DEBUG": "0", **secrets()})
    for _ in range(60):
        time.sleep(0.5)
        try:
            Browser(f"http://127.0.0.1:{PORT}").send("GET", "/health")
        except OSError:
            continue
        return server
    server.terminate()
    raise SystemExit("The application did not start.")


def secrets() -> dict[str, str]:
    return {"WELLSPACE_SECRET_KEY": uuid.uuid4().hex, "WELLSPACE_DB_PASSWORD": "wellspace"}


def measure() -> tuple[list[float], list[str]]:
    times: list[float] = []
    faults: list[str] = []
    barrier = threading.Barrier(PEOPLE)
    people = [threading.Thread(target=person, args=(barrier, times, faults)) for _ in range(PEOPLE)]
    for each in people:
        each.start()
    for each in people:
        each.join()
    return times, faults


def slowest(times: list[float], faults: list[str]) -> float:
    """How long 95 of 100 answers took at most."""
    if faults:
        raise SystemExit(f"{len(faults)} of {PEOPLE} people had a problem. The first: {faults[0]}")
    slow = statistics.quantiles(times, n=20)[-1]
    sys.stdout.write(
        f"{PEOPLE} people saved {len(times)} answers in {SECONDS} s. "
        f"Half took under {statistics.median(times) * 1000:.0f} ms, 95 of 100 under {slow * 1000:.0f} ms.\n"
    )
    return slow


if __name__ == "__main__":
    main()
