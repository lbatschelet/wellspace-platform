from django.db import migrations

from wellspace.common.lock import separate


class Migration(migrations.Migration):
    dependencies = [("common", "0002_lock"), ("projects", "0002_look")]

    operations = [
        separate("projects_change"),
    ]
