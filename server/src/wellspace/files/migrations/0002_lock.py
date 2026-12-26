from django.db import migrations

from wellspace.common.lock import separate


class Migration(migrations.Migration):
    dependencies = [("common", "0002_lock"), ("files", "0001_initial")]

    operations = [separate("files_file")]
