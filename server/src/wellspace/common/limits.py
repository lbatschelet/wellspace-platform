"""Protection against misuse: how often the same person may do the same thing."""

import hashlib
import hmac
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from django.conf import settings
from django.db import connection
from django.utils import timezone

from wellspace.common.errors import WellspaceError
from wellspace.common.models import Attempts

KEPT = timedelta(days=1)
# A whole class behind one address shares one row, so everybody waits until it is written. This one
# statement does not wait for the disk: after a power cut a few attempts may be forgotten, never an answer.
COUNT = """
INSERT INTO common_attempts (fingerprint, period, count)
SELECT %s, %s, 1 WHERE set_config('synchronous_commit', 'off', true) = 'off'
ON CONFLICT (fingerprint, period) DO UPDATE SET count = common_attempts.count + 1
RETURNING count
"""


class TooManyError(WellspaceError):
    """Too often in a short time."""


@dataclass(frozen=True, slots=True)
class Limit:
    name: str
    count: int
    period: timedelta


def _start(period: timedelta) -> datetime:
    seconds = period.total_seconds()
    return datetime.fromtimestamp(timezone.now().timestamp() // seconds * seconds, UTC)


def _fingerprint(limit: Limit, who: str, start: datetime) -> str:
    # The day is part of it, so the same address cannot be followed from one day to the next.
    message = f"{limit.name}|{start:%Y-%m-%d}|{who}".encode()
    return hmac.new(settings.SECRET_KEY.encode(), message, hashlib.sha256).hexdigest()


def count(limit: Limit, who: str) -> None:
    """Counts one attempt. Raises `TooManyError` once the limit is passed."""
    start = _start(limit.period)
    with connection.cursor() as cursor:
        cursor.execute(COUNT, [_fingerprint(limit, who, start), start])
        [reached] = cursor.fetchone()
    if reached > limit.count:
        raise TooManyError(limit.name)


def forget_old() -> int:
    deleted, _ = Attempts.objects.filter(period__lt=timezone.now() - KEPT).delete()
    return deleted
