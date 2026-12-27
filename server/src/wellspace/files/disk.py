"""Where files of participants and pictures of projects lie.

exchange/incoming/<id>.<kind>     as they came, never in a backup
exchange/cleaned/<id>.jpg         what the helper made of it, or .m4a for a recording,
                                  or .webp for a picture of a project
exchange/cleaned/<id>.unreadable  instead, if there was no way to
files/<id>.jpg                    what is kept, or .m4a, or .webp
"""

from __future__ import annotations

import hashlib
import os
import shutil
import stat
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

from django.conf import settings

if TYPE_CHECKING:
    from collections.abc import Iterator

    from django.core.files.uploadedfile import UploadedFile

COPIES = {"photo": ".jpg", "voice": ".m4a", "picture": ".webp"}
"""How the clean copy of each kind ends."""


def incoming() -> Path:
    return Path(settings.DATA, "exchange", "incoming")


def cleaned() -> Path:
    return Path(settings.DATA, "exchange", "cleaned")


def kept(number: UUID, kind: str) -> Path:
    return Path(settings.DATA, "files", f"{number}{COPIES[kind]}")


def arrived(number: UUID, kind: str) -> Path:
    return incoming() / f"{number}.{kind}"


def keep(number: UUID, kind: str, upload: UploadedFile[bytes]) -> None:
    """Under its name only once it is whole."""
    target = arrived(number, kind)
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    with partial.open("wb") as file:
        for chunk in upload.chunks():
            file.write(chunk)
    partial.replace(target)


def results() -> Iterator[Path]:
    yield from (path for path in cleaned().glob("*") if path.suffix != ".part")


def is_plain(result: Path, largest: int) -> bool:
    """The helper opens files of strangers. If one ever got hold of it, a link could lead anywhere."""
    found = result.lstat()
    return stat.S_ISREG(found.st_mode) and found.st_size <= largest


def _no_link(path: str, flags: int) -> int:
    """Fails for a link, also one that was put there after the check."""
    return os.open(path, flags | os.O_NOFOLLOW)


def take_over(result: Path, target: Path) -> int:
    """Copies what the helper made. A copy, because the folders are separate disks. Says how large it is."""
    target.parent.mkdir(exist_ok=True)
    partial = target.with_suffix(".part")
    with open(result, "rb", opener=_no_link) as copy, partial.open("wb") as file:
        shutil.copyfileobj(copy, file)
    partial.replace(target)
    return target.stat().st_size


def fingerprint(upload: UploadedFile[bytes]) -> str:
    digest = hashlib.sha256()
    for chunk in upload.chunks():
        digest.update(chunk)
    return digest.hexdigest()


def clear_exchange(number: UUID) -> None:
    """Whatever kind it is: if the helper was ever tricked, it could have left a copy of another."""
    for kind in COPIES:
        arrived(number, kind).unlink(missing_ok=True)
    for ending in (*COPIES.values(), ".unreadable"):
        (cleaned() / f"{number}{ending}").unlink(missing_ok=True)


def delete(number: UUID) -> None:
    clear_exchange(number)
    for kind in COPIES:
        kept(number, kind).unlink(missing_ok=True)


def older_than(seconds: float) -> Iterator[Path]:
    """Everything that came before this time, also what was never finished."""
    for folder in (incoming(), cleaned(), Path(settings.DATA, "files")):
        yield from (path for path in folder.glob("*") if path.lstat().st_mtime < seconds)


def waiting() -> int:
    """Bytes of all projects. The database would count only the one that is open."""
    return sum(path.stat().st_size for path in incoming().glob("*"))


def free() -> int:
    Path(settings.DATA).mkdir(parents=True, exist_ok=True)
    return shutil.disk_usage(settings.DATA).free
