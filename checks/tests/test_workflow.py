"""The checks on GitHub that `main` asks for exist, and none of them is green by mistake."""

import subprocess
from pathlib import Path

import pytest
import yaml

FILE = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "check.yml"
JOBS = yaml.safe_load(FILE.read_text())["jobs"]
REQUIRED = {"rules", "server", "worker", "web", "journeys", "breaks", "faults", "platform"}
"""As in the settings of `main`. A name that no job has would keep every pull request waiting for ever."""


def test_every_required_check_is_one_job() -> None:
    assert set(JOBS) >= REQUIRED
    assert not [name for name in REQUIRED if "strategy" in JOBS[name]], (
        "each of its parts would have its own name"
    )


def test_every_other_check_counts_towards_a_required_one() -> None:
    assert set(JOBS) - REQUIRED - {"tested"} == set(JOBS["faults"]["needs"])


def test_the_marked_version_passed_every_check_that_main_makes() -> None:
    assert set(JOBS["tested"]["needs"]) == REQUIRED - {"faults"}


@pytest.mark.parametrize("result", ["success", "failure", "cancelled", "skipped"])
def test_faults_is_green_only_if_all_its_parts_are(result: str) -> None:
    assert JOBS["faults"]["if"].startswith("always()"), "GitHub takes a skipped check for a green one"
    [step] = JOBS["faults"]["steps"]
    done = subprocess.run(["bash", "-e", "-c", step["run"]], env={"RESULT": result}, check=False)
    assert (done.returncode == 0) == (result == "success")
