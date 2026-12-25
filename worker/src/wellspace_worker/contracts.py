"""Checks files against the shared schemas in `contracts/`."""

import json
import os
from functools import cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

SCHEMAS = ("place", "job", "job-result")


def folder() -> Path:
    return Path(os.environ.get("WELLSPACE_CONTRACTS", Path(__file__).resolve().parents[3] / "contracts"))


@cache
def _validator(name: str) -> Draft202012Validator:
    documents = {key: json.loads((folder() / f"{key}.schema.json").read_text()) for key in SCHEMAS}
    registry: Registry[Any] = Registry().with_resources(
        [(document["$id"], Resource.from_contents(document)) for document in documents.values()]
    )
    return Draft202012Validator(
        documents[name], registry=registry, format_checker=Draft202012Validator.FORMAT_CHECKER
    )


def check(name: str, document: object) -> None:
    """Raises `jsonschema.ValidationError` if the document breaks the contract."""
    _validator(name).validate(document)
