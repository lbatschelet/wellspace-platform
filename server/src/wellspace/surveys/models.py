import uuid

from django.conf import settings
from django.db import models


class Survey(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey("projects.Project", models.CASCADE, related_name="surveys")
    # The part of the web address that participants see.
    key = models.CharField(max_length=64, unique=True)
    draft = models.JSONField()
    # Goes up with every saved draft, so that two people editing at once notice each other.
    revision = models.PositiveIntegerField(default=1)
    open = models.BooleanField(default=False)
    closed_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.key


class SurveyVersion(models.Model):
    """What participants see. The database refuses to alter it."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    survey = models.ForeignKey(Survey, models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField()
    document = models.JSONField()
    # What the survey app itself said at that moment. Empty in versions from before that was kept.
    words = models.JSONField(default=dict, db_default=models.Value({}, models.JSONField()))
    place_version = models.ForeignKey("places.PlaceVersion", models.PROTECT, related_name="+")
    published_at = models.DateTimeField(auto_now_add=True)
    published_by = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, null=True, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["survey", "number"], name="survey_version_number")]

    def __str__(self) -> str:
        return f"{self.survey_id} v{self.number}"
