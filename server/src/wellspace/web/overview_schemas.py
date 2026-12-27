"""What the studio reads about everything that came in for a survey."""

from __future__ import annotations

from dataclasses import asdict
from datetime import date
from typing import TYPE_CHECKING

from wellspace.common.schema import Strict
from wellspace.web.schemas import ShelvesOut

if TYPE_CHECKING:
    from wellspace.answers.contract import Overview


class NumbersOut(Strict):
    """Visits that began, those of them that sent something, and all that was sent."""

    begun: int
    sent: int
    answers: int


class DayNumbersOut(NumbersOut):
    day: date


class StationNumbersOut(NumbersOut):
    # Empty for visits that began at no station.
    station: str


class OverviewOut(Strict):
    shelves: ShelvesOut
    days: list[DayNumbersOut]
    stations: list[StationNumbersOut]

    @classmethod
    def of(cls, seen: Overview) -> OverviewOut:
        return cls(
            shelves=ShelvesOut(**seen.shelves),
            days=[DayNumbersOut(day=day, **asdict(numbers)) for day, numbers in seen.days.items()],
            stations=[
                StationNumbersOut(station=key, **asdict(numbers)) for key, numbers in seen.stations.items()
            ],
        )
