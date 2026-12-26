import json
import subprocess
from collections.abc import Callable
from pathlib import Path

import pull_request
import pytest

Write = Callable[..., None]


@pytest.mark.parametrize(
    ("name", "kind"),
    [
        ("server/src/wellspace/web/api.py", "code"),
        ("web/apps/studio/src/App.tsx", "code"),
        ("web/apps/studio/src/App.test.tsx", "test"),
        ("web/tests/journeys/studio.spec.ts", "test"),
        ("web/tests/setup.ts", "test"),
        ("worker/tests/conftest.py", "test"),
        ("contracts/breaks.yaml", "test"),
        ("checks/tests/test_limits.py", "test"),
        ("web/pnpm-lock.yaml", "generated"),
        ("contracts/openapi.json", "generated"),
        ("checks/known.json", "generated"),
        ("checks/limits.py", "rules"),
        (".github/workflows/check.yml", "rules"),
        ("CONTRIBUTING.md", "rules"),
        ("contracts/promises.yaml", "rules"),
        ("contracts/place.schema.json", "rules"),
        ("web/eslint.config.js", "rules"),
        ("server/pyproject.toml", "other"),
        ("docs/decisions/0001-one-application.md", "other"),
    ],
)
def test_every_file_has_a_kind(name: str, kind: str) -> None:
    assert pull_request.kind(name) == kind


@pytest.fixture
def repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Write:
    """A small repository. Calling it writes files and commits them on a branch."""
    monkeypatch.setattr(pull_request, "ROOT", tmp_path)

    def git(*words: str) -> None:
        identity = ["-c", "user.name=T", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", *identity, *words], cwd=tmp_path, check=True, capture_output=True)

    def write(**files: str) -> None:
        for name, content in files.items():
            path = tmp_path / NAMES[name]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        git("add", "-A")
        git("commit", "-m", "x", "--allow-empty")

    git("init", "-b", "main")
    write(code="x = 1\n", settings='[project]\nname = "a"\n[tool.ruff]\nline-length = 110\n', known=known(3))
    git("checkout", "-b", "work")
    return write


NAMES = {
    "code": "server/src/a.py",
    "test": "server/tests/test_a.py",
    "rules": "checks/limits.py",
    "settings": "server/pyproject.toml",
    "commands": "web/package.json",
    "known": "checks/known.json",
    "promises": "contracts/promises.yaml",
}


def known(count: int) -> str:
    return json.dumps({"uncovered": {"server/src/a.py": count}})


def test_a_small_change_of_code_is_fine(repository: Write) -> None:
    repository(code="x = 2\n")
    change = pull_request.Change("main")
    assert change.problems() == []
    assert change.rules() == []


def test_400_changed_lines_are_fine_and_one_more_is_too_much(repository: Write) -> None:
    repository(code="x = 1\n" + "y = 2\n" * 400, test="z = 1\n" * 999)
    assert pull_request.Change("main").problems() == []
    repository(code="x = 1\n" + "y = 2\n" * 401)
    assert pull_request.Change("main").problems() == [
        "401 changed lines without tests, at most 400. Split it"
    ]


def test_rules_are_changed_alone(repository: Write) -> None:
    repository(rules="LIMIT = 9\n")
    change = pull_request.Change("main")
    assert change.rules() == ["checks/limits.py"]
    assert change.problems() == []
    repository(code="x = 2\n")
    assert pull_request.Change("main").problems() == [
        "Rules and code change together. Change checks/limits.py in a pull request of its own"
    ]


def test_settings_of_tools_are_rules_and_packages_are_not(repository: Write) -> None:
    repository(settings='[project]\nname = "b"\n[tool.ruff]\nline-length = 110\n')
    assert pull_request.Change("main").rules() == []
    repository(settings='[project]\nname = "b"\n[tool.ruff]\nline-length = 200\n')
    assert pull_request.Change("main").rules() == ["server/pyproject.toml"]


def test_the_commands_of_the_web_part_are_rules(repository: Write) -> None:
    repository(commands='{"scripts": {"check:lint": "true"}, "dependencies": {"a": "1"}}')
    assert pull_request.Change("main").rules() == ["web/package.json"]
    subprocess.run(["git", "branch", "-f", "main", "work"], cwd=pull_request.ROOT, check=True)
    repository(commands='{"scripts": {"check:lint": "true"}, "dependencies": {"a": "2"}}')
    assert pull_request.Change("main").rules() == []


@pytest.mark.parametrize("file", ["contracts/promises.yaml", "contracts/modules.yaml"])
def test_a_promise_that_gets_its_test_is_no_change_of_rules(
    repository: Write, monkeypatch: pytest.MonkeyPatch, file: str
) -> None:
    monkeypatch.setitem(NAMES, "promises", file)
    repository(promises="A:\n  A1: {text: Yes, open: later}\n")
    assert pull_request.Change("main").rules() == [file]
    subprocess.run(["git", "branch", "-f", "main", "work"], cwd=pull_request.ROOT, check=True)
    repository(promises="A:\n  A1: {text: Yes}\n")
    assert pull_request.Change("main").rules() == []


def test_the_known_numbers_only_fall(repository: Write) -> None:
    repository(known=known(2))
    assert pull_request.Change("main").problems() == []
    repository(known=known(4))
    assert pull_request.Change("main").problems() == ["checks/known.json: uncovered rises from 3 to 4"]


def test_new_tests_that_already_pass_without_the_change_are_refused(
    repository: Write, monkeypatch: pytest.MonkeyPatch
) -> None:
    old_code: list[str] = []

    def run(_part: str, _names: list[str], folder: Path) -> bool:
        old_code.append((folder / NAMES["code"]).read_text() + (folder / NAMES["test"]).read_text())
        return passes

    monkeypatch.setattr(pull_request, "all_pass", run)
    passes = True
    repository(code="x = 2\n", test="t = 1\n")
    problems = pull_request.Change("main").tests_came_first()
    assert problems == ["server: the changed tests also pass without the change, so they do not test it"]
    assert old_code == ["x = 1\nt = 1\n"]
    passes = False
    assert pull_request.Change("main").tests_came_first() == []


def test_only_code_or_only_tests_need_no_comparison(
    repository: Write, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(pull_request, "all_pass", lambda *_: pytest.fail("nothing to run"))
    repository(test="t = 1\n")
    assert pull_request.Change("main").tests_came_first() == []
    subprocess.run(["git", "branch", "-f", "main", "work"], cwd=pull_request.ROOT, check=True)
    repository(code="x = 2\n")
    assert pull_request.Change("main").tests_came_first() == []
