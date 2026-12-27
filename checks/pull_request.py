"""What a pull request has to keep. Run it on a branch, against the branch it goes to:

    make pull-request BASE=origin/main

Each commit:

- At most 400 changed lines, without tests and generated files.
- Rules, limits and contracts change alone, never together with code.
- Tests come first: where code and tests change, at least one of the changed tests fails on the old code.

The pull request as a whole:

- Changes of rules are pointed out.
- The numbers in checks/known.json fall.
- The version on main and the releases that servers run still work on a database that the new migrations have
  changed: after a failed update they run there again.

Of a commit that merges two branches only the lines count that are in neither of them.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Iterator
from contextlib import contextmanager
from functools import cached_property
from pathlib import Path
from typing import Any

import released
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
    r"|contracts/(breaks|harmless)\.yaml",
    "rules": r"(checks|contracts|\.github)/.*|Makefile|.*(CONTRIBUTING|CLAUDE)\.md"
    r"|web/[^/]*(config|knip|jscpd)[^/]*",
    "code": r"(server|worker)/src/.*|web/(apps|packages)/[^/]+/src/.*",
}
PREPARES = "tests/test_lock.py"
"""Any test that needs the database: it runs all migrations first."""
MIGRATION = re.compile(r"server/src/wellspace/\w+/migrations/\d+_\w+\.py")
A_TEST = re.compile(r".*/test_\w+\.py|.*\.(test|spec)\.tsx?")


def kind(name: str) -> str:
    return next((kind for kind, pattern in KINDS.items() if re.fullmatch(pattern, name)), "other")


def git(*words: str) -> str:
    return subprocess.run(["git", *words], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def exists(version: str, name: str) -> bool:
    return bool(git("ls-tree", "--name-only", version, "--", name))


def content(version: str, name: str) -> str:
    """The file in this version. Empty if there is none."""
    return git("show", f"{version}:{name}") if exists(version, name) else ""


def commits(base: str) -> "list[Change]":
    """Every commit of the branch, the oldest first."""
    return [Change(f"{name}^", name) for name in git("rev-list", "--reverse", f"{base}..HEAD").split()]


class Change:
    """Everything between two versions."""

    def __init__(self, base: str, end: str = "HEAD") -> None:
        self.base = git("merge-base", base, end).strip()
        self.end = end
        self.title = git("log", "-1", "--format=%h %s", end).strip()
        self.merges = len(git("log", "-1", "--format=%P", end).split()) > 1

    @cached_property
    def lines(self) -> dict[str, int]:
        """How many lines of each file changed."""
        rows = [row.split("\t") for row in git(*self._compared(), "--numstat", "--no-renames").splitlines()]
        return {name: sum(int(n) for n in (added, gone) if n != "-") for added, gone, name in rows}

    def _compared(self) -> list[str]:
        if self.merges:
            return ["show", "--format=", "--remerge-diff", self.end]
        return ["diff", self.base, self.end]

    def of(self, *kinds: str) -> list[str]:
        return [name for name in self.lines if kind(name) in kinds]

    def _then(self, name: str) -> str:
        return content(self.base, name)

    def _now(self, name: str) -> str:
        return content(self.end, name)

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
        if name.endswith("/pyproject.toml"):
            then, now = (tomllib.loads(text).get("tool", {}) for text in (self._then(name), self._now(name)))
            added = _exceptions(now) - _exceptions(then)
            return bool(added) or then != now
        if not name.endswith("/package.json"):
            return False
        then, now = (json.loads(text or "{}").get("scripts") for text in (self._then(name), self._now(name)))
        return bool(then != now)

    def problems(self) -> list[str]:
        """What is wrong with it as one commit."""
        return self._size() + self._mixed()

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
        return [f"Rules and code change together. Change {', '.join(rules)} in a commit of its own"]

    def risen(self) -> list[str]:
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
                n.removeprefix(f"{part}/") for n in tests if A_TEST.fullmatch(n) and exists(self.end, n)
            ]
            if code and changed and self._pass_on_old_code(part, tests, changed):
                problems.append(
                    f"{part}: the changed tests also pass without the change, so they do not test it"
                )
        return problems

    def _pass_on_old_code(self, part: str, tests: list[str], changed: list[str]) -> bool:
        with old_code(self.base) as old:
            there = [name for name in tests if exists(self.end, name)]
            git("-C", str(old), "checkout", git("rev-parse", self.end).strip(), "--", *there)
            return all_pass(part, changed, old)

    def can_go_back(self) -> list[str]:
        """Runs the server's old tests with the old code, on a database with the new migrations."""
        if not any(MIGRATION.fullmatch(name) for name in self.lines):
            return []
        versions = {self.base: "The version before"}
        for tag in released.tags(ROOT):
            versions.setdefault(git("rev-parse", f"{tag}^{{commit}}").strip(), tag)
        problems = []
        advice = "Only add now, as `null` or with a `db_default`, and remove once no release uses it any more"
        for version, name in versions.items():
            # Anew for each, because old tests may have emptied tables.
            if not all_pass("server", ["--create-db", "--reuse-db", PREPARES], ROOT):
                return ["The new migrations do not run"]
            with old_code(version) as old:
                add_packages(old / "server")
                if not all_pass("server", ["--reuse-db", "-p", "later_tables"], old):
                    problems.append(f"{name} does not work with the new migrations. {advice}")
        return problems


@contextmanager
def old_code(version: str) -> Iterator[Path]:
    """A copy of the repository as it was then."""
    with tempfile.TemporaryDirectory(prefix="wellspace-old-") as folder:
        old = Path(folder) / "old"
        git("worktree", "add", "--detach", str(old), version)
        try:
            yield old
        finally:
            git("worktree", "remove", "--force", str(old))


def add_packages(folder: Path) -> None:
    """Those that this version runs with. A release may be older than the packages of today."""
    subprocess.run(["uv", "sync", "--quiet", "--locked"], cwd=folder, check=True)


def _exceptions(tools: dict[str, Any]) -> set[tuple[str, str]]:
    """Takes the exceptions of import-linter out of the settings. That one goes is no change of a rule."""
    contracts = tools.get("importlinter", {}).get("contracts", [])
    return {
        (contract["id"], entry) for contract in contracts for entry in contract.pop("ignored_imports", [])
    }


def all_pass(part: str, tests: list[str], folder: Path) -> bool:
    """Whether these tests pass in this copy of the repository."""
    environment = {
        **os.environ,
        "WELLSPACE_DEBUG": "1",
        "PYTHONPATH": f"{folder / part / 'src'}:{ROOT / 'checks'}",
    }
    environment["WELLSPACE_DB_NAME"] = "wellspace_first"

    def run(*command: str) -> int:
        return subprocess.run(command, cwd=folder / part, env=environment, check=False).returncode

    if part != "web":
        own, ours = (root / part / ".venv" / "bin" / "python" for root in (folder, ROOT))
        python = str(own if own.exists() else ours)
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
    parser.add_argument("--quick", action="store_true", help="do not run anything on the old code")
    given = parser.parse_args()
    whole = Change(given.base)
    if rules := whole.rules():
        sys.stdout.write(f"::warning title=This changes the rules::{', '.join(rules)}\n")
    problems = whole.risen() + ([] if given.quick else whole.can_go_back())
    for commit in commits(given.base):
        found = commit.problems() + ([] if given.quick else commit.tests_came_first())
        problems += [f"{commit.title}: {problem}" for problem in found]
    sys.stdout.write("".join(f"::error::{problem}\n" for problem in problems))
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
