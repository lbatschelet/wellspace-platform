"""Finds functions, classes and constants in the Python code that nobody uses. `make check-rules` asks for it.

What only tests use counts as unused: it would stay just to be tested. Fields are left out, since they
describe data that others read, such as the web apps.
"""

import re
from pathlib import Path

from vulture import Vulture
from vulture.core import Item

REPOSITORY = Path(__file__).resolve().parents[1]
CODE = [REPOSITORY / part / "src" for part in ("server", "worker")]
FOUND_BY_NAME = [
    *("Meta", "Command", "handle", "add_arguments", "*Config", "urlpatterns", "application"),
    "get_session_auth_hash",
    *("readable", "seekable", "readinto", "tell"),
]
"""Django looks for the first ones, and Python's files for the others."""
HANDED_OVER = ["@*.get", "@*.post", "@*.put", "@*.patch", "@*.delete", "@*.exception_handler", "@*_validator"]
"""What stands below these belongs to a library from then on."""
IN_WORDS = re.compile(r"[\"']wellspace(?:\.\w+)*\.(\w+)[\"']")
"""Django's settings name code this way."""
SETTINGS = "settings.py"


def unused(folders: list[Path]) -> list[str]:
    finder = Vulture(ignore_names=FOUND_BY_NAME, ignore_decorators=HANDED_OVER)
    finder.scavenge(folders)
    for folder in folders:
        for file in folder.rglob("*.py"):
            finder.used_names.update(IN_WORDS.findall(file.read_text()))
    return [
        f"{item.filename}:{item.first_lineno}: nobody uses {item.name}"
        for item in finder.get_unused_code()
        if item.filename.name != SETTINGS
        and item.filename.parent.name != "migrations"
        and not _is_field(item)
    ]


def _is_field(item: Item) -> bool:
    line = item.filename.read_text().splitlines()[item.first_lineno - 1]
    return item.typ in {"variable", "attribute"} and line.startswith(" ")
