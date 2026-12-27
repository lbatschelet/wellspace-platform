"""What the types share that ask on a scale whose steps have names."""

from abc import ABC
from collections.abc import Iterator

from wellspace.common.errors import Problem
from wellspace.common.schema import Text, says
from wellspace.questiontypes.base import Cell, InvalidAnswerError, OptionQuestion

# A scale has two ends, so it needs at least two steps.
ENDS = 2


class ScaleQuestion(OptionQuestion, ABC):
    """The options are the steps, from one end to the other. No step means “don't know”."""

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

    def called(self, word: str) -> Iterator[str | None]:
        """The steps with this word in their name."""
        yield from (option.key for option in self.options if says(option.label, word))
        if self.unsure is not None and says(self.unsure, word):
            yield None

    def take(self, step: str | None) -> None:
        """Refuses what the scale does not offer."""
        if step is not None:
            self.known([step])
        elif self.unsure is None:
            raise InvalidAnswerError(f"{self.key}: “don't know” is not offered")

    def step_cells(self, step: str | None) -> list[Cell]:
        """The step and its number."""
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
