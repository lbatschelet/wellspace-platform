from abc import ABC, abstractmethod
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Annotated, ClassVar
from uuid import UUID

from pydantic import Field, JsonValue

from wellspace.common.errors import Problem
from wellspace.common.geometry import Position
from wellspace.common.schema import Key, Strict, Text

Cell = str | int | float | None


class InvalidAnswerError(ValueError):
    """The answer does not fit the question. The message is for developers; the apps prevent this."""


@dataclass(frozen=True, slots=True)
class Written:
    """Search the participant's own words at this place in the answer. No place: the answer is the text."""

    path: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Holds:
    """Find the answers that contain this part."""

    part: JsonValue


class Option(Strict):
    key: Key
    label: Text = {}
    # Kept for old answers, no longer offered.
    retired: bool = False


class BaseQuestion(Strict, ABC):
    """What all question types have in common, and what each has to provide."""

    # It shows an answer before anybody gave one, so whether it was touched is recorded.
    can_stay_untouched: ClassVar[bool] = False
    # Its answer is a place on a scale, from which markers can take their colour.
    can_colour_markers: ClassVar[bool] = False
    # Participants can add a file of this kind. It is sent before the answer, which only names its number.
    takes: ClassVar[str | None] = None

    key: Key
    label: Text = {}
    help: Text = {}
    # Asked once per visit. The survey app sends the answer again with every further spot.
    about_person: bool = False
    # Kept for old answers, no longer usable in questionnaires.
    retired: bool = False

    def texts(self) -> Iterator[tuple[str, Text]]:
        """Every text participants must be able to read, with its place in the question."""
        yield "label", self.label

    def problems(self) -> Iterator[Problem]:
        """What has to be fixed before publishing, apart from missing texts."""
        # A file belongs to one answer, so it cannot be sent again with the next spot.
        if self.about_person and self.takes:
            yield Problem("file_about_person", "Ask for files at every spot.", "about_person")

    def search(self, _word: str) -> Iterator[Written | Holds]:
        """Where a word may be found in the answers to this question. Numbers are not searched."""
        yield from ()

    def pictures(self) -> list[UUID]:
        """The numbers of the pictures that the question shows."""
        return []

    def files(self, _value: JsonValue) -> list[UUID]:
        """The numbers of the files that a stored answer names."""
        return []

    def spots(self, _value: JsonValue) -> list[Position]:
        """The spots that a stored answer points at. They must lie in the area of the survey."""
        return []

    def for_others(self, value: JsonValue) -> JsonValue:
        """What other participants may see of a stored answer. Nothing hides it."""
        return value

    @abstractmethod
    def check(self, value: JsonValue) -> JsonValue:
        """The answer in the form it is stored. Raises `InvalidAnswerError`."""

    def complete(self, _value: JsonValue) -> bool:
        """Whether a stored answer leaves nothing out. A required question takes no less."""
        return True

    @abstractmethod
    def columns(self) -> list[str]:
        """Endings of this question's columns in the download. The first is usually empty."""

    @abstractmethod
    def cells(self, value: JsonValue) -> list[Cell]:
        """One cell for each column."""

    @abstractmethod
    def meaning(self) -> dict[str, object]:
        """What the codebook says about the possible answers."""


class NamedEndsQuestion(BaseQuestion):
    """Shared by types that rate between two ends, each with a name."""

    low: Text = {}
    high: Text = {}

    def texts(self) -> Iterator[tuple[str, Text]]:
        yield from super().texts()
        yield "low", self.low
        yield "high", self.high


class OptionQuestion(BaseQuestion):
    """Shared by types that offer a list of options."""

    options: Annotated[Sequence[Option], Field(max_length=100)] = []

    @property
    def offered(self) -> list[Option]:
        return [option for option in self.options if not option.retired]

    def texts(self) -> Iterator[tuple[str, Text]]:
        yield from super().texts()
        for option in self.offered:
            yield f"options.{option.key}", option.label

    def problems(self) -> Iterator[Problem]:
        keys = [option.key for option in self.options]
        if len(keys) != len(set(keys)):
            yield Problem("duplicate_option", "Two options have the same key.", "options")

    def known(self, keys: list[str]) -> None:
        offered = {option.key for option in self.offered}
        if len(set(keys)) != len(keys) or not set(keys) <= offered:
            raise InvalidAnswerError(f"{self.key}: unknown or repeated option")


def number(value: JsonValue, low: float, high: float, key: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float) or not low <= value <= high:
        raise InvalidAnswerError(f"{key}: expected a number from {low} to {high}")
    return round(float(value), 6)
