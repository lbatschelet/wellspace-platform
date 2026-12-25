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


def in_language(text: dict[str, str], language: str, default: str) -> str:
    """The text in `language`, or in the default language where the translation is missing."""
    return text.get(language, "").strip() or text.get(default, "").strip()
