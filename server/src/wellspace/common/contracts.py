"""Checks documents against the schemas in `contracts/`, which other parts of Wellspace share."""

import json
from functools import cache
from typing import Any

from django.conf import settings
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

SCHEMAS = ("place", "job", "job-result")


@cache
def _validator(name: str) -> Draft202012Validator:
    documents = {key: json.loads((settings.CONTRACTS / f"{key}.schema.json").read_text()) for key in SCHEMAS}
    registry: Registry[Any] = Registry().with_resources(
        [(document["$id"], Resource.from_contents(document)) for document in documents.values()]
    )
    return Draft202012Validator(
        documents[name], registry=registry, format_checker=Draft202012Validator.FORMAT_CHECKER
    )


def broken_rules(name: str, document: object) -> list[str]:
    """What is wrong with the document. Empty if it keeps the contract."""
    return [f"{error.json_path}: {error.message}" for error in _validator(name).iter_errors(document)]
