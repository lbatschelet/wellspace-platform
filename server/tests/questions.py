"""An example of every question type, for the tests of what they all promise."""

from pydantic import TypeAdapter

from wellspace.questiontypes.contract import BaseQuestion, Question

NAMES = {"de": "Text", "en": "Text"}
OPTIONS = [
    {"key": "shade", "label": {"de": "Schatten"}},
    {"key": "noise", "label": {"de": "Lärm"}},
    {"key": "smell", "label": {"de": "Geruch"}, "retired": True},
]
LABELS = {"shade": {"de": "Schatten"}, "noise": {"de": "Lärm"}, "smell": {"de": "Geruch"}}
ORDER = "1=shade|2=noise|3=smell"


def make(**settings: object) -> BaseQuestion:
    question: BaseQuestion = TypeAdapter(Question).validate_python({"key": "q", "label": NAMES, **settings})
    return question


SLIDER = make(type="slider", low=NAMES, high=NAMES)
ONE = make(type="choice", options=OPTIONS)
MANY = make(type="choice", options=OPTIONS, multiple=True, other={"label": NAMES, "max_length": 10})
INFLUENCE = make(type="influence", options=OPTIONS, low=NAMES, high=NAMES)
TEXT = make(type="text", max_length=20)
PHOTO = make(type="photo", max_length=20)
VOICE = make(type="voice", max_length=20)
LOST = "the number of the file, or “lost” if it never arrived"
NUMBER = "0b0f7f0e-8a53-4c55-9d0e-3c5a1f3f0a11"
STEPS = make(type="steps", options=OPTIONS)
UNSURE = make(type="steps", options=OPTIONS, unsure={"de": "Weiss nicht"})
STATEMENTS = [
    {"key": "calm", "label": {"de": "Ruhig"}},
    {"key": "loud", "label": {"de": "Laut"}},
    {"key": "old", "label": {"de": "Alt"}, "retired": True},
]
BLOCK = make(type="block", options=OPTIONS, statements=STATEMENTS)
MIXED = make(type="block", options=OPTIONS, statements=STATEMENTS, random=True, unsure={"de": "Weiss nicht"})
RANKING = make(type="ranking", options=OPTIONS, places=2)
MIXED_RANKING = make(type="ranking", options=OPTIONS, places=1, random=True)
SPOTS = make(type="spots", most=2, max_length=20)
BARE_SPOTS = make(type="spots", most=1, reasons=False)
SHOWN = [
    {"key": key, "label": label, "picture": f"{NUMBER[:-1]}{number}", "retired": key == "smell"}
    for number, (key, label) in enumerate(LABELS.items())
]
PICTURES = make(type="pictures", options=SHOWN)
MIXED_PICTURES = make(type="pictures", options=SHOWN, captions=True, random=True)
CHOSEN = [STEPS, UNSURE, BLOCK, MIXED, ONE, MANY, INFLUENCE, RANKING, MIXED_RANKING]
ALL = [SLIDER, *CHOSEN, PICTURES, MIXED_PICTURES, SPOTS, BARE_SPOTS, TEXT, PHOTO, VOICE]
