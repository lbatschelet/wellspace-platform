import json
from pathlib import Path

import limits
import pytest


def lines(count: int, indent: str = "") -> str:
    return "".join(f"{indent}x = {number}\n" for number in range(count))


def test_a_file_of_300_lines_is_fine_and_one_more_is_too_long() -> None:
    assert limits.too_long("a.py", lines(300)) == {}
    assert limits.too_long("a.py", lines(301)) == {"a.py": 301}


def test_empty_lines_and_comments_do_not_count() -> None:
    assert limits.too_long("a.py", lines(300) + "\n\n# why\n") == {}


def test_a_function_of_90_lines_is_fine_and_one_more_is_too_long() -> None:
    assert limits.too_long("a.py", "def f():\n" + lines(89, "    ")) == {}
    assert limits.too_long("a.py", "def f():\n" + lines(90, "    ")) == {"a.py: f": 91}
    assert limits.too_long("a.py", "class A:\n  async def f():\n" + lines(90, "    ")) == {"a.py: f": 91}


@pytest.mark.parametrize(
    "line",
    [
        "x = 1  # noqa: PLR2004",
        "x = 1  # noqa",
        "x = 1  # type: ignore[misc]",
        "x = 1  # pragma: no cover",
        "// eslint-disable-next-line no-console",
        "/* eslint-disable */",
        "// @ts-expect-error",
        "/* v8 ignore next */",
    ],
)
def test_every_way_to_ignore_a_warning_is_counted(line: str) -> None:
    assert limits.ignored("a", f"y = 2\n{line}\n") == {"a": 1}
    assert limits.unexplained("a", f"y = 2\n{line}\n") == {"a": 1}


@pytest.mark.parametrize(
    "line",
    [
        "x = 1  # noqa: PLR2004 - a triangle has three corners",
        "x = 1  # type: ignore[misc]  # the library has no types",
        "// eslint-disable-next-line no-console -- the only way to tell",
    ],
)
def test_an_ignored_warning_with_a_reason_is_counted_but_explained(line: str) -> None:
    assert limits.ignored("a", line) == {"a": 1}
    assert limits.unexplained("a", line) == {}


def test_uncovered_lines_and_branches_of_python(tmp_path: Path) -> None:
    summary = {"missing_lines": 2, "missing_branches": 1}
    done = {"missing_lines": 0, "missing_branches": 0}
    report = {"files": {"src/a.py": {"summary": summary}, "src/b.py": {"summary": done}}}
    (tmp_path / "coverage.json").write_text(json.dumps(report))
    assert limits.uncovered("server", tmp_path / "coverage.json") == {"server/src/a.py": 3}


def test_uncovered_lines_and_branches_of_the_web_part(tmp_path: Path) -> None:
    part = {"total": 5, "covered": 3}
    done = {"total": 5, "covered": 5}
    a = str(limits.ROOT / "web/apps/a.ts")
    report = {
        "total": {"lines": part, "branches": part},
        a: {"lines": part, "branches": done, "functions": part},
    }
    (tmp_path / "coverage-summary.json").write_text(json.dumps(report))
    assert limits.uncovered("web", tmp_path / "coverage-summary.json") == {"web/apps/a.ts": 2}


def test_nothing_may_get_worse_and_new_files_start_clean() -> None:
    known = {"old.py": 3, "better.py": 3}
    assert limits.worse({"old.py": 3, "better.py": 1}, known) == []
    assert limits.worse({"old.py": 4}, known) == ["old.py: 4, allowed 3"]
    assert limits.worse({"new.py": 1}, known) == ["new.py: 1, allowed 0"]


def test_recording_only_ever_lowers_a_number() -> None:
    known = {"better.py": 3, "worse.py": 3, "gone.py": 3}
    assert limits.lowered({"better.py": 1, "worse.py": 9, "new.py": 1}, known) == {
        "better.py": 1,
        "worse.py": 3,
    }


def test_what_became_better_has_to_be_written_down(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(limits, "KNOWN", tmp_path / "known.json")
    monkeypatch.setattr(limits, "measured", lambda _: {"long": {"a.py": 400}})
    limits.KNOWN.write_text('{"long": {"a.py": 500, "gone.py": 1}, "uncovered": {"b.py": 2}}')
    assert limits.main(["code"]) == 1
    assert "make record" in capsys.readouterr().out
    assert limits.main(["code", "--record"]) == 0
    assert json.loads(limits.KNOWN.read_text()) == {"long": {"a.py": 400}, "uncovered": {"b.py": 2}}
    limits.KNOWN.write_text('{"long": {"a.py": 399}}')
    assert limits.main(["code"]) == 1
    assert "a.py: 400, allowed 399" in capsys.readouterr().out
