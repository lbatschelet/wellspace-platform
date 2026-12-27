"""The survey as one document. See docs/decisions/0003-survey-is-one-document.md."""

from typing import Annotated, Any, Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from wellspace.common.geometry import Height, Position, View
from wellspace.common.schema import Key, Language, RichText, ShortText, Strict, Text
from wellspace.questiontypes.contract import Question

# The colour scales of web/packages/design/src/scales.ts, low end first.
Palette = Literal[
    "default", "brownTeal", "purpleGreen", "orangePurple", "pinkGreen", "warmCool", "redYellowBlue"
]


class FixedSlot(Strict):
    kind: Literal["fixed"]
    question: Key
    required: bool = False

    def choices(self) -> list[str]:
        return [self.question]

    def drawn(self) -> int:
        return 1


class PoolSlot(Strict):
    """Some of these questions, drawn at random for each visit."""

    kind: Literal["pool"]
    questions: Annotated[list[Key], Field(max_length=100)] = []
    draw: Annotated[int, Field(ge=1, le=100)] = 1
    required: bool = False

    def choices(self) -> list[str]:
        return self.questions

    def drawn(self) -> int:
        return self.draw


# Each kind says which questions it may show, and how many of them a visit gets.
Slot = Annotated[FixedSlot | PoolSlot, Field(discriminator="kind")]


class Questionnaire(Strict):
    key: Key
    # For the owner only, participants never see it.
    name: ShortText = ""
    slots: Annotated[list[Slot], Field(max_length=100)] = []
    retired: bool = False

    @model_validator(mode="before")
    @classmethod
    def _forget_the_display(cls, given: Any) -> Any:
        """Questions once could stand on one page. Published versions still say so, and they never change."""
        if isinstance(given, dict):
            return {key: value for key, value in given.items() if key != "display"}
        return given

    def questions(self) -> list[str]:
        return [key for slot in self.slots for key in slot.choices()]


class Station(Strict):
    """A spot with its own link and QR code."""

    key: Key
    name: Text = {}
    position: Position | None = None
    view: View | None = None
    # None: the survey's default questionnaire.
    questionnaire: Key | None = None
    retired: bool = False


class Logo(Strict):
    """Of whoever is behind the survey, such as a university or a city."""

    picture: UUID
    # In words, for people who cannot see it.
    name: Text = {}


class Floor(Strict):
    """One storey of a building. Participants see the place cut open at its highest point."""

    key: Key
    name: Text = {}
    # In LN02, metres above sea level: where people stand, and just below the ceiling.
    lowest: Height
    highest: Height


class OthersAnswers(Strict):
    """What participants see of each other. Off by default: seeing others first can influence an answer."""

    shown: bool = False
    questions: list[Key] = []
    # Whether the owner looks at an answer before others can see it.
    approval: bool = True


class SurveyDocument(Strict):
    format: Literal[1] = 1
    title: Text = {}
    languages: Annotated[list[Language], Field(min_length=1, max_length=30)] = ["de"]
    default_language: Language = "de"
    info: RichText = {}
    # Below the information.
    logos: Annotated[list[Logo], Field(max_length=12)] = []
    # Empty: participants are not asked for consent.
    consent: RichText = {}
    place: UUID | None = None
    questions: Annotated[list[Question], Field(max_length=300)] = []
    questionnaires: Annotated[list[Questionnaire], Field(max_length=100)] = []
    default_questionnaire: Key | None = None
    stations: Annotated[list[Station], Field(max_length=500)] = []
    # Empty: the place is shown whole, and answers have no floor.
    floors: Annotated[list[Floor], Field(max_length=50)] = []
    others_answers: OthersAnswers = OthersAnswers()
    # The question with a scale that gives markers their colour.
    marker_question: Key | None = None
    palette: Palette = "default"

    @model_validator(mode="after")
    def _keys_are_unique(self) -> Self:
        for name, entries in (
            ("questions", self.questions),
            ("questionnaires", self.questionnaires),
            ("stations", self.stations),
            ("floors", self.floors),
        ):
            keys = [entry.key for entry in entries]
            if len(keys) != len(set(keys)):
                raise ValueError(f"{name}: every key may be used only once")
        return self

    def pictures(self) -> list[UUID]:
        shown = [picture for question in self.questions for picture in question.pictures()]
        return [*(logo.picture for logo in self.logos), *shown]

    def question(self, key: str) -> Question | None:
        return next((question for question in self.questions if question.key == key), None)

    def questionnaire(self, key: str | None) -> Questionnaire | None:
        return next((entry for entry in self.questionnaires if entry.key == key), None)

    def station(self, key: str) -> Station | None:
        return next((entry for entry in self.stations if entry.key == key and not entry.retired), None)
