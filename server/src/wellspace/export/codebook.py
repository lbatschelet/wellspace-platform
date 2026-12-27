"""What every column means, and the exact wording of every published version."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import TYPE_CHECKING

from wellspace.export import table

if TYPE_CHECKING:
    from uuid import UUID

    from wellspace.places.contract import Version
    from wellspace.questiontypes.contract import Cell
    from wellspace.surveys import contract as surveys

COLUMNS = ["survey_version", "item", "part", "language", "text"]
ABOUT_PERSON = "Asked once per visit. The answer is repeated for every spot of the visit."


def write(
    columns: dict[str, str],
    versions: list[surveys.Version],
    places: Mapping[UUID, Version],
) -> bytes:
    rows: list[list[Cell]] = [["", f"column {name}", "", "en", text] for name, text in columns.items()]
    for version in versions:
        rows += [[version.number, *row] for row in _version(version, places[version.place].number)]
    return table.write(COLUMNS, rows)


def _version(version: surveys.Version, place: int) -> Iterator[list[Cell]]:
    document = version.document
    yield ["published_at_utc", "", "", version.published_at.isoformat(timespec="seconds")]
    yield ["place_version", "", "", str(place)]
    yield from _wording("title", "", document.title)
    yield from _wording("info", "", document.info)
    yield from _wording("consent", "", document.consent)
    for question in document.questions:
        item = f"question {question.key}"
        yield [item, "type", "", question.type]
        yield from _wording(item, "label", question.label)
        yield from _wording(item, "help", question.help)
        if question.about_person:
            yield [item, "about_person", "", ABOUT_PERSON]
        for part, meaning in _flat(question.meaning()):
            if isinstance(meaning, dict):
                yield from _wording(item, part, meaning)
            else:
                yield [item, part, "", str(meaning)]
    for floor in document.floors:
        item = f"floor {floor.key}"
        yield from _wording(item, "name", floor.name)
        yield [item, "ln02_h", "", f"{floor.lowest} to {floor.highest}"]
    for questionnaire in document.questionnaires:
        for index, slot in enumerate(questionnaire.slots, start=1):
            yield [f"questionnaire {questionnaire.key}", f"slot {index}", "", slot.model_dump_json()]


def _flat(meaning: dict[str, object]) -> Iterator[tuple[str, object]]:
    for name, value in meaning.items():
        if name == "options" and isinstance(value, dict):
            yield from ((f"option {key}", label) for key, label in value.items())
        else:
            yield name, value


def _wording(item: str, part: str, text: Mapping[str, str]) -> Iterator[list[Cell]]:
    for language in sorted(text):
        yield [item, part, language, text[language]]
