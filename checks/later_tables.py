"""Lets the tests of the version before empty a database that has tables they do not know yet.

Some tests empty all tables afterwards, and PostgreSQL refuses that while a table they do not know points to
one of them. Only tests ever empty tables. The application itself never does.
"""

from typing import Any
from unittest.mock import patch

from django.core.management.commands import flush

_usual = flush.sql_flush


def _with_later_tables(*given: Any, **options: Any) -> list[str]:
    return _usual(*given, **{**options, "allow_cascade": True})


patch.object(flush, "sql_flush", _with_later_tables).start()
