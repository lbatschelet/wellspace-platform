from abc import ABC, abstractmethod
from collections.abc import Iterator
from typing import Annotated, ClassVar
from uuid import UUID

from pydantic import Field, JsonValue, ValidationError

from wellspace.common.schema import Strict
from wellspace.questiontypes.base import BaseQuestion, Cell, Holds, InvalidAnswerError, Written


class FileAnswer(Strict, ABC):
    """Each type adds a field for the number of its file, named after the kind."""

    words: str | None = None
    # There was a file, but the server could not take it. The other answers count all the same.
    lost: bool = False

    @property
    @abstractmethod
    def number(self) -> UUID | None: ...


AnswerType = type[FileAnswer]


class FileQuestion(BaseQuestion, ABC):
    """A file, words, or both. Nobody has to send a file, so words alone are an answer too."""

    takes: ClassVar[str]
    answer: ClassVar[AnswerType]

    max_length: Annotated[int, Field(ge=1, le=10_000)] = 1000

    def _stored(self, number: UUID | None, words: str | None, *, lost: bool) -> JsonValue:
        return {self.takes: str(number) if number else None, "words": words, "lost": lost}

    def search(self, _word: str) -> Iterator[Written | Holds]:
        yield Written(("words",))

    def files(self, value: JsonValue) -> list[UUID]:
        number = self.answer.model_validate(value).number
        return [number] if number else []

    def for_others(self, value: JsonValue) -> JsonValue:
        words = self.answer.model_validate(value).words
        return self._stored(None, words, lost=False) if words else None

    def check(self, value: JsonValue) -> JsonValue:
        try:
            answer = self.answer.model_validate(value)
        except ValidationError as error:
            raise InvalidAnswerError(f"{self.key}: not an answer to this question") from error
        words = (answer.words or "").strip().replace("\x00", "")
        if not (words or answer.number or answer.lost) or len(words) > self.max_length:
            raise InvalidAnswerError(f"{self.key}: expected a file or 1 to {self.max_length} characters")
        return self._stored(answer.number, words or None, lost=answer.lost and answer.number is None)

    def columns(self) -> list[str]:
        return ["", "words"]

    def cells(self, value: JsonValue) -> list[Cell]:
        answer = self.answer.model_validate(value)
        return [str(answer.number) if answer.number else "lost" if answer.lost else None, answer.words]

    def meaning(self) -> dict[str, object]:
        return {
            self.takes: "the number of the file, or “lost” if it never arrived",
            "max_length": self.max_length,
        }
