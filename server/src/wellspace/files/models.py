import uuid

from django.db import models


class Kind(models.TextChoices):
    PHOTO = "photo"
    VOICE = "voice"


class State(models.TextChoices):
    # As it came. Nobody sees it yet.
    ARRIVED = "arrived"
    READY = "ready"
    # There is no photo or no sound in it, or it was lost before it was cleaned.
    UNREADABLE = "unreadable"
    # By a project owner, for good.
    REMOVED = "removed"


class Picture(models.Model):
    """What a project shows to participants, such as a logo. Surveys name only the number."""

    kind = "picture"

    # Never used again for another picture: browsers and published surveys rely on it.
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project_id = models.UUIDField(db_index=True)
    state = models.CharField(max_length=10, choices=State, default=State.ARRIVED)
    bytes = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"picture {self.id}"


class File(models.Model):
    """What a participant's phone sent for one question. The answer names only the number."""

    # Chosen by the phone, so that sending twice cannot store twice.
    id = models.UUIDField(primary_key=True, editable=False)
    # Only the numbers of what the file belongs to, without a link in the database: visits and submissions
    # stand above this module, and a project has to be erased together with what lies on the disk.
    project_id = models.UUIDField(db_index=True)
    visit = models.UUIDField(db_index=True)
    question = models.CharField(max_length=64)
    # Empty until the answer is saved.
    submission = models.UUIDField(null=True, db_index=True)
    kind = models.CharField(max_length=10, choices=Kind)
    state = models.CharField(max_length=10, choices=State, default=State.ARRIVED)
    bytes = models.PositiveBigIntegerField()
    # Of the file as it came, to tell sending again from sending something else.
    fingerprint = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    removed_at = models.DateTimeField(null=True)
    # Only the number of the account, for the same reason as above.
    removed_by = models.UUIDField(null=True)
    reason = models.CharField(max_length=500, blank=True, db_default="")

    def __str__(self) -> str:
        return f"{self.kind} {self.id}"
