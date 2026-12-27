"""Everything that has to be right before a survey may be published. Each function names all it finds."""

from collections.abc import Collection, Iterator
from dataclasses import dataclass
from uuid import UUID

from wellspace.common import geometry
from wellspace.common.errors import Problem
from wellspace.common.schema import RichText, Text
from wellspace.surveys.document import Questionnaire, Slot, SurveyDocument
from wellspace.wording import contract as wording


@dataclass(frozen=True, slots=True)
class Around:
    """What a survey needs from the rest of its project."""

    # That of the chosen place, or None if the survey has no finished place.
    boundary: list[geometry.Point] | None
    # What the survey app says in this project.
    words: wording.Words
    ready_pictures: Collection[UUID]


def problems(document: SurveyDocument, around: Around) -> list[Problem]:
    boundary = around.boundary
    return [
        *_basics(document, boundary),
        *_texts(document),
        *_logos(document, around.ready_pictures),
        *_words(document, around.words),
        *_questions(document, around.ready_pictures),
        *_questionnaires(document),
        *_stations(document, boundary),
        *_floors(document),
        *_markers(document),
    ]


def _basics(document: SurveyDocument, boundary: list[geometry.Point] | None) -> Iterator[Problem]:
    if boundary is None:
        yield Problem("place_missing", "Choose a place whose import is finished.", "place")
    if document.default_language not in document.languages:
        yield Problem(
            "default_language", "The default language is not among the languages.", "default_language"
        )
    if document.default_questionnaire is None or not _usable(document, document.default_questionnaire):
        yield Problem("default_questionnaire", "Choose a default questionnaire.", "default_questionnaire")


def _missing(document: SurveyDocument, text: Text | RichText, where: str) -> Iterator[Problem]:
    for language in document.languages:
        if not text.get(language, "").strip():
            yield Problem("text_missing", f"The text is missing in “{language}”.", f"{where}.{language}")


def _texts(document: SurveyDocument) -> Iterator[Problem]:
    yield from _missing(document, document.title, "title")
    yield from _missing(document, document.info, "info")
    if any(text.strip() for text in document.consent.values()):
        yield from _missing(document, document.consent, "consent")
    for station in document.stations:
        if not station.retired:
            yield from _missing(document, station.name, f"stations.{station.key}.name")


def _logos(document: SurveyDocument, ready: Collection[UUID]) -> Iterator[Problem]:
    for number, logo in enumerate(document.logos, 1):
        where = f"logos.{number}"
        yield from _missing(document, logo.name, f"{where}.name")
        if logo.picture not in ready:
            yield _not_ready(where)


def _not_ready(where: str) -> Problem:
    return Problem("picture_not_ready", "A picture is not ready. Wait a moment, or choose it again.", where)


def _words(document: SurveyDocument, words: wording.Words) -> Iterator[Problem]:
    for language in document.languages:
        if missing := wording.untranslated(words, language):
            message = f"{missing} app texts are missing in “{language}”. Add them on the page “App texts”."
            yield Problem("words_missing", message, f"words.{language}")


def _active(document: SurveyDocument) -> list[Questionnaire]:
    return [entry for entry in document.questionnaires if not entry.retired]


def _questions(document: SurveyDocument, ready: Collection[UUID]) -> Iterator[Problem]:
    """Only questions somebody will see. Drafts in the library may stay unfinished."""
    used = {key for questionnaire in _active(document) for key in questionnaire.questions()}
    for question in document.questions:
        if question.key not in used:
            continue
        where = f"questions.{question.key}"
        for place, text in question.texts():
            yield from _missing(document, text, f"{where}.{place}")
        for problem in question.problems():
            yield Problem(problem.code, problem.message, f"{where}.{problem.where}")
        if not set(question.pictures()) <= set(ready):
            yield _not_ready(where)


def _questionnaires(document: SurveyDocument) -> Iterator[Problem]:
    about_person = _about_person(document)
    for questionnaire in _active(document):
        where = f"questionnaires.{questionnaire.key}"
        if not questionnaire.slots:
            yield Problem("no_questions", "Add at least one question.", where)
        listed = questionnaire.questions()
        # From the second spot on, only questions about the place are left. A draw could leave none.
        if listed and not any(_about_the_place(slot, about_person) for slot in questionnaire.slots):
            yield Problem("only_about_person", "Add a question about the place.", where)
        for key in sorted({key for key in listed if listed.count(key) > 1}):
            yield Problem("question_twice", f"The question “{key}” appears more than once.", where)
        for index, slot in enumerate(questionnaire.slots):
            yield from _slot(document, slot, f"{where}.slots.{index}")


def _about_the_place(slot: Slot, about_person: set[str]) -> bool:
    return bool(slot.choices()) and about_person.isdisjoint(slot.choices())


def _about_person(document: SurveyDocument) -> set[str]:
    return {question.key for question in document.questions if question.about_person}


def _slot(document: SurveyDocument, slot: Slot, where: str) -> Iterator[Problem]:
    for key in slot.choices():
        question = document.question(key)
        if question is None or question.retired:
            yield Problem("question_gone", f"The question “{key}” no longer exists or is retired.", where)
    if slot.drawn() > len(slot.choices()):
        yield Problem("pool_too_small", "More questions are drawn than the pool holds.", where)


def _stations(document: SurveyDocument, boundary: list[geometry.Point] | None) -> Iterator[Problem]:
    for station in document.stations:
        if station.retired:
            continue
        where = f"stations.{station.key}"
        if station.questionnaire is not None and not _usable(document, station.questionnaire):
            yield Problem("questionnaire_gone", "The questionnaire no longer exists or is retired.", where)
        if station.position is None:
            yield Problem("position_missing", "Set the station's position.", where)
        elif boundary and not geometry.contains(boundary, (station.position.e, station.position.n)):
            yield Problem("outside", "The station lies outside the place.", where)


def _floors(document: SurveyDocument) -> Iterator[Problem]:
    for floor in document.floors:
        where = f"floors.{floor.key}"
        yield from _missing(document, floor.name, f"{where}.name")
        if floor.lowest >= floor.highest:
            yield Problem("floor_heights", "The floor has to end higher up than it begins.", where)


def _usable(document: SurveyDocument, key: str) -> bool:
    questionnaire = document.questionnaire(key)
    return questionnaire is not None and not questionnaire.retired


def _markers(document: SurveyDocument) -> Iterator[Problem]:
    question = document.question(document.marker_question or "")
    if document.marker_question is not None and not (question and question.can_colour_markers):
        yield Problem(
            "marker_question", "Markers take their colour from a question with a scale.", "marker_question"
        )
    for key in document.others_answers.questions:
        if document.question(key) is None:
            yield Problem("question_gone", f"The question “{key}” no longer exists.", "others_answers")
    about_person = _about_person(document)
    seen = [("marker_question", document.marker_question)]
    seen += [("others_answers", key) for key in document.others_answers.questions]
    for where, visible in seen:
        if visible in about_person:
            yield Problem(
                "about_person_shown", f"“{visible}” is about the person, so others must not see it.", where
            )
