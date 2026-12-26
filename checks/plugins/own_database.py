"""For pytest: runs at the same time each get a database of their own.

mutmut tries several faults at once. In one database they would wait for each other's rows, and a test could
fail because of what another run has just written. That would look as if it had noticed the fault.
"""

import fcntl
import tempfile
from itertools import count
from pathlib import Path
from typing import IO

from django.db import connections

held: list[IO[str]] = []
"""Open files. The computer frees their numbers when this process ends, however it ends."""


def free_number(folder: Path) -> int:
    for number in count():
        file = (folder / f"wellspace-database-{number}").open("w")
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            file.close()
            continue
        held.append(file)
        return number
    raise AssertionError


def pytest_sessionstart() -> None:
    number = free_number(Path(tempfile.gettempdir()))
    connections["default"].settings_dict["TEST"]["NAME"] = f"wellspace_faults_{number}"
