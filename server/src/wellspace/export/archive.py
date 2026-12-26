"""A ZIP file that is sent while it is written, so that its size does not matter to the server's memory."""

import io
import zipfile
from collections.abc import Buffer, Iterable, Iterator

Part = tuple[str, Iterable[bytes]]
"""The name of a file in it, and its content in pieces."""


class _Outbox(io.RawIOBase):
    """Where the ZIP file is written to. It holds only what has not been sent yet."""

    def __init__(self) -> None:
        super().__init__()
        self._waiting: list[bytes] = []

    def write(self, data: Buffer, /) -> int:
        self._waiting.append(bytes(data))
        return len(self._waiting[-1])

    def take(self) -> bytes:
        sent = b"".join(self._waiting)
        self._waiting.clear()
        return sent


def stream(files: Iterable[Part]) -> Iterator[bytes]:
    """The bytes of a ZIP file with these files."""
    outbox = _Outbox()
    with zipfile.ZipFile(outbox, "w") as archive:
        for name, pieces in files:
            # Without a time it says 1980. That keeps equal data equal.
            entry = zipfile.ZipInfo(name)
            entry.compress_type = zipfile.ZIP_DEFLATED
            with archive.open(entry, "w") as file:
                for piece in pieces:
                    file.write(piece)
                    yield outbox.take()
    yield outbox.take()
