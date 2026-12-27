from collections.abc import Iterator
from typing import Annotated, Literal

from pydantic import Field, JsonValue, ValidationError

from wellspace.common.errors import Problem
from wellspace.common.schema import Strict, Text
from wellspace.questiontypes.base import Cell, Holds, InvalidAnswerError, Option, Written
from wellspace.questiontypes.scale import ScaleQuestion


class BlockAnswer(Strict):
    # The chosen step of each statement. Nothing means “don't know”, a missing statement was left out.
    steps: dict[str, str | None]
    # In which order the statements were shown. Nothing means as they stand in the question.
    order: list[str] | None = None


class BlockQuestion(ScaleQuestion):
    """Several statements on the same scale, such as a tested questionnaire. They are shown one by one."""

    type: Literal["block"]
    statements: Annotated[list[Option], Field(max_length=30)] = []
    # A new order for everybody, so that none of the statements always comes first.
    random: bool = False

    @property
    def _asked(self) -> set[str]:
        return {statement.key for statement in self.statements if not statement.retired}

    def texts(self) -> Iterator[tuple[str, Text]]:
        yield from super().texts()
        for statement in self.statements:
            if not statement.retired:
                yield f"statements.{statement.key}", statement.label

    def problems(self) -> Iterator[Problem]:
        yield from super().problems()
        if not self._asked:
            yield Problem("no_statements", "Add at least one statement.", "statements")
        # Not only the keys: with “a” and “a__number” two columns would have the same name.
        if len(set(self.columns())) != len(self.columns()):
            yield Problem("duplicate_statement", "Two statements have the same key.", "statements")

    def search(self, word: str) -> Iterator[Written | Holds]:
        for step in self.called(word):
            yield from (Holds({"steps": {statement.key: step}}) for statement in self.statements)

    def _read(self, value: JsonValue) -> BlockAnswer:
        try:
            return BlockAnswer.model_validate(value)
        except ValidationError as error:
            raise InvalidAnswerError(f"{self.key}: not an answer to statements") from error

    def check(self, value: JsonValue) -> JsonValue:
        answer = self._read(value)
        if not answer.steps or not set(answer.steps) <= self._asked:
            raise InvalidAnswerError(f"{self.key}: no statement, or an unknown one")
        for step in answer.steps.values():
            self.take(step)
        if self.random != (answer.order is not None):
            raise InvalidAnswerError(f"{self.key}: the order belongs to statements in random order")
        if answer.order is not None and sorted(answer.order) != sorted(self._asked):
            raise InvalidAnswerError(f"{self.key}: the order has to name every statement once")
        steps = {s.key: answer.steps[s.key] for s in self.statements if s.key in answer.steps}
        return BlockAnswer(steps=steps, order=answer.order).model_dump()

    def complete(self, value: JsonValue) -> bool:
        return set(self._read(value).steps) == self._asked

    def columns(self) -> list[str]:
        of_each = [part for s in self.statements for part in (s.key, f"{s.key}__number")]
        return [*of_each, *(["shown_order"] if self.random else [])]

    def cells(self, value: JsonValue) -> list[Cell]:
        answer = self._read(value)
        cells: list[Cell] = []
        for statement in self.statements:
            given = statement.key in answer.steps
            cells += self.step_cells(answer.steps[statement.key]) if given else [None, None]
        return [*cells, *(["|".join(answer.order or [])] if self.random else [])]

    def meaning(self) -> dict[str, object]:
        return {
            **super().meaning(),
            **{f"statement {statement.key}": statement.label for statement in self.statements},
            "random": self.random,
        }
