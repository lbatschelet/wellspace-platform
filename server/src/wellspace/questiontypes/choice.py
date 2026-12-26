from collections.abc import Iterator
from typing import Annotated, Literal

from pydantic import Field, JsonValue, ValidationError

from wellspace.common.errors import Problem
from wellspace.common.schema import Strict, Text, says
from wellspace.questiontypes.base import Cell, Holds, InvalidAnswerError, OptionQuestion, Written


class Other(Strict):
    """An extra option with a text field that must be filled in when chosen."""

    label: Text = {}
    max_length: Annotated[int, Field(ge=1, le=2000)] = 500


class ChoiceAnswer(Strict):
    options: list[str] = []
    other: str | None = None


class ChoiceQuestion(OptionQuestion):
    """One or several of a list of options."""

    type: Literal["choice"]
    multiple: bool = False
    other: Other | None = None

    def texts(self) -> Iterator[tuple[str, Text]]:
        yield from super().texts()
        if self.other:
            yield "other", self.other.label

    def problems(self) -> Iterator[Problem]:
        yield from super().problems()
        if len(self.offered) + bool(self.other) < 2:  # noqa: PLR2004 - a choice needs two
            yield Problem("too_few_options", "Offer at least two options.", "options")

    def search(self, word: str) -> Iterator[Written | Holds]:
        """People search for the words they see, not for the keys that are stored."""
        yield from (Holds({"options": [option.key]}) for option in self.options if says(option.label, word))
        if self.other:
            yield Written(("other",))

    def _read(self, value: JsonValue) -> ChoiceAnswer:
        try:
            return ChoiceAnswer.model_validate(value)
        except ValidationError as error:
            raise InvalidAnswerError(f"{self.key}: not a choice") from error

    def check(self, value: JsonValue) -> JsonValue:
        answer = self._read(value)
        self.known(answer.options)
        other = self._other(answer.other)
        chosen = len(answer.options) + (other is not None)
        if chosen == 0 or (chosen > 1 and not self.multiple):
            raise InvalidAnswerError(f"{self.key}: choose {'at least' if self.multiple else 'exactly'} one")
        ordered: list[JsonValue] = [o.key for o in self.options if o.key in answer.options]
        return {"options": ordered, "other": other}

    def _other(self, text: str | None) -> str | None:
        if text is None:
            return None
        text = text.strip()
        if self.other is None or not text or len(text) > self.other.max_length:
            raise InvalidAnswerError(f"{self.key}: “Other” is not offered, empty or too long")
        return text

    def columns(self) -> list[str]:
        return ["", *(["other"] if self.other else [])]

    def cells(self, value: JsonValue) -> list[Cell]:
        answer = self._read(value)
        chosen = [*answer.options, *(["other"] if answer.other is not None else [])]
        return ["|".join(chosen), *([answer.other] if self.other else [])]

    def meaning(self) -> dict[str, object]:
        return {
            "multiple": self.multiple,
            "options": {option.key: option.label for option in self.options},
            **({"other": self.other.label} if self.other else {}),
        }
