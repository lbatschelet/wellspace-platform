from collections.abc import Iterator
from typing import Annotated, Literal

from pydantic import Field, JsonValue

from wellspace.questiontypes.base import BaseQuestion, Cell, Holds, InvalidAnswerError, Written


class TextQuestion(BaseQuestion):
    """Free text. The app reminds people not to write names."""

    type: Literal["text"]
    rows: Annotated[int, Field(ge=1, le=20)] = 3
    max_length: Annotated[int, Field(ge=1, le=10_000)] = 1000

    def search(self, _word: str) -> Iterator[Written | Holds]:
        yield Written()

    def check(self, value: JsonValue) -> JsonValue:
        text = value.strip().replace("\x00", "") if isinstance(value, str) else ""
        if not text or len(text) > self.max_length:
            raise InvalidAnswerError(f"{self.key}: expected 1 to {self.max_length} characters")
        return text

    def columns(self) -> list[str]:
        return [""]

    def cells(self, value: JsonValue) -> list[Cell]:
        return [str(value)]

    def meaning(self) -> dict[str, object]:
        return {"max_length": self.max_length}
