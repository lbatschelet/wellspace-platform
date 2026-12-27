"""Python code that nobody uses any more has to go."""

from pathlib import Path

import pytest
import unused

LIBRARY = """
SIZE, DEPTH = 1, 2
class Shape:
    corners: int
    def area(self): return SIZE
    def around(self): return 0
def draw(): return Shape().area()
"""


@pytest.fixture
def code(tmp_path: Path) -> Path:
    (tmp_path / "library.py").write_text(LIBRARY)
    return tmp_path


def test_what_nobody_uses_is_named(code: Path) -> None:
    (code / "main.py").write_text("from library import draw\ndraw()\n")
    assert unused.unused([code]) == [
        f"{code}/library.py:2: nobody uses DEPTH",
        f"{code}/library.py:6: nobody uses around",
    ]


@pytest.mark.parametrize(
    "text",
    [
        'MIDDLEWARE = ["wellspace.web.Guard"]\nprint(MIDDLEWARE)\nclass Guard: ...',
        "@router.get('/')\ndef page(): ...",
        "class Command:\n    def handle(self): ...",
    ],
)
def test_what_a_library_calls_by_name_counts_as_used(tmp_path: Path, text: str) -> None:
    (tmp_path / "a.py").write_text(text)
    assert unused.unused([tmp_path]) == []


def test_all_our_code_is_in_use() -> None:
    assert unused.unused(unused.CODE) == []
