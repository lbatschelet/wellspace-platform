"""The second lock: while a request is answered, the database shows only one project's rows.

The first lock is the code: every service asks for an `Access`. If one ever forgets to filter, the
database still returns nothing of other projects. Requests run under a role that owns no table.
Migrations, the caretaker and backups do not come from strangers and keep the owner's rights.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django.db import connection
from django.db.migrations.operations.special import RunSQL
from psycopg.sql import SQL, Identifier, Literal

if TYPE_CHECKING:
    from collections.abc import Callable
    from uuid import UUID

    from django.http import HttpRequest
    from django.http.response import HttpResponseBase

ROLE = "wellspace_request"
SERVER = "wellspace_server"
# All databases of one PostgreSQL share its roles, so it may exist already.
CREATE_ROLE = f"""
DO $$ BEGIN
  CREATE ROLE {ROLE} NOLOGIN;
EXCEPTION WHEN duplicate_object OR unique_violation THEN NULL;
END $$;
GRANT {ROLE} TO CURRENT_USER;
GRANT USAGE ON SCHEMA public TO {ROLE};
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {ROLE};
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO {ROLE};
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {ROLE};
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE ON SEQUENCES TO {ROLE};
"""
# The role itself stays: another database may use it.
DROP_ROLE = f"""
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM {ROLE};
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON SEQUENCES FROM {ROLE};
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {ROLE};
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {ROLE};
REVOKE ALL ON SCHEMA public FROM {ROLE};
"""
BY_PROJECT = "project_id = NULLIF(current_setting('wellspace.project', true), '')::uuid"

_CLOSE = f"SELECT set_config('role', '{ROLE}', false), set_config('wellspace.project', '', false)"
_LEAVE = "SELECT set_config('role', 'none', false), set_config('wellspace.project', '', false)"


def separate(table: str, rule: str = BY_PROJECT) -> RunSQL:
    """A migration step: requests see and change only the rows of the open project.

    A table without its own project follows its parent, which has a rule itself: `EXISTS (SELECT … parent …)`.
    """
    return RunSQL(
        f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY; "
        f"CREATE POLICY open_project ON {table} USING ({rule});",
        f"DROP POLICY open_project ON {table}; ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;",
    )


def finder(name: str, argument: str, query: str) -> RunSQL:
    """A migration step: a function that names the project of something, although nothing is open yet."""
    return RunSQL(
        f"CREATE FUNCTION {name}({argument}) RETURNS uuid LANGUAGE sql STABLE SECURITY DEFINER "
        f"SET search_path = public, pg_temp AS $$ {query} $$;",
        f"DROP FUNCTION {name}({argument});",
    )


def admit_server(password: str) -> None:
    """Gives the application that strangers talk to its own account. It can become what a request may be,
    and nothing more: whatever they trick it into, it neither owns the database nor sees all projects."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [SERVER])
        what = SQL("ALTER") if cursor.fetchone() else SQL("CREATE")
        cursor.execute(
            SQL("{} ROLE {} LOGIN PASSWORD {}").format(what, Identifier(SERVER), Literal(password))
        )
        cursor.execute(SQL("GRANT {} TO {}").format(Identifier(ROLE), Identifier(SERVER)))


def open_project(project: UUID) -> None:
    """Only for somebody who has just proved that they belong to the project."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT set_config('wellspace.project', %s, false)", [str(project)])


def open_project_of(finder_name: str, value: str | UUID) -> None:
    """Opens the project of what a stranger named, with a function made by `finder`."""
    query = SQL("SELECT set_config('wellspace.project', COALESCE({}(%s)::text, ''), false)")
    with connection.cursor() as cursor:
        cursor.execute(query.format(Identifier(finder_name)), [value])


class _Closing:
    """Closes the lock before a request's first query, and again if the connection was renewed."""

    def __init__(self) -> None:
        self.closed_on: Any = None

    def __call__(self, execute: Callable[..., Any], sql: Any, params: Any, many: Any, context: Any) -> Any:
        current = context["connection"].connection
        if current is not self.closed_on:
            current.execute(_CLOSE)
            self.closed_on = current
        return execute(sql, params, many, context)

    def leave(self) -> None:
        if self.closed_on is not None and not self.closed_on.closed:
            self.closed_on.execute(_LEAVE)


class OneProjectPerRequest:
    """Middleware. Pages that need no database do not touch it."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponseBase]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponseBase:
        closing = _Closing()
        try:
            with connection.execute_wrapper(closing):
                return self.get_response(request)
        finally:
            closing.leave()
