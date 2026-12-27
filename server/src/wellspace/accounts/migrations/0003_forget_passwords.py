from django.db import migrations, models


class Migration(migrations.Migration):
    """Erases what is left of the passwords.

    The empty column stays for one release, with a default: the version before still names it. After that it can go
    with `migrations.RunSQL("ALTER TABLE accounts_user DROP COLUMN password")`.
    """

    dependencies = [("accounts", "0002_passkeys")]

    operations = [
        migrations.AlterField(
            "user", "password", models.CharField(db_default="", max_length=128, verbose_name="password")
        ),
        migrations.RunSQL("UPDATE accounts_user SET password = ''", migrations.RunSQL.noop),
        migrations.SeparateDatabaseAndState(state_operations=[migrations.RemoveField("user", "password")]),
    ]
