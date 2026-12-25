"""The two ways a job can end without a place. Both carry a stable code and a sentence for the person."""


class Problem(Exception):  # noqa: N818 - most of these are nobody's error
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message

    def as_json(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message}


class Refused(Problem):
    """The person has to change something."""


class Failed(Problem):
    """A fault on our side or at the source."""
