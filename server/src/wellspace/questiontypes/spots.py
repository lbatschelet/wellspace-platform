from collections.abc import Iterator
from typing import Annotated, Literal

from pydantic import Field, JsonValue, TypeAdapter, ValidationError

from wellspace.common.geometry import Position
from wellspace.questiontypes.base import BaseQuestion, Cell, Holds, InvalidAnswerError, Written


class Spot(Position):
    reason: str | None = None


_MOST = 10
_SPOTS = TypeAdapter(list[Spot])


class SpotsQuestion(BaseQuestion):
    """Point at one or more spots in the 3D place, and say of each why."""

    type: Literal["spots"]
    most: Annotated[int, Field(ge=1, le=_MOST)] = 3
    # Whether the app asks for a reason. Nobody has to give one.
    reasons: bool = True
    max_length: Annotated[int, Field(ge=1, le=10_000)] = 500

    def search(self, _word: str) -> Iterator[Written | Holds]:
        # All there could ever be: fewer may be asked for by now than when people answered.
        yield from (Written((str(place), "reason")) for place in range(_MOST))

    def _read(self, value: JsonValue) -> list[Spot]:
        try:
            return _SPOTS.validate_python(value)
        except ValidationError as error:
            raise InvalidAnswerError(f"{self.key}: not a list of spots") from error

    def spots(self, value: JsonValue) -> list[Position]:
        return list(self._read(value))

    def check(self, value: JsonValue) -> JsonValue:
        given = self._read(value)
        if not 1 <= len(given) <= self.most:
            raise InvalidAnswerError(f"{self.key}: expected 1 to {self.most} spots")
        return [{**spot.model_dump(), "reason": self._reason(spot.reason)} for spot in given]

    def _reason(self, given: str | None) -> str | None:
        reason = (given or "").strip().replace("\x00", "")
        if len(reason) > (self.max_length if self.reasons else 0):
            raise InvalidAnswerError(f"{self.key}: this reason is too long or was not asked for")
        return reason or None

    def _parts(self) -> list[str]:
        return ["lv95_e", "lv95_n", "ln02_h", *(["reason"] if self.reasons else [])]

    def columns(self) -> list[str]:
        """First how many, then each with its coordinates."""
        return ["", *(f"{number}_{part}" for number in range(1, self.most + 1) for part in self._parts())]

    def cells(self, value: JsonValue) -> list[Cell]:
        given = self._read(value)
        found: list[Cell] = [len(given)]
        for spot in given:
            found += [spot.e, spot.n, spot.h, *([spot.reason] if self.reasons else [])]
        return found + [None] * (len(self.columns()) - len(found))

    def meaning(self) -> dict[str, object]:
        reasons = {"reason": "why this spot, in the person's own words"} if self.reasons else {}
        return {
            "": "how many spots were pointed at",
            "lv95_e, lv95_n, ln02_h": "where each lies in Swiss coordinates, in the order they were given",
            "most": self.most,
            **reasons,
        }
