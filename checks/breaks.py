"""Breaks every promise on purpose and expects its tests to notice. Needs PostgreSQL and `make setup`.

    make breaks                          everything
    make breaks ONLY="A7 C4"             some promises
    make breaks ONLY="--since main"      only those that the changes since then can reach

A pull request makes every break that it can reach, also through other code: for Python all of the server or
of the worker, for the web apps those whose tests import a changed file, however far away. If it is not clear
what a file reaches, it makes all. The breaks are listed in contracts/breaks.yaml. They are made in copies,
never in the repository itself.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from functools import cache
from pathlib import Path
from queue import SimpleQueue

import yaml

REPOSITORY = Path(__file__).resolve().parents[1]
LIST = "contracts/breaks.yaml"
LONGEST_S = 300
PARTS = ("server", "worker", "web")
WITHOUT_REACH = re.compile(
    r"(docs|deploy|scripts|examples|\.github)/.*|[^/]*\.md|compose.*\.yaml|Caddyfile|Dockerfile|Makefile|LICENSE"
    r"|\.\w+ignore|\.editorconfig|checks/(?!breaks\.py).*|contracts/(README\.md|openapi\.json)"
    r"|contracts/(breaks|harmless|modules|promises)\.yaml|web/tests/journeys/.*"
)
"""No test that names a promise reads these. New breaks count anyway."""
SHARED = re.compile(r"web/packages/viewer/testdata/.*")
"""The worker's tests read these too."""
GRAPH = re.compile(r"web/(apps|packages|tests)/(?!setup\.ts|offline\.ts).*")
"""Files that other files import. The rest of `web` are settings, which reach every test there."""
NOTICED, UNNOTICED = 1, 0
"""What pytest and vitest return when a test failed, and when none did."""
A_TEST_FAILED = re.compile(r"^ *Tests +\d+ failed", re.MULTILINE)
"""vitest returns the same if it could not even start a test, so it also has to say this."""


@dataclass(frozen=True)
class Break:
    promise: str
    what: str
    file: str
    change: str
    to: str

    @property
    def part(self) -> str:
        return self.file.split("/", maxsplit=1)[0]


def entries(text: str) -> list[dict[str, str]]:
    return [
        {"promise": promise, **entry} for promise, listed in yaml.safe_load(text).items() for entry in listed
    ]


def read() -> list[Break]:
    return [Break(**entry) for entry in entries((REPOSITORY / LIST).read_text())]


def git(*words: str) -> str:
    return subprocess.run(["git", *words], cwd=REPOSITORY, check=True, capture_output=True, text=True).stdout


def reached_since(base: str, breaks: list[Break]) -> list[Break]:
    start = git("merge-base", base, "HEAD").strip()
    changed = set(git("diff", "--name-only", "--no-renames", start, "HEAD").splitlines())
    before = entries(git("show", f"{start}:{LIST}"))
    return [broken for broken in breaks if asdict(broken) not in before or reaches(changed, broken, start)]


def reaches(changed: set[str], broken: Break, start: str) -> bool:
    """Whether one of these changes can make a difference to the tests of this break."""
    for name in changed:
        if WITHOUT_REACH.fullmatch(name):
            continue
        part = name.split("/", maxsplit=1)[0]
        if part not in PARTS or SHARED.match(name):
            return True
        if part == broken.part and (part != "web" or not GRAPH.match(name)):
            return True
    return broken.part == "web" and not importing(start).isdisjoint(tests_of(broken, REPOSITORY))


@cache
def importing(start: str) -> set[str]:
    """The tests of the web apps that import what has changed since then, and those that read files."""
    command = ["pnpm", "exec", "vitest", "list", "--changed", start, "--filesOnly", "--json"]
    done = subprocess.run(command, cwd=REPOSITORY / "web", check=True, capture_output=True, text=True)
    web = REPOSITORY / "web"
    found = {str(Path(each["file"]).relative_to(web)) for each in json.loads(done.stdout)}
    return found | {name for name in web_tests(web) if "node:fs" in (web / name).read_text()}


def tests_of(broken: Break, repository: Path) -> list[str]:
    """The files with tests of this promise. The others need not even start."""
    folder = repository / broken.part
    if broken.part == "web":
        files, name = web_tests(folder), f"[{broken.promise}]"
    else:
        files = [str(file.relative_to(folder)) for file in folder.glob("tests/**/test_*.py")]
        name = f'"{broken.promise}"'
    return sorted(file for file in files if name in (folder / file).read_text())


def web_tests(folder: Path) -> list[str]:
    groups = ("tests", "apps/*/src", "packages/*/src")
    return [
        str(file.relative_to(folder)) for group in groups for file in folder.glob(f"{group}/**/*.test.ts*")
    ]


def seen(part: str, code: int, output: str) -> str | None:
    """What is wrong with a run of the tests, or None if one of them failed as it should."""
    if code == NOTICED and (part != "web" or A_TEST_FAILED.search(output)):
        return None
    if code == UNNOTICED:
        return "NOT NOTICED"
    return f"the tests could not run\n{output[-1500:]}"


class Copy:
    """A copy of the repository in which the code may be broken."""

    def __init__(self, folder: Path, number: int) -> None:
        self.folder, self.number = folder, number
        ignored = shutil.ignore_patterns(".git", ".venv", "data", "coverage", "test-results", ".*_cache")
        shutil.copytree(REPOSITORY, folder, symlinks=True, ignore=ignored)
        # Python keeps what it has compiled, or every break would compile all packages again. This mode
        # looks at what the files say and not at their age, so a broken file never counts as the repaired one.
        for part in ("server", "worker"):
            command = [sys.executable, "-m", "compileall", "-q", "-f", "--invalidation-mode", "checked-hash"]
            subprocess.run([*command, folder / part / "src"], check=True)

    def problem(self, broken: Break) -> str | None:
        """Why this break is not noticed, or None if it is."""
        path = self.folder / broken.file
        if not tests_of(broken, self.folder):
            return f"no test in {broken.part} names this promise"
        original = path.read_text()
        if original.count(broken.change) != 1:
            return "outdated: `change` must stand in the file exactly once"
        path.write_text(original.replace(broken.change, broken.to))
        try:
            return self._run(broken)
        finally:
            path.write_text(original)

    def _run(self, broken: Break) -> str | None:
        try:
            done = subprocess.run(
                self._command(broken),
                cwd=self.folder / broken.part,
                env=self._environment(broken.part),
                capture_output=True,
                text=True,
                timeout=LONGEST_S,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return "the tests never ended"
        return seen(broken.part, done.returncode, done.stdout + done.stderr)

    def _command(self, broken: Break) -> list[str]:
        files = tests_of(broken, self.folder)
        if broken.part == "web":
            return ["pnpm", "exec", "vitest", "run", "--testNamePattern", rf"\[{broken.promise}\]", *files]
        python = str(REPOSITORY / broken.part / ".venv" / "bin" / "python")
        options = ["-x", "-q", "-p", "no:cacheprovider", "--promise", broken.promise]
        return [python, "-m", "pytest", *options, *files]

    def _environment(self, part: str) -> dict[str, str]:
        return {
            **os.environ,
            "NO_COLOR": "1",
            "WELLSPACE_DEBUG": "1",
            "WELLSPACE_DB_NAME": f"wellspace_breaks_{self.number}",
            "PYTHONPATH": str(self.folder / part / "src"),
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("promises", nargs="*", help="such as A7")
    parser.add_argument("--since", help="a branch: only the breaks that the changes since then touch")
    chosen = parser.parse_args()
    breaks = [b for b in read() if not chosen.promises or b.promise in chosen.promises]
    if chosen.since:
        breaks = reached_since(chosen.since, breaks)
    with tempfile.TemporaryDirectory(prefix="wellspace-breaks-") as folder:
        problems = _all(breaks, Path(folder), os.cpu_count() or 1)
    sys.stdout.write(f"{len(breaks) - problems} of {len(breaks)} deliberate breaks were noticed.\n")
    sys.exit(bool(problems))


def _all(breaks: list[Break], folder: Path, at_once: int) -> int:
    """How many went unnoticed."""
    if not breaks:
        return 0
    free: SimpleQueue[Copy] = SimpleQueue()
    for number in range(at_once):
        free.put(Copy(folder / str(number), number))

    def attempt(broken: Break) -> bool:
        copy = free.get()
        try:
            problem = copy.problem(broken)
        finally:
            free.put(copy)
        sys.stdout.write(f"{broken.promise:4}{broken.what}: {problem or 'noticed'}\n")
        sys.stdout.flush()
        return problem is not None

    with ThreadPoolExecutor(at_once) as pool:
        return sum(pool.map(attempt, breaks))


if __name__ == "__main__":
    main()
