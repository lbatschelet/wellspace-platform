from django.db import migrations

from wellspace.common.lock import finder, separate


class Migration(migrations.Migration):
    dependencies = [("common", "0002_lock"), ("files", "0005_pictures")]

    operations = [
        separate("files_picture"),
        finder("project_of_picture", "uuid", "SELECT project_id FROM files_picture WHERE id = $1"),
    ]
