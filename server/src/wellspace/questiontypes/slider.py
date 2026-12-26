from collections.abc import Iterator
from typing import Annotated, ClassVar, Literal

from pydantic import Field, JsonValue

from wellspace.common.errors import Problem
from wellspace.questiontypes.base import Cell, NamedEndsQuestion, number


class SliderQuestion(NamedEndsQuestion):
    """A line between two ends. Starts in the middle; whether it was touched is recorded."""

    type: Literal["slider"]
    can_stay_untouched: ClassVar[bool] = True
    can_colour_markers: ClassVar[bool] = True
    min: float = 0
    max: float = 100
    step: Annotated[float, Field(gt=0)] = 1

    def problems(self) -> Iterator[Problem]:
        if self.min >= self.max:
            yield Problem("empty_range", "The lowest value must be below the highest.", "max")
        elif self.step > self.max - self.min:
            yield Problem("step_too_large", "The step is larger than the whole scale.", "step")

    def check(self, value: JsonValue) -> JsonValue:
        return number(value, self.min, self.max, self.key)

    def columns(self) -> list[str]:
        return [""]

    def cells(self, value: JsonValue) -> list[Cell]:
        return [number(value, self.min, self.max, self.key)]

    def meaning(self) -> dict[str, object]:
        return {"min": self.min, "max": self.max, "step": self.step, "low": self.low, "high": self.high}
