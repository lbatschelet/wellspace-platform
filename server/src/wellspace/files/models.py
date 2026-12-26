from django.db import models


class Kind(models.TextChoices):
    PHOTO = "photo"


class State(models.TextChoices):
    # As it came. Nobody sees it yet.
    ARRIVED = "arrived"


class File(models.Model):
    """What a participant's phone sent for one question. The answer names only the number."""

    # Chosen by the phone, so that sending twice cannot store twice.
    id = models.UUIDField(primary_key=True, editable=False)
    project = models.ForeignKey("projects.Project", models.CASCADE, related_name="+")
    # Visits and submissions belong to a module above this one, so only their numbers stand here.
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

    def __str__(self) -> str:
        return f"{self.kind} {self.id}"
