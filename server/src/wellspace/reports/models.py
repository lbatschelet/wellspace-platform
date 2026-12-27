import uuid

from django.db import models


class StoredReport(models.Model):
    """A problem or an idea that somebody told us. It belongs to no project."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=16)
    text = models.TextField()
    contact = models.TextField(blank=True)
    # What the app added: page, browser, screen, language and version.
    details = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    done = models.BooleanField(default=False)

    def __str__(self) -> str:
        return f"{self.kind} of {self.created_at:%Y-%m-%d}"
