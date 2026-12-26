from django.db import migrations

from wellspace.common.lock import separate


class Migration(migrations.Migration):
    dependencies = [("common", "0002_lock"), ("answers", "0002_protect_answers")]

    operations = [
        separate("answers_visit", "EXISTS (SELECT 1 FROM surveys_surveyversion parent WHERE parent.id = survey_version_id)"),
        separate("answers_submission", "EXISTS (SELECT 1 FROM surveys_survey parent WHERE parent.id = survey_id)"),
        separate("answers_answer", "EXISTS (SELECT 1 FROM answers_submission parent WHERE parent.id = submission_id)"),
        separate("answers_setaside", "EXISTS (SELECT 1 FROM answers_submission parent WHERE parent.id = submission_id)"),
    ]
