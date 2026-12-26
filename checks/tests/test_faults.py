"""Only faults in changed code count, and each is described the way a person would write it down."""

import sys
from pathlib import Path

import faults
import pytest

DIFF = """\
--- a/server/src/wellspace/a.py
+++ b/server/src/wellspace/a.py
@@ -1,2 +3 @@ def f
+x
@@ -9,0 +12,3 @@
+y
--- a/server/tests/test_a.py
+++ b/server/tests/test_a.py
@@ -1 +1 @@
--- a/server/src/wellspace/gone.py
+++ /dev/null
@@ -1,4 +0,0 @@
--- a/web/apps/survey/src/a.tsx
+++ b/web/apps/survey/src/a.tsx
@@ -4,2 +3,0 @@
"""
SOURCE = """\
LIMIT = 3

def first():
    return 1

class Place:
    name = "a"

    def move(self):
        return 2

    def stay(self):
        return 3
"""


def test_only_new_lines_of_code_count() -> None:
    assert faults.changed(DIFF) == {"server/src/wellspace/a.py": {3, 12, 13, 14}}


@pytest.mark.parametrize(
    "name",
    [
        "server/src/wellspace/places/migrations/0001_initial.py",
        "web/packages/api/src/schema.ts",
        "web/packages/design/src/gallery/main.tsx",
        "web/apps/survey/src/visit.test.ts",
        "checks/faults.py",
    ],
)
def test_tests_and_generated_files_get_no_faults(name: str) -> None:
    assert not faults.is_code(name)


@pytest.mark.parametrize(
    ("lines", "names"),
    [({1}, []), ({4}, ["x_first"]), ({7}, []), ({4, 10}, ["x_first", "xǁPlaceǁmove"])],
)
def test_finds_the_functions_around_changed_lines(lines: set[int], names: list[str]) -> None:
    assert list(faults.functions(SOURCE, lines)) == names


def test_names_modules_as_python_does() -> None:
    assert faults.module("server/src/wellspace/web/api.py") == "wellspace.web.api"
    assert faults.module("server/src/wellspace/web/__init__.py") == "wellspace.web"


def test_reads_the_old_and_the_new_line_of_a_fault() -> None:
    shown = "# x: survived\n--- a.py\n+++ a.py\n@@ -1,3 +1,3 @@\n def f():\n-    a < b\n+    a <= b\n"
    assert faults.replaced(shown) == ("a < b", "a <= b")


def test_neighbouring_lines_go_together() -> None:
    assert list(faults.ranges({7, 1, 3, 2})) == [(1, 3), (7, 7)]


def test_reads_only_unnoticed_faults_from_a_report() -> None:
    def mutant(status: str, replacement: str) -> dict:
        place = {"start": {"line": 2, "column": 7}, "end": {"line": 2, "column": 12}}
        return {"status": status, "replacement": replacement, "location": place}

    mutants = [mutant("Survived", "true"), mutant("Killed", "x"), mutant("NoCoverage", "false")]
    report = {"files": {"apps/a.ts": {"source": "f(\n  if (a < b) c\n)", "mutants": mutants}}}
    # Columns count from one, and the end is not part of it.
    assert [(fault.file, fault.to) for fault in faults.survivors(report)] == [
        ("web/apps/a.ts", "if (true) c"),
        ("web/apps/a.ts", "if (false) c"),
    ]


def test_a_changed_text_is_no_fault() -> None:
    assert faults.Fault("a.py", 'x = say("hi", 1)', 'x = say("XXhiXX", 1)').in_a_text
    assert not faults.Fault("a.py", 'x = say("hi", 1)', 'x = say("hi", 2)').in_a_text


def test_a_missing_explanation_is_no_fault_but_a_missing_name_is() -> None:
    assert faults.Fault("a.py", 'raise ValueError("Too short")', "raise ValueError(None)").in_a_text
    assert faults.Fault("a.py", '"Export it again.",', "None,").in_a_text
    assert not faults.Fault("a.py", 'x = y.get("nodes", [])', "x = y.get(None, [])").in_a_text


def test_other_words_for_the_same_are_no_fault() -> None:
    def same(change: str, to: str) -> bool:
        return faults.Fault("a.py", change, to).in_a_text

    assert same("zip(a, b, strict=True)", "zip(a, b, strict=None)")
    assert same("zip(a, b, strict=True)", "zip(a, b, )")
    assert same("a.reshape(-1, 3)", "a.reshape(-2, 3)")
    assert same("a.reshape(count, -1)", "a.reshape(count, -2)")
    assert same("a.astype(np.float64)", "a.astype(None)")
    assert not same("zip(a, b, strict=True)", "zip(a, strict=True)")
    assert not same("a.reshape(-1, 3)", "a.reshape(-1, 4)")
    assert not same("a.reshape(-1, 3)", "a.reshape(+1, 3)")
    assert not same("a.astype(int)", "a.astype(None)")


def test_a_copy_of_the_web_apps_finds_the_other_parts_beside_it(tmp_path: Path) -> None:
    for _ in range(2):  # also if an earlier run was stopped halfway
        faults.beside(tmp_path / "faults")
    copy = tmp_path / "faults" / "sandbox"
    copy.mkdir()
    assert (copy / ".." / "server" / "src").is_dir()
    assert (copy / ".." / "worker" / "src").is_dir()


def test_harmless_faults_give_a_reason_and_still_fit_the_code() -> None:
    for fault, because in faults.harmless().items():
        rows = {row.strip() for row in (faults.REPOSITORY / fault.file).read_text().splitlines()}
        assert set(fault.change.splitlines()) <= rows, f"{fault.file} no longer says: {fault.change}"
        assert len(because) > 10


SMALL = """\
def cheap(price):
    print("looking")
    return price < 10


def dear(price):
    return price > 90


def far(way):
    return way > 5
"""


def test_only_faults_that_count_are_tried(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    worker = tmp_path / "worker"
    for name, text in {
        "src/small/__init__.py": SMALL,
        "tests/test_small.py": "import small\n\ndef test_cheap():\n    assert small.cheap(5)\n",
        "pyproject.toml": "[project]\nname = 'small'\nversion = '1'\n",
    }.items():
        (worker / name).parent.mkdir(parents=True, exist_ok=True)
        (worker / name).write_text(text)
    (tmp_path / "contracts").mkdir()
    (tmp_path / "contracts" / "harmless.yaml").write_text("[]")
    (worker / ".venv").symlink_to(faults.REPOSITORY / "server" / ".venv")
    monkeypatch.setattr(faults, "REPOSITORY", tmp_path)
    tried: list[str] = []
    start = faults.mutmut
    monkeypatch.setattr(
        faults, "mutmut", lambda project, *words: tried.extend(words) or start(project, *words)
    )

    # Nobody changed the last function, and other words in the second line do not count.
    found = faults.python("worker", {"worker/src/small/__init__.py": {2, 3, 7}}, tmp_path / "copy")

    # The one test looks at neither the exact limit nor the other function.
    assert {(fault.change, fault.to) for fault in found} == {
        ('print("looking")', "print(None)"),
        ("return price < 10", "return price <= 10"),
        ("return price < 10", "return price < 11"),
        ("return price > 90", "return price >= 90"),
        ("return price > 90", "return price > 91"),
    }
    assert {name.partition("__mutmut_")[0] for name in tried} == {
        "run",
        "none",
        "small.x_cheap",
        "small.x_dear",
    }
    assert len(tried) == len(["run", "none", "run", *found])


def test_the_name_of_a_type_in_a_cast_is_no_fault_but_its_value_is() -> None:
    assert faults.Fault("a.py", 'x = cast("State", a.state)', "x = cast(None, a.state)").in_a_text
    assert not faults.Fault("a.py", 'x = cast("State", a.state)', 'x = cast("State", None)').in_a_text


def test_a_fault_that_wants_all_memory_does_not_get_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    program = tmp_path / "worker" / ".venv" / "bin" / "mutmut"
    program.parent.mkdir(parents=True)
    program.write_text(f"#!{sys.executable}\nimport sys\nbytearray(int(sys.argv[1]) << 20)\nprint('fine')\n")
    program.chmod(0o755)
    monkeypatch.setattr(faults, "REPOSITORY", tmp_path)
    assert faults.mutmut(tmp_path / "worker", "500").stdout == "fine\n"
    assert "MemoryError" in faults.mutmut(tmp_path / "worker", "4000").stderr
