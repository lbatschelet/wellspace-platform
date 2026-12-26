"""Runs at the same time never share a database, and leave it to the next one when they end."""

import subprocess
import sys
from pathlib import Path

PLUGINS = Path(__file__).resolve().parents[1] / "plugins"
TAKE = """
import sys
from pathlib import Path
from own_database import free_number
print(free_number(Path(sys.argv[1])), flush=True)
sys.stdin.read()
"""


def take(folder: Path) -> tuple[subprocess.Popen[str], int]:
    process = subprocess.Popen(
        [sys.executable, "-c", TAKE, str(folder)],
        env={"PYTHONPATH": str(PLUGINS)},
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    assert process.stdout
    return process, int(process.stdout.readline())


def test_each_run_has_its_own_number_until_it_ends(tmp_path: Path) -> None:
    (first, one), (second, two) = take(tmp_path), take(tmp_path)
    assert (one, two) == (0, 1)
    first.kill()
    first.communicate()
    third, again = take(tmp_path)
    assert again == 0
    for process in (second, third):
        process.communicate()
