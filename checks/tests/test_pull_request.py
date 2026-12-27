import json
import subprocess
from collections.abc import Callable
from pathlib import Path
from unittest.mock import Mock

import later_tables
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
        "Rules and code change together. Change checks/limits.py in a commit of its own"
    ]


def test_settings_of_tools_are_rules_and_packages_are_not(repository: Write) -> None:
    repository(settings='[project]\nname = "b"\n[tool.ruff]\nline-length = 110\n')
    assert pull_request.Change("main").rules() == []
    repository(settings='[project]\nname = "b"\n[tool.ruff]\nline-length = 200\n')
    assert pull_request.Change("main").rules() == ["server/pyproject.toml"]


def test_an_exception_that_is_no_longer_needed_is_no_change_of_rules(repository: Write) -> None:
    def settings(*exceptions: str) -> str:
        listed = json.dumps(list(exceptions))
        return f'[[tool.importlinter.contracts]]\nid = "tables"\nignored_imports = {listed}\n'

    repository(settings=settings("a -> b", "c -> d"))
    subprocess.run(["git", "branch", "-f", "main", "work"], cwd=pull_request.ROOT, check=True)
    repository(settings=settings("a -> b"))
    assert pull_request.Change("main").rules() == []
    repository(settings='[[tool.importlinter.contracts]]\nid = "tables"\n')
    assert pull_request.Change("main").rules() == []
    repository(settings=settings("a -> b", "e -> f"))
    assert pull_request.Change("main").rules() == ["server/pyproject.toml"]


def test_the_commands_of_the_web_part_are_rules(repository: Write) -> None:
    repository(commands='{"scripts": {"check:lint": "true"}, "dependencies": {"a": "1"}}')
    assert pull_request.Change("main").rules() == ["web/package.json"]
    subprocess.run(["git", "branch", "-f", "main", "work"], cwd=pull_request.ROOT, check=True)
    repository(commands='{"scripts": {"check:lint": "true"}, "dependencies": {"a": "2"}}')
    assert pull_request.Change("main").rules() == []


def test_files_that_are_no_text_are_passed_over(repository: Write, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pull_request, "all_pass", lambda *_: False)
    for number in range(2):
        for name in ("house.glb", "server/tests/house.glb"):
            path = pull_request.ROOT / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"glTF" + bytes([0xA0 + number]))
        repository(code=f"x = {number}\n", test=f"t = {number}\n")
    commit = pull_request.commits("main")[-1]
    assert (commit.rules(), commit.tests_came_first()) == ([], [])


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
    assert pull_request.Change("main").risen() == []
    repository(known=known(4))
    assert pull_request.Change("main").risen() == ["checks/known.json: uncovered rises from 3 to 4"]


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


@pytest.mark.parametrize(
    ("migrates", "fails", "problems"),
    [
        (True, [], []),
        (True, ["x = 1\n"], ["The version before does not work with the new migrations"]),
        (True, ["x = 0\n"], ["v0.1.0 does not work with the new migrations"]),
        (False, [], ["The new migrations do not run"]),
    ],
)
def test_main_and_the_releases_have_to_work_with_new_migrations(
    repository: Write, monkeypatch: pytest.MonkeyPatch, migrates: bool, fails: list[str], problems: list[str]
) -> None:
    monkeypatch.setitem(NAMES, "migration", "server/src/wellspace/places/migrations/0003_more.py")
    # Two releases: one is older, and the other is what stands on main.
    repository(code="x = 0\n")
    for command in ("tag v0.1.0", "checkout main", "tag v0.2.0", "checkout -B work"):
        subprocess.run(["git", *command.split()], cwd=pull_request.ROOT, check=True)
    monkeypatch.setattr(pull_request.released, "tags", lambda _root: ["v0.1.0", "v0.2.0"])
    prepared: list[Path] = []
    monkeypatch.setattr(pull_request, "add_packages", prepared.append)
    ran: list[tuple[str, bool]] = []

    def run(_part: str, words: list[str], folder: Path) -> bool:
        ran.append(((folder / NAMES["code"]).read_text(), "--create-db" in words))
        assert "--reuse-db" in words
        # Old tests may empty the database, although it has tables that they do not know.
        assert ("later_tables" in words) == (folder != pull_request.ROOT)
        if folder == pull_request.ROOT:
            return migrates
        assert prepared[-1] == folder / "server"
        return ran[-1][0] not in fails

    monkeypatch.setattr(pull_request, "all_pass", run)
    repository(code="x = 2\n")
    assert pull_request.Change("main").can_go_back() == ran == []
    repository(migration="add\n")
    found = pull_request.Change("main").can_go_back()
    each = [("x = 2\n", True), ("x = 1\n", False), ("x = 2\n", True), ("x = 0\n", False)]
    assert ran == (each if migrates else each[:1])
    assert [text.partition(". ")[0] for text in found] == problems


def test_old_tests_can_empty_tables_that_later_ones_point_to() -> None:
    database = Mock()
    later_tables.flush.sql_flush("plain", database, reset_sequences=False, allow_cascade=False)
    assert database.ops.sql_flush.call_args.kwargs == {"reset_sequences": False, "allow_cascade": True}


def test_each_commit_is_looked_at_alone(repository: Write) -> None:
    repository(rules="LIMIT = 9\n")
    repository(code="x = 1\n" + "y = 2\n" * 300)
    repository(code="x = 1\n" + "y = 2\n" * 600)
    assert [commit.problems() for commit in pull_request.commits("main")] == [[], [], []]
    repository(code="x = 3\n", rules="LIMIT = 10\n")
    [*_, last] = pull_request.commits("main")
    assert last.title.endswith(" x")
    assert last.problems() == [
        "604 changed lines without tests, at most 400. Split it",
        "Rules and code change together. Change checks/limits.py in a commit of its own",
    ]


def test_tests_come_first_in_each_commit(repository: Write, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def run(_part: str, _names: list[str], folder: Path) -> bool:
        seen.append((folder / NAMES["code"]).read_text() + (folder / NAMES["test"]).read_text())
        return False

    monkeypatch.setattr(pull_request, "all_pass", run)
    repository(code="x = 2\n", test="t = 2\n")
    repository(code="x = 3\n", test="t = 3\n")
    assert [commit.tests_came_first() for commit in pull_request.commits("main")] == [[], []]
    assert seen == ["x = 1\nt = 2\n", "x = 2\nt = 3\n"]


@pytest.mark.parametrize(("added", "problems"), [(0, 0), (401, 1)])
def test_a_merge_counts_only_what_neither_branch_has(repository: Write, added: int, problems: int) -> None:
    def git(*words: str) -> None:
        identity = ["-c", "user.name=T", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", *identity, *words], cwd=pull_request.ROOT, check=True, capture_output=True)

    repository(test="t = 1\n")
    git("checkout", "main")
    repository(code="x = 1\n" + "y = 2\n" * 500)
    git("checkout", "work")
    git("merge", "--no-commit", "--no-ff", "main")
    repository(commands="\n" * added + "{}\n")
    assert len([p for commit in pull_request.commits("main") for p in commit.problems()]) == problems


def test_the_command_says_which_commit_is_wrong(
    repository: Write, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.argv", ["pull_request.py", "main", "--quick"])
    repository(rules="LIMIT = 9\n")
    assert pull_request.main() == 0
    assert capsys.readouterr().out == "::warning title=This changes the rules::checks/limits.py\n"
    repository(code="y = 2\n" * 500, known=known(4))
    assert pull_request.main() == 1
    [_, whole, commit] = capsys.readouterr().out.splitlines()
    assert whole == "::error::checks/known.json: uncovered rises from 3 to 4"
    assert commit.endswith(" x: 501 changed lines without tests, at most 400. Split it")
