from collections.abc import Iterator
from typing import ClassVar, Literal

from pydantic import JsonValue, ValidationError

from wellspace.common.errors import Problem
from wellspace.common.schema import Strict, Text, says
from wellspace.questiontypes.base import Cell, Holds, InvalidAnswerError, OptionQuestion, Written

# A scale has two ends, so it needs at least two steps.
ENDS = 2


class StepsAnswer(Strict):
    # Nothing means “don't know”.
    step: str | None


class StepsQuestion(OptionQuestion):
    """A scale on which every step has a name. The options are the steps, from one end to the other."""

    type: Literal["steps"]
    can_colour_markers: ClassVar[bool] = True
    # The name of “don't know”. It stands apart from the scale. Without it, it is not offered.
    unsure: Text | None = None

    def texts(self) -> Iterator[tuple[str, Text]]:
        yield from super().texts()
        if self.unsure is not None:
            yield "unsure", self.unsure

    def problems(self) -> Iterator[Problem]:
        yield from super().problems()
        if len(self.offered) < ENDS:
            yield Problem("too_few_options", "Offer at least two options.", "options")

    def search(self, word: str) -> Iterator[Written | Holds]:
        yield from (Holds({"step": option.key}) for option in self.options if says(option.label, word))
        if self.unsure is not None and says(self.unsure, word):
            yield Holds({"step": None})

    def check(self, value: JsonValue) -> JsonValue:
        try:
            step = StepsAnswer.model_validate(value).step
        except ValidationError as error:
            raise InvalidAnswerError(f"{self.key}: not a step") from error
        if step is not None:
            self.known([step])
        elif self.unsure is None:
            raise InvalidAnswerError(f"{self.key}: “don't know” is not offered")
        return {"step": step}

    def columns(self) -> list[str]:
        return ["", "number"]

    def cells(self, value: JsonValue) -> list[Cell]:
        step = StepsAnswer.model_validate(value).step
        return ["unsure", None] if step is None else [step, self._numbers()[step]]

    def _numbers(self) -> dict[str, int]:
        """Counts the steps no longer offered too, so that switching one off moves no other."""
        return {option.key: number for number, option in enumerate(self.options, start=1)}

    def meaning(self) -> dict[str, object]:
        return {
            "options": {option.key: option.label for option in self.options},
            "order": "|".join(f"{number}={key}" for key, number in self._numbers().items()),
            **({"unsure": self.unsure} if self.unsure is not None else {}),
        }
