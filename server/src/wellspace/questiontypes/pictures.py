from collections.abc import Iterator
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, JsonValue, ValidationError

from wellspace.common.errors import Problem
from wellspace.common.schema import Strict, says
from wellspace.questiontypes.base import Cell, Holds, InvalidAnswerError, Option, OptionQuestion, Written
from wellspace.questiontypes.mixed import MixedQuestion

# On a phone, more could not be compared at a glance.
_FEWEST, _MOST = 2, 4


class PictureOption(Option):
    """Its label says what the picture shows, for people who cannot see it."""

    picture: UUID


class PicturesAnswer(Strict):
    option: str
    order: list[str] | None = None


class PicturesQuestion(OptionQuestion, MixedQuestion):
    """Choose one of a few pictures."""

    type: Literal["pictures"]
    options: Annotated[list[PictureOption], Field(max_length=100)] = []
    # Whether everybody reads what the pictures show. It can lead people to an answer.
    captions: bool = False

    def problems(self) -> Iterator[Problem]:
        yield from super().problems()
        if len(self.offered) < _FEWEST:
            yield Problem("too_few_options", "Offer at least two options.", "options")
        if len(self.offered) > _MOST:
            yield Problem("too_many_pictures", f"Offer at most {_MOST} pictures.", "options")

    def pictures(self) -> list[UUID]:
        return [option.picture for option in self.options]

    def search(self, word: str) -> Iterator[Written | Holds]:
        yield from (Holds({"option": option.key}) for option in self.options if says(option.label, word))

    def _read(self, value: JsonValue) -> PicturesAnswer:
        try:
            return PicturesAnswer.model_validate(value)
        except ValidationError as error:
            raise InvalidAnswerError(f"{self.key}: not the choice of a picture") from error

    def check(self, value: JsonValue) -> JsonValue:
        answer = self._read(value)
        self.known([answer.option])
        self.take_order(answer.order, [option.key for option in self.offered])
        return answer.model_dump()

    def columns(self) -> list[str]:
        return ["", *self.order_columns()]

    def cells(self, value: JsonValue) -> list[Cell]:
        answer = self._read(value)
        return [answer.option, *self.order_cells(answer.order)]

    def meaning(self) -> dict[str, object]:
        return {
            "options": {option.key: option.label for option in self.options},
            "pictures": {option.key: str(option.picture) for option in self.options},
            "captions": self.captions,
            "random": self.random,
        }
