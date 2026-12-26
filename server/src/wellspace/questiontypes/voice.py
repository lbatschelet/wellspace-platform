from typing import Annotated, ClassVar, Literal
from uuid import UUID

from pydantic import Field

from wellspace.questiontypes.file import AnswerType, FileAnswer, FileQuestion


class VoiceAnswer(FileAnswer):
    voice: UUID | None = None

    @property
    def number(self) -> UUID | None:
        return self.voice


class VoiceQuestion(FileQuestion):
    type: Literal["voice"]
    takes: ClassVar[str] = "voice"
    answer: ClassVar[AnswerType] = VoiceAnswer

    # The app stops by itself then.
    max_seconds: Annotated[int, Field(ge=10, le=300)] = 120

    def meaning(self) -> dict[str, object]:
        return {**super().meaning(), "max_seconds": self.max_seconds}
