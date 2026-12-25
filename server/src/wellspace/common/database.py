"""Rows the database itself protects against change."""

from collections.abc import Iterator
from contextlib import contextmanager

from django.db import connection, transaction
from django.db.migrations.operations.special import RunSQL

CREATE_GUARD = """
CREATE FUNCTION wellspace_refuse_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF current_setting('wellspace.erasing', true) = 'on' THEN
    RETURN CASE TG_OP WHEN 'DELETE' THEN OLD ELSE NEW END;
  END IF;
  RAISE EXCEPTION 'Rows of % never change', TG_TABLE_NAME USING ERRCODE = 'integrity_constraint_violation';
END $$;
"""
DROP_GUARD = "DROP FUNCTION wellspace_refuse_change();"


def protect(table: str, when: str = "true", operation: str = "UPDATE OR DELETE") -> RunSQL:
    """A migration step: rows of the table can be added, but not changed or deleted."""
    name = f"{table}_{operation.split(maxsplit=1)[0].lower()}_refused"
    return RunSQL(
        f"CREATE TRIGGER {name} BEFORE {operation} ON {table} "
        f"FOR EACH ROW WHEN ({when}) EXECUTE FUNCTION wellspace_refuse_change();",
        f"DROP TRIGGER {name} ON {table};",
    )


@contextmanager
def erasing() -> Iterator[None]:
    """Lifts the protection for one transaction. Only for deleting what somebody has the right to delete."""
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL wellspace.erasing = 'on'")
        yield
        cursor.execute("SET LOCAL wellspace.erasing = 'off'")
