from django.db import migrations

TRIGGER = "answers_submission_floor_refused"


class Migration(migrations.Migration):
    dependencies = [("answers", "0004_floor")]

    operations = [
        migrations.RunSQL(
            f"CREATE TRIGGER {TRIGGER} BEFORE UPDATE ON answers_submission FOR EACH ROW "
            "WHEN (NEW.floor IS DISTINCT FROM OLD.floor) EXECUTE FUNCTION wellspace_refuse_change();",
            f"DROP TRIGGER {TRIGGER} ON answers_submission;",
        )
    ]
