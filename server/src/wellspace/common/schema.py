"""Building blocks for data that crosses a border."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints


class Strict(BaseModel):
    """Refuses unknown fields and never changes after it was checked."""

    model_config = ConfigDict(extra="forbid", frozen=True)


Key = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")]
Language = Annotated[str, StringConstraints(pattern=r"^[a-z]{2,3}(-[A-Z]{2})?$")]
ShortText = Annotated[str, StringConstraints(max_length=500)]
LongText = Annotated[str, StringConstraints(max_length=20_000)]

# A text in several languages.
Text = dict[Language, ShortText]
RichText = dict[Language, LongText]


def says(text: Text, word: str) -> bool:
    """Whether the word appears in any language."""
    return any(word.casefold() in translation.casefold() for translation in text.values())
