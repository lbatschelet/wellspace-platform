"""All that the rest of the server may use of the wording. Promises: contracts/modules.yaml, T."""

from wellspace.wording.services import (
    Entry,
    NewText,
    change_for_all,
    change_for_project,
    erase,
    for_all,
    for_project,
)
from wellspace.wording.start import START
from wellspace.wording.words import Words, of_project, spoken, untranslated

__all__ = [
    "START",
    "Entry",
    "NewText",
    "Words",
    "change_for_all",
    "change_for_project",
    "erase",
    "for_all",
    "for_project",
    "of_project",
    "spoken",
    "untranslated",
]
