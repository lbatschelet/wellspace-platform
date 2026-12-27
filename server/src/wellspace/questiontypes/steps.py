from collections.abc import Iterator
from typing import ClassVar, Literal

from pydantic import JsonValue, ValidationError

from wellspace.common.schema import Strict
from wellspace.questiontypes.base import Cell, Holds, InvalidAnswerError, Written
from wellspace.questiontypes.scale import ScaleQuestion


class StepsAnswer(Strict):
    # Nothing means “don't know”.
    step: str | None


class StepsQuestion(ScaleQuestion):
    """A scale on which every step has a name. The options are the steps, from one end to the other."""

    type: Literal["steps"]
    can_colour_markers: ClassVar[bool] = True

    def search(self, word: str) -> Iterator[Written | Holds]:
        yield from (Holds({"step": step}) for step in self.called(word))

    def check(self, value: JsonValue) -> JsonValue:
        try:
            step = StepsAnswer.model_validate(value).step
        except ValidationError as error:
            raise InvalidAnswerError(f"{self.key}: not a step") from error
        self.take(step)
        return {"step": step}

    def columns(self) -> list[str]:
        return ["", "number"]

    def cells(self, value: JsonValue) -> list[Cell]:
        return self.step_cells(StepsAnswer.model_validate(value).step)
