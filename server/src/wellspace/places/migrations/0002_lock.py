from django.db import migrations

from wellspace.common.lock import finder, separate


class Migration(migrations.Migration):
    dependencies = [("common", "0002_lock"), ("places", "0001_initial")]

    operations = [
        separate("places_place"),
        separate("places_placeversion", "EXISTS (SELECT 1 FROM places_place parent WHERE parent.id = place_id)"),
        finder(
            "project_of_place_version",
            "uuid",
            "SELECT project_id FROM places_place JOIN places_placeversion v ON place_id = places_place.id "
            "WHERE v.id = $1",
        ),
    ]
