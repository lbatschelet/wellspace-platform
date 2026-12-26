"""What every process does that opens the file of a stranger."""

import sys
from collections.abc import Callable
from pathlib import Path

from wellspace_worker.confined import forbid_internet, limit

UNREADABLE = 3
"""How the process ends if the file is at fault, and not we."""


class UnusableError(Exception):
    """The file is at fault."""


def start(rewrite: Callable[[Path, Path], None]) -> None:
    """Reads from the command line what to rewrite, where to put the copy, and how much it may take."""
    _, source, target, memory_mb, seconds = sys.argv
    limit(int(memory_mb), int(seconds))
    forbid_internet()
    try:
        rewrite(Path(source), Path(target))
    except UnusableError as error:
        sys.stderr.write(f"{Path(source).name}: {error}\n")
        sys.exit(UNREADABLE)
