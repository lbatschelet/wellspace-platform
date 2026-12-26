"""A process that opens a stranger's file gives up what it does not need: memory, time and the internet."""

import os
import resource
import sys
from typing import Any

__all__ = ["forbid_internet", "limit"]

MEBIBYTE = 2**20


def forbid_internet() -> None:
    """From here on this process opens no connection. The container's own wall comes on top of this."""
    sys.addaudithook(refuse_internet)


def refuse_internet(event: str, _: tuple[Any, ...]) -> None:
    if event.startswith("socket."):
        raise PermissionError("Uploads are opened without internet access")


def limit(memory_mb: int, seconds: int) -> None:
    resource.setrlimit(resource.RLIMIT_AS, (memory_mb * MEBIBYTE, memory_mb * MEBIBYTE))
    resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds))
    os.nice(10)
