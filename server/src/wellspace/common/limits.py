"""Protection against misuse: how often the same person may do the same thing."""

import hashlib
import hmac
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from django.conf import settings
from django.db.models import F
from django.utils import timezone

from wellspace.common.errors import WellspaceError
from wellspace.common.models import Attempts

KEPT = timedelta(days=1)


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
    row, created = Attempts.objects.get_or_create(fingerprint=_fingerprint(limit, who, start), period=start)
    if created:
        return
    Attempts.objects.filter(pk=row.pk).update(count=F("count") + 1)
    if row.count + 1 > limit.count:
        raise TooManyError(limit.name)


def forget_old() -> int:
    deleted, _ = Attempts.objects.filter(period__lt=timezone.now() - KEPT).delete()
    return deleted
