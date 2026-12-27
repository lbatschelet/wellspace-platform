"""Contract G for accounts from before there were passkeys."""

from uuid import uuid4

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from wellspace.accounts import contract as accounts
from wellspace.accounts.models import User

pytestmark = pytest.mark.django_db


@pytest.mark.promise("G5")
def test_accounts_from_before_there_were_passkeys_have_an_entrance_of_their_own() -> None:
    """The version before writes accounts without knowing the column."""
    with connection.cursor() as cursor:
        for number in range(2):
            cursor.execute(
                "INSERT INTO accounts_user (id, email, name, password, is_active, is_administrator, "
                "can_create_projects, created_at) VALUES (%s, %s, 'x', '', true, false, false, now())",
                [uuid4(), f"{number}@example.org"],
            )
    assert len(set(User.objects.values_list("entrance", flat=True))) == 2


@pytest.mark.promise("G2")
def test_passwords_from_before_there_were_passkeys_are_erased() -> None:
    olga = accounts.create("olga@example.org", "Olga", None)
    MigrationExecutor(connection).migrate([("accounts", "0002_passkeys")])
    with connection.cursor() as cursor:
        cursor.execute("UPDATE accounts_user SET password = 'argon2$a-trace'")
        MigrationExecutor(connection).migrate([("accounts", "0003_forget_passwords")])
        cursor.execute("SELECT password FROM accounts_user")
        assert cursor.fetchall() == [("",)]
    assert accounts.find(olga.email) == olga
    assert "password" not in {field.name for field in User._meta.get_fields()}
