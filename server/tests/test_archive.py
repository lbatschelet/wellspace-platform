"""A ZIP file that is sent while it is written."""

import io
import os
import zipfile
from collections.abc import Iterator

import pytest

from wellspace.export import archive


@pytest.mark.promise("X4")
def test_what_is_ready_is_sent_before_the_rest_is_read() -> None:
    size, read = 100_000, 0

    def photo() -> Iterator[bytes]:
        nonlocal read
        for _ in range(50):
            read += size
            yield os.urandom(size)

    sent = 0
    for piece in archive.stream([("a.jpg", photo()), ("b.jpg", photo())]):
        sent += len(piece)
        # The compression itself keeps a little back.
        assert read - sent < 2 * size
    assert read == 100 * size


@pytest.mark.promise("X2")
def test_the_pieces_together_are_a_whole_file() -> None:
    files = [("empty.csv", []), ("größe.csv", [b"a,b\r\n", b"1,2\r\n"])]
    content = b"".join(archive.stream(files))
    with zipfile.ZipFile(io.BytesIO(content)) as read:
        assert read.testzip() is None
        assert {name: read.read(name) for name in read.namelist()} == {
            name: b"".join(pieces) for name, pieces in files
        }
        assert {entry.compress_type for entry in read.infolist()} == {zipfile.ZIP_DEFLATED}
