"""The ways a request can go wrong. `http` turns each into one kind of reply."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Problem:
    """One thing to fix. `where` points at the spot, for example `questions.mood.label.fr`."""

    code: str
    message: str
    where: str = ""


class WellspaceError(Exception):
    """Base of every expected error."""


class NotFoundError(WellspaceError):
    """Does not exist, or must look as if it did not."""


class NotAllowedError(WellspaceError):
    """The person may see this but not change it."""


class ConflictError(WellspaceError):
    """Someone else was faster."""


class RefusedError(WellspaceError):
    """The request is understood but cannot be done. Carries everything that is wrong, not just the first."""

    def __init__(self, problems: list[Problem]) -> None:
        super().__init__("; ".join(problem.message for problem in problems))
        self.problems = problems


def refuse(code: str, message: str, where: str = "") -> RefusedError:
    return RefusedError([Problem(code, message, where)])
