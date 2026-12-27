"""An example survey that uses every question type, two languages, a pool and a station."""

from uuid import UUID

from wellspace.surveys.contract import SurveyDocument

BOUNDARY = [
    (2_681_330.0, 1_249_290.0),
    (2_681_470.0, 1_249_260.0),
    (2_681_500.0, 1_249_400.0),
    (2_681_360.0, 1_249_430.0),
]


def _both(de: str, en: str) -> dict[str, str]:
    return {"de": de, "en": en}


def _options(*entries: tuple[str, str, str]) -> list[dict[str, object]]:
    return [{"key": key, "label": _both(de, en)} for key, de, en in entries]


def _sounds() -> dict[str, object]:
    return {
        "key": "sounds",
        "type": "block",
        "label": _both("Wie klingt es hier?", "What does it sound like here?"),
        "random": True,
        "statements": _options(
            ("pleasant", "Die Geräusche sind angenehm", "The sounds are pleasant"),
            ("lively", "Die Geräusche sind lebhaft", "The sounds are lively"),
            ("annoying", "Die Geräusche sind lästig", "The sounds are annoying"),
        ),
        "options": _options(
            ("not-at-all", "gar nicht", "not at all"),
            ("slightly", "wenig", "slightly"),
            ("moderately", "mittel", "moderately"),
            ("very", "ziemlich", "very"),
            ("extremely", "sehr", "extremely"),
        ),
        "unsure": _both("Weiss nicht", "Don't know"),
    }


def _help() -> dict[str, object]:
    return {
        "key": "help",
        "type": "ranking",
        "label": _both("Was hilft hier am meisten gegen Hitze?", "What helps most against heat here?"),
        "places": 3,
        "random": True,
        "options": _options(
            ("trees", "Bäume", "Trees"),
            ("water", "Wasser", "Water"),
            ("sails", "Sonnensegel", "Sun sails"),
            ("meadow", "Wiese statt Asphalt", "Grass instead of asphalt"),
            ("benches", "Bänke im Schatten", "Benches in the shade"),
        ),
    }


def _hottest() -> dict[str, object]:
    return {
        "key": "hottest",
        "type": "spots",
        "label": _both("Wo ist es am heissesten?", "Where is it hottest?"),
        "most": 3,
    }


def _questions() -> list[dict[str, object]]:
    return [
        {
            "key": "comfort",
            "type": "slider",
            "step": 5,
            "label": _both("Wie wohl fühlst du dich hier?", "How comfortable do you feel here?"),
            "low": _both("unwohl", "uncomfortable"),
            "high": _both("wohl", "comfortable"),
        },
        {
            "key": "heat",
            "type": "steps",
            "label": _both("Wie empfindest du die Temperatur gerade?", "How does the temperature feel?"),
            "options": _options(
                ("very-cold", "sehr kalt", "very cold"),
                ("cold", "kalt", "cold"),
                ("cool", "kühl", "cool"),
                ("slightly-cool", "etwas kühl", "slightly cool"),
                ("neutral", "neutral", "neutral"),
                ("slightly-warm", "etwas warm", "slightly warm"),
                ("warm", "warm", "warm"),
                ("hot", "heiss", "hot"),
                ("very-hot", "sehr heiss", "very hot"),
            ),
            "unsure": _both("Weiss nicht", "Don't know"),
        },
        {
            "key": "reasons",
            "type": "influence",
            "label": _both("Was beeinflusst das?", "What influences this?"),
            "help": _both("Wähle aus, was wichtig ist, und bewerte es.", "Tick what matters and rate it."),
            "low": _both("negativ", "negative"),
            "high": _both("positiv", "positive"),
            "options": _options(
                ("shade", "Schatten", "Shade"),
                ("water", "Wasser", "Water"),
                ("wind", "Wind", "Wind"),
                ("surface", "Bodenbelag", "Ground surface"),
            ),
        },
        {
            "key": "activity",
            "type": "choice",
            "label": _both("Was machst du hier?", "What are you doing here?"),
            "options": _options(
                ("passing", "Ich gehe vorbei", "Passing by"),
                ("resting", "Ich mache Pause", "Having a break"),
                ("meeting", "Ich treffe jemanden", "Meeting someone"),
            ),
            "other": {"label": _both("Etwas anderes", "Something else")},
        },
        _sounds(),
        _help(),
        _hottest(),
        {
            "key": "view",
            "type": "photo",
            "label": _both("Was prägt diese Stelle?", "What shapes this spot?"),
        },
        {
            "key": "say",
            "type": "voice",
            "label": _both("Was hörst du hier?", "What do you hear here?"),
        },
        {
            "key": "wish",
            "type": "text",
            "label": _both("Was würdest du ändern?", "What would you change?"),
        },
        {
            "key": "return",
            "type": "text",
            "label": _both("Wann kommst du gerne hierher?", "When do you like to come here?"),
        },
    ]


def document(place: UUID) -> SurveyDocument:
    return SurveyDocument.model_validate(
        {
            "title": _both("Hitze am Turbinenplatz", "Heat on Turbinenplatz"),
            "languages": ["de", "en"],
            "default_language": "de",
            "info": _both(
                "Wie heiss fühlt es sich hier an?\n\nMarkiere eine Stelle auf dem Platz und erzähle uns, "
                "wie du dich dort fühlst. Es dauert etwa drei Minuten.\n\n"
                "Fotos und Aufnahmen sieht und hört nur das Forschungsteam.",
                "How hot does it feel here?\n\nMark a spot on the square and tell us how you feel there. "
                "It takes about three minutes.\n\nOnly the research team sees photos and hears recordings.",
            ),
            "consent": _both(
                "Deine Antworten werden ohne Namen gespeichert und für ein Forschungsprojekt ausgewertet. "
                "Du kannst sie in diesem Besuch jederzeit zurückziehen.",
                "Your answers are stored without your name and used for a research project. "
                "You can withdraw them at any time during this visit.",
            ),
            "place": str(place),
            "questions": _questions(),
            "questionnaires": [
                {
                    "key": "main",
                    "name": "Standard",
                    "slots": [
                        {"kind": "fixed", "question": "comfort", "required": True},
                        {"kind": "fixed", "question": "heat"},
                        {"kind": "fixed", "question": "reasons"},
                        {"kind": "fixed", "question": "activity"},
                        {"kind": "fixed", "question": "sounds"},
                        {"kind": "fixed", "question": "help"},
                        {"kind": "fixed", "question": "hottest"},
                        {"kind": "fixed", "question": "view"},
                        {"kind": "fixed", "question": "say"},
                        {"kind": "pool", "questions": ["wish", "return"], "draw": 1},
                    ],
                }
            ],
            "default_questionnaire": "main",
            "stations": [
                {
                    "key": "brunnen",
                    "name": _both("Beim Brunnen", "At the fountain"),
                    "position": {"e": 2_681_410, "n": 1_249_340, "h": 403},
                }
            ],
            "others_answers": {"shown": True, "questions": ["reasons"], "approval": True},
            "marker_question": "comfort",
        }
    )
