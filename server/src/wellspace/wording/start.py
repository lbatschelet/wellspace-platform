"""The texts that Wellspace brings along. They only fill the database, where people change them."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

from django.apps import apps as all_apps

if TYPE_CHECKING:
    from django.apps.registry import Apps

    from wellspace.common.schema import Text

START: dict[str, Text] = json.loads(Path(__file__).with_name("start.json").read_text(encoding="utf-8"))
"""By the name the survey app knows a text by. What is not listed here does not exist."""


def put_in_place(apps: Apps = all_apps, **_signal: object) -> None:
    """Runs after every change of the database, so with every update. What somebody wrote stays."""
    row: Any = apps.get_model("wording", "StandardText")
    row.objects.bulk_create(
        [
            row(key=key, language=language, start=text)
            for key, texts in START.items()
            for language, text in texts.items()
        ],
        update_conflicts=True,
        unique_fields=["key", "language"],
        update_fields=["start"],
    )
