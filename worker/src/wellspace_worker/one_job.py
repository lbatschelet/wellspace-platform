"""Does one job. Runs as a process of its own, so that a harmful or huge file cannot hurt anything else.

The process gives up memory and time beyond a limit, and for uploads also the internet.
"""

import json
import os
import resource
import sys
import time
from pathlib import Path
from typing import Any

from wellspace_worker import contracts
from wellspace_worker.model import Imported, import_model
from wellspace_worker.place_write import write_place
from wellspace_worker.problems import Failed, Problem, Refused

MEBIBYTE = 2**20
TOO_BIG = (
    "too_much_memory",
    "The import needs more memory than we allow. Use a simpler model or a smaller area.",
)


def do(job: dict[str, Any], folder: Path) -> dict[str, Any]:
    """Writes the place into `folder`/output and returns the result. Never raises."""
    started = time.monotonic()
    try:
        outcome, problems, report = _work(job, folder)
    except Refused as problem:
        outcome, problems, report = "refused", [problem.as_json()], {}
    except Problem as problem:
        outcome, problems, report = "failed", [problem.as_json()], {}
    except MemoryError:
        outcome, problems, report = "refused", [Refused(*TOO_BIG).as_json()], {}
    except Exception as error:  # noqa: BLE001 - every job has to end with a result
        sys.stderr.write(f"{job['id']}: {type(error).__name__}: {error}\n")
        fault = Failed("internal_error", "Something went wrong on our side. We will look into it.")
        outcome, problems, report = "failed", [fault.as_json()], {}
    report["seconds"] = round(time.monotonic() - started, 1)
    return {"format": 1, "job": job["id"], "outcome": outcome, "problems": problems, "report": report}


def _work(job: dict[str, Any], folder: Path) -> tuple[str, list[dict[str, str]], dict[str, Any]]:
    imported = _import(job["task"], folder / "input")
    written = write_place(imported.scene, imported.description, folder / "output")
    error = imported.reference_error
    report = {
        "input_bytes": imported.input_bytes,
        "triangles": written.triangles,
        "dimensions_m": written.dimensions,
        "reference_error_m": None if error is None else round(error, 3),
    }
    return "finished", written.warnings, report


def _import(task: dict[str, Any], inputs: Path) -> Imported:
    if task["kind"] == "model":
        forbid_internet()
        return import_model(task, inputs)
    from wellspace_worker.area import contract as area  # noqa: PLC0415 - uploads never load this code

    return area.import_area(task)


def forbid_internet() -> None:
    """From here on this process opens no connection. The container's own wall comes on top of this."""
    sys.addaudithook(refuse_internet)


def refuse_internet(event: str, _: tuple[Any, ...]) -> None:
    if event.startswith("socket."):
        raise PermissionError("Uploads are opened without internet access")


def limit(memory_mb: int, seconds: int) -> None:
    resource.setrlimit(resource.RLIMIT_AS, (memory_mb * MEBIBYTE, memory_mb * MEBIBYTE))
    resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds))
    os.nice(10)


def main() -> None:
    folder, memory_mb, seconds = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    limit(memory_mb, seconds)
    job = json.loads((folder / "job.json").read_text())
    result = do(job, folder)
    contracts.check("job-result", result)
    (folder / "child-result.json").write_text(json.dumps(result))


if __name__ == "__main__":
    main()
