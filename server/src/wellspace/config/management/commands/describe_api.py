import json
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand

from wellspace.web.api import api


def description() -> str:
    schema = api.get_openapi_schema(path_prefix="/api/")
    return json.dumps(schema, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


class Command(BaseCommand):
    help = "Writes contracts/openapi.json, from which the web apps' types are made."

    def handle(self, *_args: Any, **_options: Any) -> None:
        (settings.CONTRACTS / "openapi.json").write_text(description())
