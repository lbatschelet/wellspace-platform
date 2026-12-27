from collections.abc import Iterator
from typing import Annotated, Literal

from pydantic import Field, JsonValue, ValidationError

from wellspace.common.errors import Problem
from wellspace.common.schema import Strict, says
from wellspace.questiontypes.base import Cell, Holds, InvalidAnswerError, OptionQuestion, Written
from wellspace.questiontypes.mixed import MixedQuestion


class RankingAnswer(Strict):
    # The options from the first place on.
    ranking: list[str]
    order: list[str] | None = None


class RankingQuestion(OptionQuestion, MixedQuestion):
    """Put the first few of a list of options in order."""

    type: Literal["ranking"]
    # How many places there are to give away. Whoever gives one has to give all.
    places: Annotated[int, Field(ge=1, le=10)] = 3

    def problems(self) -> Iterator[Problem]:
        yield from super().problems()
        if len(self.offered) < max(self.places, 2):
            yield Problem(
                "too_few_options", "Offer at least two options, and one for every place.", "options"
            )
        if self.random and any(option.key in self.order_columns() for option in self.options):
            yield Problem("duplicate_option", "This key is taken by the order shown.", "options")

    def search(self, word: str) -> Iterator[Written | Holds]:
        yield from (Holds({"ranking": [option.key]}) for option in self.options if says(option.label, word))

    def _read(self, value: JsonValue) -> RankingAnswer:
        try:
            return RankingAnswer.model_validate(value)
        except ValidationError as error:
            raise InvalidAnswerError(f"{self.key}: not a ranking") from error

    def check(self, value: JsonValue) -> JsonValue:
        answer = self._read(value)
        self.known(answer.ranking)
        if len(answer.ranking) != self.places:
            raise InvalidAnswerError(f"{self.key}: put exactly {self.places} in order")
        self.take_order(answer.order, [option.key for option in self.offered])
        return answer.model_dump()

    def columns(self) -> list[str]:
        """First all in one, then the place of each."""
        return ["", *(option.key for option in self.options), *self.order_columns()]

    def cells(self, value: JsonValue) -> list[Cell]:
        answer = self._read(value)
        place = {key: number for number, key in enumerate(answer.ranking, start=1)}
        places = [place.get(option.key) for option in self.options]
        return ["|".join(answer.ranking), *places, *self.order_cells(answer.order)]

    def meaning(self) -> dict[str, object]:
        options = {option.key: option.label for option in self.options}
        return {"places": self.places, "options": options, "random": self.random}
