"""Adds a question type that Wellspace does not have, before anything else is loaded.

It does what the package documentation of `questiontypes` asks for: one class, and a line in the registry.
"""

from collections.abc import Iterator
from typing import Annotated, Any, ClassVar, Literal, get_args

from pydantic import Field, JsonValue

from wellspace.questiontypes import registry
from wellspace.questiontypes.base import BaseQuestion, Cell, InvalidAnswerError, Written


class StarsQuestion(BaseQuestion):
    """One to five stars, and a word about them."""

    type: Literal["stars"]
    can_stay_untouched: ClassVar[bool] = True
    can_colour_markers: ClassVar[bool] = True

    def search(self, _word: str) -> Iterator[Written]:
        yield Written(("word",))

    def check(self, value: JsonValue) -> JsonValue:
        match value:
            case {"stars": 1 | 2 | 3 | 4 | 5 as stars, "word": str(word)}:
                return {"stars": stars, "word": word}
        raise InvalidAnswerError(f"{self.key}: expected stars and a word")

    def columns(self) -> list[str]:
        return ["", "word"]

    def cells(self, value: Any) -> list[Cell]:
        return [value["stars"], value["word"]]

    def meaning(self) -> dict[str, object]:
        return {"min": 1, "max": 5}


known: Any = registry.Question
vars(registry)["Question"] = Annotated[get_args(known)[0] | StarsQuestion, Field(discriminator="type")]
