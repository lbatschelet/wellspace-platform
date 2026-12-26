"""Keeps the surveys in `examples/` up to date on a platform for trying things out.

It works through an account of its own. A survey that somebody else changed is left as it is.
"""

import json
import logging
from pathlib import Path
from typing import Any
from uuid import UUID

from django.conf import settings
from django.db import transaction

from wellspace.accounts import contract as accounts
from wellspace.common.errors import WellspaceError
from wellspace.places import contract as places
from wellspace.projects import contract as projects
from wellspace.surveys import contract as surveys

log = logging.getLogger(__name__)

# What was published once can only be retired, because answers may depend on it.
KEPT = ("questions", "questionnaires", "stations")


def renew() -> None:
    if not settings.EXAMPLES_BY:
        return
    person = accounts.find(settings.EXAMPLES_BY)
    if person is None:
        log.warning("There is no account %s to create the examples with.", settings.EXAMPLES_BY)
        return
    for file in sorted(settings.EXAMPLES.glob("*/example.json")):
        try:
            _renew(person, file.parent, json.loads(file.read_text()))
        except WellspaceError as error:
            log.warning("The example %s stays as it is: %r", file.parent.name, error)


def _renew(person: accounts.Person, folder: Path, example: dict[str, Any]) -> None:
    if example["project"] in {project.name for project in projects.deleted(person)}:
        return
    mine = [who for who in projects.of(person) if who.project.name == example["project"]]
    who = mine[0] if mine else projects.create(person, example["project"])
    place = _place(who, example)
    if place is None:
        return
    for key, name in example["surveys"].items():
        content = {**json.loads((folder / name).read_text()), "place": str(place)}
        _publish(who, key, surveys.SurveyDocument.model_validate(content))


def _place(who: projects.Access, example: dict[str, Any]) -> UUID | None:
    """The place, once its import is ready. A failed import is not started again: the studio shows why."""
    found = [place for place in places.of_project(who) if place.name == example["place"]]
    if not found:
        place = places.create(who, example["place"])
        places.start_import(who, place.id, places.AreaTask.model_validate(example["import"]))
        return None
    ready = places.newest_ready(found[0].id, who.project.id)
    return found[0].id if ready else None


@transaction.atomic
def _publish(who: projects.Access, key: str, new: surveys.SurveyDocument) -> None:
    found = [survey.id for survey in surveys.of_project(who) if survey.key == key]
    if not found:
        survey = surveys.create(who, key, new)
    else:
        if _changed_by_others(who, key):
            log.info("Somebody changed the example %s in the studio, so it stays as it is.", key)
            return
        before = surveys.get(who, found[0])
        new = _with_retired(before.document, new)
        if new == before.document:
            return
        survey = surveys.save_draft(who, before.id, before.revision, new)
    surveys.publish(who, survey.id, survey.revision)
    log.info("Published the example %s.", key)


def _changed_by_others(who: projects.Access, key: str) -> bool:
    entries, _ = projects.changes(who, slice(None))
    return any(entry.subject == key and entry.person != who.person.name for entry in entries)


def _with_retired(before: surveys.SurveyDocument, new: surveys.SurveyDocument) -> surveys.SurveyDocument:
    kept = {}
    for name in KEPT:
        entries = getattr(new, name)
        keys = {entry.key for entry in entries}
        gone = [entry for entry in getattr(before, name) if entry.key not in keys]
        kept[name] = [*entries, *(entry.model_copy(update={"retired": True}) for entry in gone)]
    return new.model_copy(update=kept)
