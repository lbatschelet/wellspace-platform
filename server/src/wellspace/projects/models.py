import uuid

from django.conf import settings
from django.db import models

User = settings.AUTH_USER_MODEL


class Role(models.TextChoices):
    OWNER = "owner"
    REVIEWER = "reviewer"


class Project(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    reviewers_may_download = models.BooleanField(default=True)
    # How it looks to participants: the beginning of the name that is slanted, the colour of the question
    # sheet, and the colour of what stands on it.
    slanted = models.CharField(max_length=200, blank=True)
    field = models.CharField(max_length=7, default="#2166ac")
    on_field = models.CharField(max_length=7, default="#ffffff")
    created_at = models.DateTimeField(auto_now_add=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return self.name


class Membership(models.Model):
    project = models.ForeignKey(Project, models.CASCADE, related_name="memberships")
    user = models.ForeignKey(User, models.PROTECT, related_name="memberships")
    role = models.CharField(max_length=10, choices=Role)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["project", "user"], name="one_role_per_person")]

    def __str__(self) -> str:
        return f"{self.role} of {self.project_id}"


class Invitation(models.Model):
    """For a project with a role, or, without a project, to the platform as a future project owner."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, models.CASCADE, null=True, related_name="invitations")
    role = models.CharField(max_length=10, choices=Role, blank=True)
    email = models.EmailField(max_length=254)
    secret_hash = models.CharField(max_length=64, unique=True)
    invited_by = models.ForeignKey(User, models.PROTECT, null=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True)

    def __str__(self) -> str:
        return f"Invitation until {self.expires_at:%Y-%m-%d}"


class Change(models.Model):
    """Who did what and when. The database refuses to alter it."""

    project = models.ForeignKey(Project, models.CASCADE, related_name="changes")
    user = models.ForeignKey(User, models.PROTECT, null=True, related_name="+")
    at = models.DateTimeField(auto_now_add=True)
    action = models.CharField(max_length=60)
    subject = models.CharField(max_length=300, blank=True)
    details = models.JSONField(default=dict)

    class Meta:
        indexes = [models.Index(fields=["project", "-at"])]

    def __str__(self) -> str:
        return f"{self.action} {self.subject}"
