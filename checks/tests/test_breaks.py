"""Every deliberate break runs only the tests that belong to its promise."""

from pathlib import Path

import breaks
import pytest

SERVER = breaks.Break("A7", "x", "server/src/a.py", "a", "b")
WEB = breaks.Break("A7", "x", "web/apps/survey/src/a.ts", "a", "b")
BROWSER = breaks.Break("A7", "x", "web/apps/survey/src/a.ts", "a", "b", in_a_browser=True)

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


@pytest.mark.parametrize(
    ("broken", "files"),
    [
        (SERVER, ["tests/deep/test_b.py", "tests/test_a.py"]),
        (WEB, ["apps/survey/src/deep/a.test.tsx"]),
        (BROWSER, ["tests/journeys/d.spec.ts"]),
    ],
)
def test_only_files_that_name_the_promise_run(tmp_path: Path, broken: breaks.Break, files: list[str]) -> None:
    for name, text in FILES.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    assert breaks.tests_of(broken, tmp_path) == files


@pytest.mark.parametrize(
    ("changed", "before", "expected"),
    [
        (set(), [SERVER, WEB, BROWSER], []),
        ({"server/src/a.py"}, [SERVER, WEB, BROWSER], [SERVER]),
        ({"server/tests/deep/test_b.py", "server/tests/test_c.py"}, [SERVER, WEB, BROWSER], [SERVER]),
        ({"web/apps/survey/src/a.ts"}, [SERVER, WEB, BROWSER], [WEB, BROWSER]),
        ({"web/tests/journeys/d.spec.ts"}, [SERVER, WEB, BROWSER], [BROWSER]),
        ({"docs/running.md"}, [SERVER, BROWSER], [WEB]),
    ],
    ids=["nothing", "its code", "its tests", "code of two", "a journey", "a new break"],
)
def test_a_pull_request_makes_the_breaks_it_touches(
    tmp_path: Path, changed: set[str], before: list[breaks.Break], expected: list[breaks.Break]
) -> None:
    for name, text in FILES.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    assert breaks.touched([SERVER, WEB, BROWSER], changed, before, tmp_path) == expected


VITEST = " Test Files  1 failed (1)\n      Tests  {}\n"


@pytest.mark.parametrize(
    ("part", "code", "output", "noticed"),
    [
        ("server", 1, "1 failed in 0.4s", True),
        ("server", 2, "no such option", False),
        ("web", 1, VITEST.format("1 failed | 3 passed (4)"), True),
        ("web", 1, VITEST.format("no tests"), False),
        ("web", 1, "  1 failed\n    [phone] > participant.spec.ts\n", True),
        ("web", 1, "Error: http://localhost:4200/health is already used", False),
        ("web", 0, "  2 passed", False),
    ],
)
def test_only_a_failed_test_has_noticed_a_break(part: str, code: int, output: str, noticed: bool) -> None:
    assert (breaks.seen(part, code, output) is None) == noticed
