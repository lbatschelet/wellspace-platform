"""Limits that every file keeps, and the list of old files that do not keep them yet.

`known.json` says how far each of them is off. These numbers may only fall, and new files start at 0:
- long: files over 300 lines and functions over 90, without empty lines and comments. eslint does the web part
- ignored: warnings that a comment switches off
- unexplained: those of them without a reason behind them
- uncovered: lines and branches that no test runs
"""

import argparse
import ast
import json
import re
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KNOWN = ROOT / "checks" / "known.json"
REPORTS = {
    "server": ROOT / "server/coverage/coverage.json",
    "worker": ROOT / "worker/coverage/coverage.json",
    "web": ROOT / "web/coverage/coverage-summary.json",
}
FILE_LINES, FUNCTION_LINES = 300, 90
IGNORE = re.compile(
    r"(?:#\s*(?:noqa(?::\s*[A-Z]+\d+(?:,\s*[A-Z]+\d+)*)?|type:\s*ignore(?:\[[\w,\s-]*\])?|pragma:\s*no\s+\w+)"
    r"|(?://|/\*)\s*(?:eslint-disable[\w-]*|@ts-(?:ignore|expect-error|nocheck)|v8 ignore))(?P<rest>.*)"
)

Counts = dict[str, int]


def too_long(name: str, source: str) -> Counts:
    lines = source.splitlines()

    def length(first: int, last: int) -> int:
        return sum(
            bool(line.strip()) and not line.strip().startswith("#") for line in lines[first - 1 : last]
        )

    functions = [
        n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)
    ]
    sizes = {f"{name}: {f.name}": length(f.lineno, f.end_lineno or f.lineno) for f in functions}
    found = {place: size for place, size in sizes.items() if size > FUNCTION_LINES}
    whole = length(1, len(lines))
    return found | ({name: whole} if whole > FILE_LINES else {})


def ignored(name: str, source: str) -> Counts:
    count = len(IGNORE.findall(source))
    return {name: count} if count else {}


def unexplained(name: str, source: str) -> Counts:
    """A reason follows a dash or, where that is not allowed, a second #."""
    count = sum(not re.search(r"\s(--?|#)\s+\w", found["rest"]) for found in IGNORE.finditer(source))
    return {name: count} if count else {}


def uncovered(part: str, report: Path) -> Counts:
    data = json.loads(report.read_text())
    if part == "web":
        found = {
            str(Path(name).relative_to(ROOT)): sum(
                file[kind]["total"] - file[kind]["covered"] for kind in ("lines", "branches")
            )
            for name, file in data.items()
            if name != "total"
        }
    else:
        found = {
            f"{part}/{name}": file["summary"]["missing_lines"] + file["summary"]["missing_branches"]
            for name, file in data["files"].items()
        }
    return {name: count for name, count in found.items() if count}


def sources() -> dict[str, str]:
    kinds = ["*.py", "*.ts", "*.tsx", "*.js", "*.mjs"]
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", *kinds],
        cwd=ROOT, check=True, capture_output=True, text=True,
    ).stdout.split("\n")  # fmt: skip
    own = "checks/tests/test_limits.py"  # Holds examples of everything that is counted.
    return {
        name: (ROOT / name).read_text() for name in listed if name and name != own and (ROOT / name).exists()
    }


def measured(part: str) -> dict[str, Counts]:
    if part != "code":
        return {"uncovered": uncovered(part, REPORTS[part])}
    found: dict[str, Counts] = {"long": {}, "ignored": {}, "unexplained": {}}
    for name, source in sources().items():
        if name.endswith(".py") and "/migrations/" not in name:
            found["long"] |= too_long(name, source)
        found["ignored"] |= ignored(name, source)
        found["unexplained"] |= unexplained(name, source)
    return found


def worse(now: Counts, known: Mapping[str, int]) -> list[str]:
    return [
        f"{name}: {count}, allowed {known.get(name, 0)}"
        for name, count in sorted(now.items())
        if count > known.get(name, 0)
    ]


def lowered(now: Counts, known: Mapping[str, int]) -> Counts:
    return {name: min(count, now[name]) for name, count in sorted(known.items()) if name in now}


def main(arguments: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", choices=["code", *REPORTS])
    parser.add_argument("--record", action="store_true", help="write down what has become better")
    given = parser.parse_args(arguments)
    known: dict[str, Counts] = json.loads(KNOWN.read_text())
    problems: list[str] = []
    for rule, now in measured(given.part).items():
        listed = known.get(rule, {})
        # The coverage of the other parts is measured in other runs.
        others = {
            n: c for n, c in listed.items() if given.part != "code" and not n.startswith(f"{given.part}/")
        }
        own = {name: count for name, count in listed.items() if name not in others}
        problems += [f"{rule}: {problem}" for problem in worse(now, own)]
        known[rule] = dict(sorted((others | lowered(now, own)).items()))
    if given.record:
        KNOWN.write_text(json.dumps(known, indent=2) + "\n")
    elif known != json.loads(KNOWN.read_text()):
        problems.append("Better than checks/known.json says. Write it down with `make record`")
    sys.stdout.write("".join(f"{problem}\n" for problem in problems))
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
