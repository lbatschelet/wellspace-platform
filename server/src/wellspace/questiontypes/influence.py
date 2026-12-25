from collections.abc import Iterator
from typing import Literal

from pydantic import JsonValue

from wellspace.common.errors import Problem
from wellspace.common.schema import Text
from wellspace.questiontypes.base import Cell, InvalidAnswerError, OptionQuestion, number


class InfluenceQuestion(OptionQuestion):
    """Tick what matters, then rate each ticked option from negative (-1) to positive (1)."""

    type: Literal["influence"]
    low: Text = {}
    high: Text = {}

    def texts(self) -> Iterator[tuple[str, Text]]:
        yield from super().texts()
        yield "low", self.low
        yield "high", self.high

    def problems(self) -> Iterator[Problem]:
        yield from super().problems()
        if not self.offered:
            yield Problem("too_few_options", "Offer at least one option.", "options")

    def check(self, value: JsonValue) -> JsonValue:
        if not isinstance(value, dict) or not value:
            raise InvalidAnswerError(f"{self.key}: rate at least one option")
        self.known(list(value))
        return {o.key: number(value[o.key], -1, 1, self.key) for o in self.options if o.key in value}

    def columns(self) -> list[str]:
        return [option.key for option in self.options]

    def cells(self, value: JsonValue) -> list[Cell]:
        rated = value if isinstance(value, dict) else {}
        return [
            number(rated[option.key], -1, 1, self.key) if option.key in rated else None
            for option in self.options
        ]

    def meaning(self) -> dict[str, object]:
        options = {option.key: option.label for option in self.options}
        return {"min": -1, "max": 1, "low": self.low, "high": self.high, "options": options}
