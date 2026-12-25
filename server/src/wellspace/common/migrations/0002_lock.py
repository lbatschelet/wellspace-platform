from django.db import migrations

from wellspace.common.lock import CREATE_ROLE, DROP_ROLE


class Migration(migrations.Migration):
    dependencies = [("common", "0001_initial")]

    operations = [migrations.RunSQL(CREATE_ROLE, DROP_ROLE)]
