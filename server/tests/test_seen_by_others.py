"""What other participants see of an answer."""

import pytest
from pydantic import JsonValue

from tests.questions import NUMBER, PHOTO, TEXT, VOICE
from wellspace.questiontypes.contract import BaseQuestion


@pytest.mark.promise("K11")
@pytest.mark.parametrize(
    ("question", "value", "seen"),
    [
        (TEXT, "schön", "schön"),
        (PHOTO, {"photo": NUMBER, "words": "schön"}, {"photo": None, "words": "schön", "lost": False}),
        (PHOTO, {"photo": NUMBER, "words": None}, None),
        (VOICE, {"voice": NUMBER, "words": "schön"}, {"voice": None, "words": "schön", "lost": False}),
    ],
)
def test_others_see_the_words_and_no_file(question: BaseQuestion, value: JsonValue, seen: JsonValue) -> None:
    assert question.for_others(value) == seen
