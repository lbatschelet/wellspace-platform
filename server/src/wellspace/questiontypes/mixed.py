"""What the types share that can show their parts in a random order."""

from abc import ABC
from collections.abc import Collection

from wellspace.questiontypes.base import BaseQuestion, Cell, InvalidAnswerError


class MixedQuestion(BaseQuestion, ABC):
    """The answer names the order in which the parts were shown, or nothing if it is always the same."""

    # A new order for everybody, so that no part always comes first.
    random: bool = False

    def take_order(self, order: list[str] | None, shown: Collection[str]) -> None:
        if self.random != (order is not None):
            raise InvalidAnswerError(f"{self.key}: the order belongs to a question in random order")
        if order is not None and sorted(order) != sorted(shown):
            raise InvalidAnswerError(f"{self.key}: the order has to name everything shown once")

    def order_columns(self) -> list[str]:
        return ["shown_order"] if self.random else []

    def order_cells(self, order: list[str] | None) -> list[Cell]:
        return ["|".join(order or [])] if self.random else []
