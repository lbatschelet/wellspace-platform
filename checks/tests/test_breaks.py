"""Every deliberate break runs only the tests that belong to its promise."""

import json
import subprocess
from pathlib import Path

import breaks
import pytest

SERVER = breaks.Break("A7", "x", "server/src/a.py", "a", "b")
WORKER = breaks.Break("A7", "x", "worker/src/a.py", "a", "b")
WEB = breaks.Break("A7", "x", "web/apps/survey/src/a.ts", "a", "b")

FILES = {
    "server/tests/test_a.py": '@pytest.mark.promise("A7")',
    "server/tests/deep/test_b.py": '@pytest.mark.promise("A7", "A8")',
    "server/tests/test_c.py": '@pytest.mark.promise("A77")',
    "worker/tests/test_d.py": '@pytest.mark.promise("A7")',
    "web/apps/survey/src/deep/a.test.tsx": "it('[A7] x')",
    "web/packages/design/src/b.test.ts": "it('[A77] x')",
    "web/apps/survey/src/a.ts": "// [A7]",
    "web/apps/survey/node_modules/c.test.ts": "it('[A7] x')",
    "web/tests/journeys/d.spec.ts": "test('[A7] x')",
}


@pytest.fixture
def repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name, text in FILES.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    monkeypatch.setattr(breaks, "REPOSITORY", tmp_path)
    return tmp_path


@pytest.mark.parametrize(
    ("broken", "files"),
    [
        (SERVER, ["tests/deep/test_b.py", "tests/test_a.py"]),
        (WEB, ["apps/survey/src/deep/a.test.tsx"]),
    ],
)
def test_only_files_that_name_the_promise_run(
    repository: Path, broken: breaks.Break, files: list[str]
) -> None:
    assert breaks.tests_of(broken, repository) == files


@pytest.mark.usefixtures("repository")
@pytest.mark.parametrize(
    ("changed", "importing", "expected"),
    [
        (set(), set(), []),
        ({"server/src/other.py"}, set(), [SERVER]),
        ({"server/tests/test_c.py"}, set(), [SERVER]),
        ({"worker/uv.lock"}, set(), [WORKER]),
        ({"web/packages/api/src/far.ts"}, {"apps/survey/src/deep/a.test.tsx"}, [WEB]),
        ({"web/packages/api/src/far.ts"}, {"packages/design/src/b.test.ts"}, []),
        ({"server/src/wellspace/wording/start.json"}, {"apps/survey/src/deep/a.test.tsx"}, [SERVER, WEB]),
        ({"web/pnpm-lock.yaml"}, set(), [WEB]),
        ({"web/tests/setup.ts"}, set(), [WEB]),
        ({"docs/running.md", "contracts/breaks.yaml", "checks/faults.py"}, set(), []),
        ({"contracts/place.schema.json"}, set(), [SERVER, WORKER, WEB]),
        ({"checks/breaks.py"}, set(), [SERVER, WORKER, WEB]),
        ({"something/new"}, set(), [SERVER, WORKER, WEB]),
    ],
)
def test_a_pull_request_makes_the_breaks_it_can_reach(
    monkeypatch: pytest.MonkeyPatch,
    changed: set[str],
    importing: set[str],
    expected: list[breaks.Break],
) -> None:
    monkeypatch.setattr(breaks, "importing", lambda _: importing)
    assert [b for b in (SERVER, WORKER, WEB) if breaks.reaches(changed, b, "main")] == expected


def test_a_break_is_new_if_main_does_not_list_it_the_same_way(monkeypatch: pytest.MonkeyPatch) -> None:
    """Also if main describes its breaks with something that has gone since."""
    listed = [{key: value for key, value in vars(each).items() if key != "promise"} for each in (SERVER, WEB)]
    listed[1]["gone"] = True
    said = {"merge-base": "start", "diff": "docs/running.md", "show": json.dumps({"A7": listed})}
    monkeypatch.setattr(breaks, "git", lambda word, *_: said[word])
    monkeypatch.setattr(breaks, "importing", lambda _: set())
    assert breaks.reached_since("main", [SERVER, WORKER, WEB]) == [WORKER, WEB]


def test_tests_that_read_files_themselves_always_count(
    repository: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """vitest knows who imports what, but not which files a test opens."""
    reading = "packages/design/src/b.test.ts"
    (repository / "web" / reading).write_text("import { readFileSync } from 'node:fs'")
    said = [{"file": str(repository / "web/apps/survey/src/deep/a.test.tsx")}]
    monkeypatch.setattr(
        breaks.subprocess,
        "run",
        lambda command, **_: subprocess.CompletedProcess(command, 0, json.dumps(said)),
    )
    assert breaks.importing.__wrapped__("main") == {"apps/survey/src/deep/a.test.tsx", reading}


VITEST = " Test Files  1 failed (1)\n      Tests  {}\n"


@pytest.mark.parametrize(
    ("part", "code", "output", "noticed"),
    [
        ("server", 1, "1 failed in 0.4s", True),
        ("server", 2, "no such option", False),
        ("web", 1, VITEST.format("1 failed | 3 passed (4)"), True),
        ("web", 1, VITEST.format("no tests"), False),
        ("web", 1, "Error: no such option", False),
        ("web", 0, VITEST.format("2 passed (2)"), False),
    ],
)
def test_only_a_failed_test_has_noticed_a_break(part: str, code: int, output: str, noticed: bool) -> None:
    assert (breaks.seen(part, code, output) is None) == noticed
