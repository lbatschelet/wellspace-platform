"""Puts small faults into changed code, one after the other, and expects a test to notice each of them.

    make faults BASE=origin/main                      the lines that changed since then
    make faults ONLY="server/src/wellspace/web/*.py"  whole files, to find old gaps

Programs think up the faults, mutmut for Python and Stryker for TypeScript: `<` becomes `<=`, a condition is
always true, an argument is missing. So a test that only runs a line, without looking at what it does, is not
enough. Texts are left alone. A fault that changes nothing anybody could notice goes into
contracts/harmless.yaml, with the reason.
"""

import argparse
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

REPOSITORY = Path(__file__).resolve().parents[1]
CODE = re.compile(r"(server|worker)/src/.+\.py|web/(apps|packages)/[^/]+/src/.+\.tsx?")
NO_CODE = re.compile(r".*/(migrations|gallery)/.*|.*\.test\.tsx?|web/packages/api/src/schema\.ts")
HUNK = re.compile(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@")
TEXT = re.compile(r"'[^']*'|\"[^\"]*\"")
CAST = re.compile(r"\bcast\(\s*(None|'[^']*'|\"[^\"]*\"),")
"""Which type a value has: only read by the type checker."""
SAME = (
    (re.compile(r",\s*strict=\w+|(?<=[(, ])strict=\w+,?"), ""),
    (re.compile(r"(\.reshape\([^()]*)-[12]\b"), r"\1-1"),
    (re.compile(r"\.astype\((None|float|np\.float64)\)"), ".astype(float)"),
)
"""Other words for the same: `strict` only guards against a mistake in the code beside it, NumPy takes every
number below zero as "whatever is left", and None as its usual kind of number."""
MESSAGE = re.compile(r"(raise \w+\()?f?['\"]")
MOST_MEMORY_KB = 3_000_000
"""For each process. Our tests need about a third of it."""
Lines = dict[str, set[int]]
"""Of each file, the numbers of the lines that count."""


@dataclass(frozen=True)
class Fault:
    file: str
    change: str
    to: str

    @property
    def in_a_text(self) -> bool:
        """Another text, or no text at all where it only explains something."""
        if TEXT.sub("", self.change) == TEXT.sub("", self.to):
            return True
        if CAST.sub("cast(", self.change) == CAST.sub("cast(", self.to):
            return True
        if without_same(self.change) == without_same(self.to):
            return True
        return bool(MESSAGE.match(self.change)) and TEXT.sub("None", self.change) == TEXT.sub("None", self.to)


def without_same(line: str) -> str:
    for pattern, instead in SAME:
        line = pattern.sub(instead, line)
    return re.sub(r",\s*\)", ")", line)


def harmless() -> dict[Fault, str]:
    listed = yaml.safe_load((REPOSITORY / "contracts" / "harmless.yaml").read_text()) or []
    return {Fault(entry["file"], entry["change"], entry["to"]): entry["because"] for entry in listed}


def is_code(name: str) -> bool:
    return bool(CODE.fullmatch(name)) and not NO_CODE.fullmatch(name)


def changed(diff: str) -> Lines:
    """The new lines in what `git diff --unified=0` says."""
    lines: Lines = {}
    name = ""
    for row in diff.splitlines():
        if row.startswith("+++ "):
            name = row.removeprefix("+++ ").removeprefix("b/")
        elif (hunk := HUNK.match(row)) and is_code(name):
            start, count = int(hunk[1]), int(hunk[2] or 1)
            lines.setdefault(name, set()).update(range(start, start + count))
    return {name: numbers for name, numbers in lines.items() if numbers}


def whole(pattern: str) -> Lines:
    names = (str(path.relative_to(REPOSITORY)) for path in REPOSITORY.glob(pattern) if path.is_file())
    return {name: set(range(1, count(name) + 1)) for name in names if is_code(name)}


def count(name: str) -> int:
    return len((REPOSITORY / name).read_text().splitlines())


def functions(source: str, lines: set[int]) -> Iterator[str]:
    """The functions around these lines, by the names that mutmut, the tool for Python, gives them."""
    for node in ast.parse(source).body:
        inside = node.body if isinstance(node, ast.ClassDef) else [node]
        for each in inside:
            if not isinstance(each, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            if lines.isdisjoint(range(each.lineno, (each.end_lineno or each.lineno) + 1)):
                continue
            yield f"xǁ{node.name}ǁ{each.name}" if isinstance(node, ast.ClassDef) else f"x_{each.name}"


def module(name: str) -> str:
    return re.sub(r"\.__init__$", "", name.split("/src/")[1].removesuffix(".py").replace("/", "."))


def replaced(shown: str) -> tuple[str, str]:
    """The old and the new lines of a fault, from its diff."""
    rows = [row for row in shown.splitlines() if not row.startswith(("---", "+++", "#"))]
    old, new = ("\n".join(row[1:].strip() for row in rows if row.startswith(sign)) for sign in "-+")
    return old, new


def python(part: str, lines: Lines, folder: Path) -> list[Fault]:
    """The faults in a copy of this part that no test noticed."""
    copy = folder / "repository"
    if not copy.exists():
        ignored = shutil.ignore_patterns(".git", ".venv", "node_modules", "data", "test-results", ".*_cache")
        shutil.copytree(REPOSITORY, copy, symlinks=True, ignore=ignored)
    files = [name.removeprefix(f"{part}/") for name in lines]
    settings = {"source_paths": ["src"], "only_mutate": files, "mutants_dir": f"../faults-{part}"}
    if part == "server":
        settings |= {"also_copy": ["manage.py"], "pytest_add_cli_args": ["--reuse-db"]}
    with (copy / part / "pyproject.toml").open("a") as project:
        project.write("\n[tool.mutmut]\n")
        project.writelines(f"{key} = {json.dumps(value)}\n" for key, value in settings.items())
    chosen = [
        f"{module(name)}.{function}__mutmut_*"
        for name, numbers in lines.items()
        for function in functions((REPOSITORY / name).read_text(), numbers)
    ]
    if not chosen:
        return []
    done = mutmut(copy / part, "run", *chosen)
    if "nothing matches" in done.stderr:
        return []
    if done.returncode:
        raise SystemExit(f"The tests of {part} could not run.\n{(done.stdout + done.stderr)[-3000:]}")
    return [
        fault
        for name, numbers in lines.items()
        for fault in unnoticed(copy / part, copy / f"faults-{part}", name)
        if touches(fault, numbers)
    ]


def unnoticed(project: Path, results: Path, name: str) -> Iterator[Fault]:
    meta = results / f"{name.split('/', maxsplit=1)[1]}.meta"
    codes = json.loads(meta.read_text())["exit_code_by_key"] if meta.exists() else {}
    survived, no_tests = 0, (5, 33)
    for key, code in codes.items():
        if code in (survived, *no_tests):
            yield Fault(name, *replaced(mutmut(project, "show", key).stdout))


def touches(fault: Fault, numbers: set[int]) -> bool:
    text = (REPOSITORY / fault.file).read_text().splitlines()
    return not {text[number - 1].strip() for number in numbers}.isdisjoint(fault.change.splitlines())


def mutmut(project: Path, *words: str) -> subprocess.CompletedProcess[str]:
    program = REPOSITORY / project.name / ".venv" / "bin" / "mutmut"
    environment = {**os.environ, "WELLSPACE_DEBUG": "1", "WELLSPACE_DB_NAME": "wellspace_faults"}
    # A fault can make code ask for as much memory as there is, which would end the whole machine on GitHub.
    # With a limit only the test with that fault fails, and so notices it. `-S`: tests may set another one.
    limited = ["sh", "-c", f'ulimit -S -v {MOST_MEMORY_KB} 2>/dev/null; exec "$@"', "sh", program, *words]
    return subprocess.run(limited, cwd=project, env=environment, capture_output=True, text=True, check=False)


def ranges(numbers: Iterable[int]) -> Iterator[tuple[int, int]]:
    """Neighbouring numbers together: 1, 2, 3, 7 are 1 to 3 and 7 to 7."""
    ordered = sorted(numbers)
    starts = [each for each in ordered if each - 1 not in numbers]
    ends = [each for each in ordered if each + 1 not in numbers]
    yield from zip(starts, ends, strict=True)


def typescript(lines: Lines) -> list[Fault]:
    """The settings are in web/stryker.config.json. Constants of a module get no faults: they are read before
    any test starts, so all tests would have to run for each of them."""
    report = REPOSITORY / "web" / "test-results" / "faults.json"
    report.unlink(missing_ok=True)
    places = [
        f"{name.removeprefix('web/')}:{start}-{end}"
        for name, numbers in lines.items()
        for start, end in ranges(numbers)
    ]
    beside(REPOSITORY / "web" / "test-results" / "faults")
    command = ["pnpm", "exec", "stryker", "run", "--mutate", ",".join(places)]
    done = subprocess.run(command, cwd=REPOSITORY / "web", capture_output=True, text=True, check=False)
    if done.returncode or not report.exists():
        raise SystemExit(f"The tests of web could not run.\n{(done.stdout + done.stderr)[-3000:]}")
    return list(survivors(json.loads(report.read_text())))


def beside(copies: Path) -> None:
    """Some tests of the web apps read the server and the worker, and look for them beside `web`. Stryker
    works on copies of `web` in this folder, so the others have to stand there too."""
    copies.mkdir(parents=True, exist_ok=True)
    for part in ("contracts", "server", "worker"):
        link = copies / part
        link.unlink(missing_ok=True)
        link.symlink_to(REPOSITORY / part, target_is_directory=True)


def survivors(report: dict[str, Any]) -> Iterator[Fault]:
    for name, file in report["files"].items():
        rows = file["source"].splitlines()
        for mutant in file["mutants"]:
            if mutant["status"] in ("Survived", "NoCoverage"):
                yield Fault(f"web/{name}", *written(rows, mutant))


def written(rows: list[str], mutant: dict[str, Any]) -> tuple[str, str]:
    """The lines around a fault as they are, and as the fault makes them."""
    start, end = mutant["location"]["start"], mutant["location"]["end"]
    old = "\n".join(rows[start["line"] - 1 : end["line"]])
    after = rows[end["line"] - 1][end["column"] - 1 :]
    new = rows[start["line"] - 1][: start["column"] - 1] + mutant["replacement"] + after
    return tuple("\n".join(row.strip() for row in text.splitlines()) for text in (old, new))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("base", nargs="?", default="origin/main", help="what the lines are compared with")
    parser.add_argument("--only", nargs="*", help="whole files, such as server/src/wellspace/web/*.py")
    chosen = parser.parse_args()
    if chosen.only:
        lines = {name: numbers for pattern in chosen.only for name, numbers in whole(pattern).items()}
    else:
        command = ["git", "diff", "--unified=0", "--no-renames", f"{chosen.base}...HEAD"]
        lines = changed(
            subprocess.run(command, cwd=REPOSITORY, check=True, capture_output=True, text=True).stdout
        )
    known = harmless()
    faults = [fault for fault in found(lines) if not fault.in_a_text and fault not in known]
    for fault in faults:
        sys.stdout.write(f"\n{fault.file}: no test notices\n  {fault.change}\n  -> {fault.to}\n")
    sys.stdout.write(f"\n{len(faults)} faults in {len(lines)} files went unnoticed.\n")
    sys.exit(bool(faults))


def found(lines: Lines) -> Iterator[Fault]:
    with tempfile.TemporaryDirectory(prefix="wellspace-faults-") as folder:
        for part in ("server", "worker", "web"):
            mine = {name: numbers for name, numbers in lines.items() if name.startswith(f"{part}/")}
            if not mine:
                continue
            yield from typescript(mine) if part == "web" else python(part, mine, Path(folder))


if __name__ == "__main__":
    main()
