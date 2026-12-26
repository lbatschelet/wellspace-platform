from typing import ClassVar, Literal
from uuid import UUID

from wellspace.questiontypes.file import AnswerType, FileAnswer, FileQuestion


class PhotoAnswer(FileAnswer):
    photo: UUID | None = None

    @property
    def number(self) -> UUID | None:
        return self.photo


class PhotoQuestion(FileQuestion):
    type: Literal["photo"]
    takes: ClassVar[str] = "photo"
    answer: ClassVar[AnswerType] = PhotoAnswer
