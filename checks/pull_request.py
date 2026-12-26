"""What a pull request as a whole has to keep. Run it on a branch, against the branch it goes to:

    make pull-request BASE=origin/main

- At most 400 changed lines, without tests and generated files.
- Rules, limits and contracts change alone, never together with code, and are pointed out.
- The numbers in checks/known.json fall.
- Tests come first: where code and tests change, at least one of the changed tests fails on the old code.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from functools import cached_property
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
MOST_LINES = 400
KNOWN = "checks/known.json"
PROMISES = ("contracts/promises.yaml", "contracts/modules.yaml")
# The first kind that fits counts.
KINDS = {
    "generated": r"(.*/)?(uv\.lock|pnpm-lock\.yaml)|contracts/openapi\.json|web/packages/api/src/schema\.ts|"
    + re.escape(KNOWN),
    "test": r"(server|worker|web|checks)/tests/.*|web/.*\.(test|spec)\.tsx?|web/.*/gallery/.*"
    r"|contracts/breaks\.yaml",
    "rules": r"(checks|contracts|\.github)/.*|Makefile|.*(CONTRIBUTING|CLAUDE)\.md"
    r"|web/[^/]*(config|knip|jscpd)[^/]*",
    "code": r"(server|worker)/src/.*|web/(apps|packages)/[^/]+/src/.*",
}
A_TEST = re.compile(r".*/test_\w+\.py|.*\.(test|spec)\.tsx?")


def kind(name: str) -> str:
    return next((kind for kind, pattern in KINDS.items() if re.fullmatch(pattern, name)), "other")


def git(*words: str) -> str:
    return subprocess.run(["git", *words], cwd=ROOT, check=True, capture_output=True, text=True).stdout


class Change:
    """Everything between the branch's beginning and now."""

    def __init__(self, base: str) -> None:
        self.base = git("merge-base", base, "HEAD").strip()

    @cached_property
    def lines(self) -> dict[str, int]:
        """How many lines of each file changed."""
        rows = [
            row.split("\t")
            for row in git("diff", "--numstat", "--no-renames", self.base, "HEAD").splitlines()
        ]
        return {name: sum(int(n) for n in (added, gone) if n != "-") for added, gone, name in rows}

    def of(self, *kinds: str) -> list[str]:
        return [name for name in self.lines if kind(name) in kinds]

    def _then(self, name: str) -> str:
        """The file at the beginning. Empty if there was none."""
        there = git("ls-tree", "--name-only", self.base, "--", name)
        return git("show", f"{self.base}:{name}") if there else ""

    def _now(self, name: str) -> str:
        path = ROOT / name
        return path.read_text() if path.exists() else ""

    def rules(self) -> list[str]:
        """The changed files that say how we work."""
        found = [name for name in self.of("rules") if name not in PROMISES or self._promises_changed(name)]
        return found + [name for name in self.of("other") if self._settings_changed(name)]

    def _promises_changed(self, name: str) -> bool:
        """That a promise got its test is no change."""

        def without_open(entry: object) -> object:
            if not isinstance(entry, dict):
                return entry
            return {key: without_open(value) for key, value in entry.items() if key != "open"}

        then, now = (without_open(yaml.safe_load(text)) for text in (self._then(name), self._now(name)))
        return then != now

    def _settings_changed(self, name: str) -> bool:
        """These files list the packages too, which are no rules."""

        def read(text: str) -> object:
            if name.endswith("/pyproject.toml"):
                return tomllib.loads(text).get("tool")
            return json.loads(text or "{}").get("scripts") if name.endswith("/package.json") else None

        return read(self._then(name)) != read(self._now(name))

    def problems(self) -> list[str]:
        return self._size() + self._mixed() + self._risen()

    def _size(self) -> list[str]:
        lines = sum(self.lines[name] for name in self.of("code", "rules", "other"))
        return (
            [f"{lines} changed lines without tests, at most {MOST_LINES}. Split it"]
            if lines > MOST_LINES
            else []
        )

    def _mixed(self) -> list[str]:
        rules = self.rules()
        if not rules or not self.of("code"):
            return []
        return [f"Rules and code change together. Change {', '.join(rules)} in a pull request of its own"]

    def _risen(self) -> list[str]:
        then, now = (json.loads(text or "{}") for text in (self._then(KNOWN), self._now(KNOWN)))
        sums = [(rule, sum(then[rule].values()), sum(now.get(rule, {}).values())) for rule in then]
        return [f"{KNOWN}: {rule} rises from {old} to {new}" for rule, old, new in sums if new > old]

    def tests_came_first(self) -> list[str]:
        """Runs the changed tests on the old code."""
        problems = []
        for part in ("server", "worker", "web"):
            code, tests = (
                [n for n in self.of(kind) if n.startswith(f"{part}/")] for kind in ("code", "test")
            )
            changed = [
                n.removeprefix(f"{part}/") for n in tests if A_TEST.fullmatch(n) and (ROOT / n).exists()
            ]
            if code and changed and self._pass_on_old_code(part, tests, changed):
                problems.append(
                    f"{part}: the changed tests also pass without the change, so they do not test it"
                )
        return problems

    def _pass_on_old_code(self, part: str, tests: list[str], changed: list[str]) -> bool:
        with tempfile.TemporaryDirectory(prefix="wellspace-first-") as folder:
            old = Path(folder) / "old"
            git("worktree", "add", "--detach", str(old), self.base)
            try:
                for name in tests:
                    (old / name).parent.mkdir(parents=True, exist_ok=True)
                    (old / name).write_bytes((ROOT / name).read_bytes()) if (ROOT / name).exists() else None
                return all_pass(part, changed, old)
            finally:
                git("worktree", "remove", "--force", str(old))


def all_pass(part: str, tests: list[str], folder: Path) -> bool:
    """Whether these tests pass in this copy of the repository."""
    environment = {**os.environ, "WELLSPACE_DEBUG": "1", "PYTHONPATH": str(folder / part / "src")}
    environment["WELLSPACE_DB_NAME"] = "wellspace_first"

    def run(*command: str) -> int:
        return subprocess.run(command, cwd=folder / part, env=environment, check=False).returncode

    if part != "web":
        python = str(ROOT / part / ".venv" / "bin" / "python")
        return run(python, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *tests) == 0
    if run("pnpm", "install", "--prefer-offline", "--frozen-lockfile"):
        sys.exit("The packages of the old code could not be installed")
    journeys = [name for name in tests if name.endswith(".spec.ts")]
    units = [name for name in tests if name not in journeys]
    if units and run("pnpm", "exec", "vitest", "run", *units):
        return False
    return not journeys or (
        run("pnpm", "run", "build") == 0 and run("pnpm", "exec", "playwright", "test", *journeys) == 0
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("base", help="the branch it goes to, such as origin/main")
    parser.add_argument("--quick", action="store_true", help="do not run the changed tests on the old code")
    given = parser.parse_args()
    change = Change(given.base)
    if rules := change.rules():
        sys.stdout.write(f"::warning title=This changes the rules::{', '.join(rules)}\n")
    problems = change.problems() + ([] if given.quick else change.tests_came_first())
    sys.stdout.write("".join(f"::error::{problem}\n" for problem in problems))
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
