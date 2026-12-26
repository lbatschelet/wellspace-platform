"""Reads settings from the environment. A missing required value stops the start, with its name."""

import os
from pathlib import Path


class MissingSettingError(RuntimeError):
    def __init__(self, name: str) -> None:
        super().__init__(f"The environment variable {name} is not set.")


def text(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, default)
    if value is None or value == "":
        raise MissingSettingError(name)
    return value


def optional(name: str) -> str:
    return os.environ.get(name, "")


def flag(name: str, *, default: bool) -> bool:
    return os.environ.get(name, str(default)).lower() in {"1", "true", "yes"}


def words(name: str, default: str = "") -> list[str]:
    return [word.strip() for word in os.environ.get(name, default).split(",") if word.strip()]


def folder(name: str, default: Path) -> Path:
    return Path(os.environ.get(name, str(default)))
