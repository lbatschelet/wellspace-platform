import uuid

from django.conf import settings
from django.db import models


class State(models.TextChoices):
    WORKING = "working"
    READY = "ready"
    REFUSED = "refused"
    FAILED = "failed"


class Place(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey("projects.Project", models.CASCADE, related_name="places")
    name = models.CharField(max_length=200)
    retired = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.name


class PlaceVersion(models.Model):
    """One import. Once ready, the database refuses to alter it."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    place = models.ForeignKey(Place, models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField()
    state = models.CharField(max_length=10, choices=State, default=State.WORKING)
    # What was asked for, in the form of contracts/job.schema.json, and its fingerprint.
    task = models.JSONField()
    fingerprint = models.CharField(max_length=64)
    # place.json, once ready.
    manifest = models.JSONField(null=True)
    problems = models.JSONField(default=list)
    report = models.JSONField(default=dict)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, null=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["place", "number"], name="place_version_number"),
            models.CheckConstraint(
                condition=~models.Q(state="ready") | models.Q(manifest__isnull=False),
                name="ready_place_has_manifest",
            ),
        ]
        indexes = [models.Index(fields=["state"], condition=models.Q(state="working"), name="places_working")]

    def __str__(self) -> str:
        return f"{self.place_id} v{self.number} ({self.state})"
