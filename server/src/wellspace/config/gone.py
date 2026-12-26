"""What people deleted, as a list for backups. It holds random numbers and dates, nothing else.

A backup knows nothing of what was deleted after it was made. The list of a newer one does.

    submission 0b6f…
    project 91c2… 2027-06-01T10:00:00+00:00
"""

from collections.abc import Iterable, Iterator
from datetime import datetime
from uuid import UUID

from django.db import transaction

from wellspace.answers import contract as answers
from wellspace.projects import contract as projects


def written() -> Iterator[str]:
    yield from (f"submission {number}" for number in answers.withdrawn())
    yield from (f"project {number} {at.isoformat()}" for number, at in projects.all_deleted().items())


@transaction.atomic
def delete_again(lines: Iterable[str]) -> None:
    """All of the list or nothing: a line that cannot be read stops it."""
    submissions: set[UUID] = set()
    gone: dict[UUID, datetime] = {}
    for line in lines:
        match line.split():
            case ["submission", number]:
                submissions.add(UUID(number))
            case ["project", number, at]:
                gone[UUID(number)] = datetime.fromisoformat(at)
            case _:
                raise ValueError(f"Not a line of this list: {line!r}")
    answers.withdraw_again(submissions)
    projects.delete_again(gone)
