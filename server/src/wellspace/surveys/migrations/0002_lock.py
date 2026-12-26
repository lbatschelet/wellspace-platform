from django.db import migrations

from wellspace.common.lock import finder, separate


class Migration(migrations.Migration):
    dependencies = [("common", "0002_lock"), ("surveys", "0001_initial")]

    operations = [
        separate("surveys_survey"),
        separate("surveys_surveyversion", "EXISTS (SELECT 1 FROM surveys_survey parent WHERE parent.id = survey_id)"),
        finder("project_of_survey", "text", "SELECT project_id FROM surveys_survey WHERE key = $1"),
    ]
