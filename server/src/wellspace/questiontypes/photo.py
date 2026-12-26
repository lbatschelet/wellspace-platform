from collections.abc import Iterator
from typing import Annotated, ClassVar, Literal
from uuid import UUID

from pydantic import Field, JsonValue, ValidationError

from wellspace.common.schema import Strict
from wellspace.questiontypes.base import BaseQuestion, Cell, Holds, InvalidAnswerError, Written


class PhotoAnswer(Strict):
    photo: UUID | None = None
    words: str | None = None
    # A photo was taken, but the server could not take it. The other answers count all the same.
    lost: bool = False


class PhotoQuestion(BaseQuestion):
    """A photo, words, or both. Nobody has to send a photo, so words alone are an answer too."""

    type: Literal["photo"]
    takes: ClassVar[str | None] = "photo"
    max_length: Annotated[int, Field(ge=1, le=10_000)] = 1000

    def search(self, _word: str) -> Iterator[Written | Holds]:
        yield Written(("words",))

    def files(self, value: JsonValue) -> list[UUID]:
        photo = PhotoAnswer.model_validate(value).photo
        return [photo] if photo else []

    def for_others(self, value: JsonValue) -> JsonValue:
        words = PhotoAnswer.model_validate(value).words
        return {"photo": None, "words": words, "lost": False} if words else None

    def check(self, value: JsonValue) -> JsonValue:
        try:
            answer = PhotoAnswer.model_validate(value)
        except ValidationError as error:
            raise InvalidAnswerError(f"{self.key}: not an answer to this question") from error
        words = (answer.words or "").strip().replace("\x00", "")
        if not (words or answer.photo or answer.lost) or len(words) > self.max_length:
            raise InvalidAnswerError(f"{self.key}: expected a photo or 1 to {self.max_length} characters")
        return {
            "photo": str(answer.photo) if answer.photo else None,
            "words": words or None,
            "lost": answer.lost and answer.photo is None,
        }

    def columns(self) -> list[str]:
        return ["", "words"]

    def cells(self, value: JsonValue) -> list[Cell]:
        answer = PhotoAnswer.model_validate(value)
        return [str(answer.photo) if answer.photo else "lost" if answer.lost else None, answer.words]

    def meaning(self) -> dict[str, object]:
        return {
            "photo": "the number of the photo, or “lost” if it never arrived",
            "max_length": self.max_length,
        }
