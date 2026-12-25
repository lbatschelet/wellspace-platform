from django.db import migrations

from wellspace.common.database import protect

FIXED = ("id", "visit_id", "survey_id", "e", "n", "h", "created_at", "withdrawn_at")
CHANGED = " OR ".join(f"NEW.{column} IS DISTINCT FROM OLD.{column}" for column in FIXED)


class Migration(migrations.Migration):
    dependencies = [("common", "0001_initial"), ("answers", "0001_initial")]

    operations = [
        protect("answers_visit"),
        protect("answers_answer"),
        protect("answers_submission", operation="UPDATE", when=CHANGED),
        protect("answers_submission", operation="DELETE"),
    ]
