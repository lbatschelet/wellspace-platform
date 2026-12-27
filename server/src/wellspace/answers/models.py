import uuid

from django.conf import settings
from django.db import models

from wellspace.common.geometry import Position

User = settings.AUTH_USER_MODEL


class Visit(models.Model):
    """Someone opening a survey and starting to answer. A random number, nothing about the person."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    survey_version = models.ForeignKey("surveys.SurveyVersion", models.PROTECT, related_name="visits")
    language = models.CharField(max_length=8)
    station = models.CharField(max_length=64, blank=True)
    questionnaire = models.CharField(max_length=64)
    # Exactly what was shown, in order: [{"question": key, "required": bool}]
    shown = models.JSONField()
    consented_at = models.DateTimeField(null=True)
    started_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return str(self.id)


class Submission(models.Model):
    """One marker with its answers. Only the approval may change; a withdrawal empties it."""

    class Approval(models.TextChoices):
        WAITING = "waiting"
        APPROVED = "approved"
        REJECTED = "rejected"

    # Chosen by the participant's phone, so that sending twice cannot save twice.
    id = models.UUIDField(primary_key=True, editable=False)
    visit = models.ForeignKey(Visit, models.PROTECT, related_name="submissions")
    # Repeated from the visit: every list of answers starts here.
    survey = models.ForeignKey("surveys.Survey", models.PROTECT, related_name="submissions")
    e = models.FloatField(null=True)
    n = models.FloatField(null=True)
    h = models.FloatField(null=True)
    # Its key in the survey. Empty where the survey has no floors.
    floor = models.CharField(max_length=64, blank=True, db_default="", default="")
    created_at = models.DateTimeField(auto_now_add=True)
    withdrawn_at = models.DateTimeField(null=True)
    approval = models.CharField(max_length=10, choices=Approval, default=Approval.WAITING)
    approval_by = models.ForeignKey(User, models.PROTECT, null=True, related_name="+")
    approval_at = models.DateTimeField(null=True)

    class Meta:
        indexes = [models.Index(fields=["survey", "created_at"])]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(withdrawn_at__isnull=False)
                | models.Q(e__isnull=False, n__isnull=False, h__isnull=False),
                name="submission_has_position",
            )
        ]

    def __str__(self) -> str:
        return str(self.id)


class Answer(models.Model):
    """One question's answer. Questions that were shown but not answered have a row too."""

    class State(models.TextChoices):
        ANSWERED = "answered"
        SKIPPED = "skipped"
        UNTOUCHED = "untouched"

    submission = models.ForeignKey(Submission, models.CASCADE, related_name="answers")
    question = models.CharField(max_length=64)
    state = models.CharField(max_length=10, choices=State)
    value = models.JSONField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["submission", "question"], name="one_answer_per_question"),
            models.CheckConstraint(
                condition=models.Q(state="answered", value__isnull=False)
                | (~models.Q(state="answered") & models.Q(value__isnull=True)),
                name="only_answers_have_values",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.question}: {self.state}"


class SetAside(models.Model):
    """A submission left out of the analysis, with the reason. Undoing it keeps the note."""

    submission = models.ForeignKey(Submission, models.CASCADE, related_name="set_aside")
    reason = models.CharField(max_length=500)
    by = models.ForeignKey(User, models.PROTECT, related_name="+")
    at = models.DateTimeField(auto_now_add=True)
    undone_by = models.ForeignKey(User, models.PROTECT, null=True, related_name="+")
    undone_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["submission"], condition=models.Q(undone_at=None), name="set_aside_once_at_a_time"
            )
        ]

    def __str__(self) -> str:
        return self.reason


# What is set aside now, without what was taken back.
ACTIVE_NOTES = SetAside.objects.filter(undone_at=None)


def position_of(submission: Submission) -> Position:
    """Only for submissions that were not withdrawn: the others have none."""
    return Position.model_validate({"e": submission.e, "n": submission.n, "h": submission.h})
