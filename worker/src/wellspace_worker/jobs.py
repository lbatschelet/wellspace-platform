"""Looks after the shared folder: every job in it ends with a result.json, whatever happens."""

import fcntl
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jsonschema import ValidationError

from wellspace_worker import contracts
from wellspace_worker.problems import Failed, Problem, Refused

__all__ = ["Limits", "run", "run_alone", "taking_turns", "waiting"]

MOST_ATTEMPTS = 3
NO_ID = "00000000-0000-0000-0000-000000000000"


@dataclass(frozen=True)
class Limits:
    memory_mb: int = 6000
    seconds: int = 600


def waiting(jobs: Path, only: str | None = None) -> list[Path]:
    """Jobs without a result, oldest first. `only` leaves some to another worker: "area" or "model"."""
    folders = [path.parent for path in jobs.glob("*/job.json") if not (path.parent / "result.json").exists()]
    if only is not None:
        folders = [folder for folder in folders if _kind(folder) == only]
    return sorted(folders, key=lambda folder: ((folder / "job.json").stat().st_mtime, folder.name))


def _kind(folder: Path) -> str:
    """Only what is certainly a map area may go to the worker with internet access."""
    try:
        area = json.loads((folder / "job.json").read_text())["task"]["kind"] == "area"
    except (ValueError, KeyError, TypeError):
        area = False
    return "area" if area else "model"


def run(folder: Path, limits: Limits) -> dict[str, Any] | None:
    """Does the job unless it is done already or another worker has it. Returns the result."""
    with _claimed(folder) as mine:
        done = folder / "result.json"
        if not mine:
            return None
        if not done.exists():
            _finish(folder, _attempt(folder, limits))
        result: dict[str, Any] = json.loads(done.read_text())
        return result


@contextmanager
def _claimed(folder: Path) -> Iterator[bool]:
    """The lock disappears with the process, so a crash never leaves a job blocked."""
    with (folder / ".lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        yield True


@contextmanager
def taking_turns(jobs: Path) -> Iterator[None]:
    """For a small server: while one worker is in here, the others wait at the door."""
    with (jobs / ".turn").open("w") as door:
        fcntl.flock(door, fcntl.LOCK_EX)
        yield


def _attempt(folder: Path, limits: Limits) -> dict[str, Any]:
    number = folder.name if _is_id(folder.name) else NO_ID
    try:
        number = _job(folder)["id"]
        _count_attempt(folder)
        _remove_leftovers(folder)
        return _in_own_process(folder, limits)
    except Problem as problem:
        outcome = "refused" if isinstance(problem, Refused) else "failed"
        return {
            "format": 1,
            "job": number,
            "outcome": outcome,
            "problems": [problem.as_json()],
            "report": {},
        }


def _job(folder: Path) -> dict[str, Any]:
    try:
        job: dict[str, Any] = json.loads((folder / "job.json").read_text())
        contracts.check("job", job)
    except (ValueError, ValidationError) as error:
        raise Failed("invalid_job", "The import could not start because of a fault on our side.") from error
    return job


def _is_id(name: str) -> bool:
    try:
        contracts.check(
            "job-result", {"format": 1, "job": name, "outcome": "finished", "problems": [], "report": {}}
        )
    except ValidationError:
        return False
    return True


def _count_attempt(folder: Path) -> None:
    """A job that takes the whole worker down with it must not do so for ever."""
    counter = folder / ".attempts"
    attempts = int(counter.read_text()) if counter.exists() else 0
    if attempts >= MOST_ATTEMPTS:
        raise Failed("interrupted", "The import was interrupted several times. Please start it again.")
    counter.write_text(str(attempts + 1))


def _remove_leftovers(folder: Path) -> None:
    shutil.rmtree(folder / "output", ignore_errors=True)
    (folder / "child-result.json").unlink(missing_ok=True)


def _in_own_process(folder: Path, limits: Limits) -> dict[str, Any]:
    if run_alone("wellspace_worker.one_job", folder, limits=limits) is None:
        raise _too_much()
    report = folder / "child-result.json"
    if not report.exists():
        raise _too_much()
    result: dict[str, Any] = json.loads(report.read_text())
    report.unlink()
    return result


def run_alone(module: str, *arguments: object, limits: Limits) -> int | None:
    """Runs a module of ours as a process of its own and says how it ended. Nothing if it took too long."""
    words = [str(word) for word in (*arguments, limits.memory_mb, limits.seconds)]
    command = [sys.executable, "-m", module, *words]
    try:
        done = subprocess.run(command, check=False, timeout=limits.seconds)  # noqa: S603 - our own module
    except subprocess.TimeoutExpired:
        return None
    return done.returncode


def _too_much() -> Refused:
    return Refused(
        "too_much_work",
        "The import took too long or needed too much memory, so we stopped it. "
        "Use a simpler model or a smaller area.",
    )


def _finish(folder: Path, result: dict[str, Any]) -> None:
    """Under another name first and then renamed: the application never sees half a result."""
    if result["outcome"] != "finished":
        shutil.rmtree(folder / "output", ignore_errors=True)
    contracts.check("job-result", result)
    draft = folder / ".result.json"
    with draft.open("w") as file:
        json.dump(result, file, ensure_ascii=False)
        file.flush()
        os.fsync(file.fileno())
    draft.replace(folder / "result.json")
