"""The checks on GitHub that `main` asks for exist, and none of them is green by mistake."""

import os
import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"
JOBS = yaml.safe_load((WORKFLOWS / "check.yml").read_text())["jobs"]
MAIN = yaml.safe_load((WORKFLOWS / "main.yml").read_text())["jobs"]
REQUIRED = {"rules", "server", "worker", "web", "journeys", "breaks", "faults", "platform"}
"""As in the settings of `main`. A name that no job has would keep every pull request waiting for ever."""


def test_every_required_check_is_one_job() -> None:
    assert set(JOBS) >= REQUIRED
    assert not [name for name in REQUIRED if "strategy" in JOBS[name]], (
        "each of its parts would have its own name"
    )


def test_every_other_check_counts_towards_a_required_one() -> None:
    assert set(JOBS) - REQUIRED == set(JOBS["faults"]["needs"])


@pytest.mark.parametrize(
    ("moved", "squashed", "checked"), [(False, False, True), (True, False, False), (False, True, False)]
)
def test_main_checks_again_unless_the_merge_is_what_the_pull_request_checked(
    tmp_path: Path, moved: bool, squashed: bool, checked: bool
) -> None:
    def git(*words: str) -> None:
        name = ["-c", "user.name=x", "-c", "user.email=x@example.org", "-c", "init.defaultBranch=main"]
        subprocess.run(["git", *name, *words], cwd=tmp_path, check=True, capture_output=True)

    def commit(file: str) -> None:
        (tmp_path / file).write_text(file)
        git("add", file)
        git("commit", "--message", file)

    git("init")
    commit("old")
    git("switch", "--create", "branch")
    commit("new")
    git("switch", "main")
    if moved:
        commit("of another pull request")
    if squashed:
        commit("new")
    else:
        git("merge", "--no-ff", "branch")

    output = tmp_path / "output"
    output.touch()
    look = MAIN["look"]["steps"][-1]["run"]
    environment = {"GITHUB_OUTPUT": str(output), "PATH": os.environ["PATH"]}
    subprocess.run(["bash", "-e", "-c", look], cwd=tmp_path, env=environment, check=True, capture_output=True)

    assert (output.read_text() == "checked=true\n") == checked
    assert MAIN["check"]["if"] == "needs.look.outputs.checked != 'true'"


@pytest.mark.parametrize("result", ["success", "failure", "cancelled", "skipped"])
def test_faults_is_green_only_if_all_its_parts_are(result: str) -> None:
    assert JOBS["faults"]["if"].startswith("always()"), "GitHub takes a skipped check for a green one"
    [step] = JOBS["faults"]["steps"]
    done = subprocess.run(["bash", "-e", "-c", step["run"]], env={"RESULT": result}, check=False)
    assert (done.returncode == 0) == (result == "success")
