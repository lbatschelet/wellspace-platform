"""What the survey app says, worked out from the standard and what a project says instead."""

from __future__ import annotations

from typing import TYPE_CHECKING

from wellspace.common.schema import Text
from wellspace.wording.models import ProjectText, StandardText
from wellspace.wording.start import START

if TYPE_CHECKING:
    from collections.abc import Iterable
    from uuid import UUID

# Every text of the survey app, by its name.
Words = dict[str, Text]


def standard() -> Words:
    rows = StandardText.objects.values_list("key", "language", "own", "start")
    return _sorted((key, language, own or start) for key, language, own, start in rows)


def written_for_all() -> Words:
    """Only what administrators changed."""
    return _sorted(StandardText.objects.values_list("key", "language", "own"))


def written_for(project: UUID) -> Words:
    """Only what this project says instead."""
    rows = ProjectText.objects.filter(project_id=project)
    return _sorted(rows.values_list("key", "language", "own"))


def of_project(project: UUID) -> Words:
    """What the survey app says in this project now."""
    own = written_for(project)
    return {key: texts | own[key] for key, texts in standard().items()}


def _sorted(rows: Iterable[tuple[str, str, str]]) -> Words:
    """Texts that this version no longer knows are left out."""
    words: Words = {key: {} for key in START}
    for key, language, text in rows:
        if text and key in words:
            words[key][language] = text
    return words


def _in(texts: Text, language: str) -> str | None:
    """The text for `de` also serves `de-CH`."""
    return texts.get(language) or texts.get(language.partition("-")[0])


def untranslated(words: Words, language: str) -> int:
    """How many texts are missing in this language."""
    return sum(_in(texts, language) is None for texts in words.values())


def spoken(words: Words, languages: Iterable[str], default: str) -> Words:
    """Every text in these languages. What is missing is said in the default language, or else in English."""
    wanted = list(languages)
    return {
        key: {
            language: _in(texts, language) or _in(texts, default) or START[key]["en"] for language in wanted
        }
        for key, texts in words.items()
    }
