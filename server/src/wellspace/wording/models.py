import uuid

from django.db import models


class StandardText(models.Model):
    """A text of the survey app in one language, for all projects."""

    key = models.CharField(max_length=64)
    language = models.CharField(max_length=8)
    # What Wellspace brings along. Every update puts it here again.
    start = models.TextField(blank=True)
    # What the administrators wrote instead. Empty: the start text counts. No update touches it.
    own = models.TextField(blank=True)
    # Only the person's number: the version before can then still empty its tables.
    changed_by = models.UUIDField(null=True)
    changed_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["key", "language"], name="one_standard_text")]

    def __str__(self) -> str:
        return f"{self.key} ({self.language})"


class ProjectText(models.Model):
    """What one project says instead of the standard text."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project_id = models.UUIDField(db_index=True)
    key = models.CharField(max_length=64)
    language = models.CharField(max_length=8)
    own = models.TextField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["project_id", "key", "language"], name="one_text_per_project")
        ]

    def __str__(self) -> str:
        return f"{self.key} ({self.language}) of {self.project_id}"
