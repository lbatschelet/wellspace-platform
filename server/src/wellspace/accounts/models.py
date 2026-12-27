import uuid
from typing import Any, ClassVar

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.postgres.functions import RandomUUID
from django.db import models


class User(AbstractBaseUser):
    # Django would keep one. Nobody has any: passkeys open the accounts.
    password: Any = None
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(max_length=254, unique=True)
    name = models.CharField(max_length=120)
    is_active = models.BooleanField(default=True)
    is_administrator = models.BooleanField(default=False, help_text="May invite people to the platform")
    can_create_projects = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    # Every signed in browser carries a trace of it. A new number signs the person out everywhere.
    entrance = models.UUIDField(default=uuid.uuid4, db_default=RandomUUID(), editable=False)

    objects = BaseUserManager["User"]()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = ["name"]

    def __str__(self) -> str:
        return self.name

    def get_session_auth_hash(self) -> str:
        """What Django compares for every request. Random already, so there is nothing to hash."""
        return str(self.entrance)


class Passkey(models.Model):
    """The public half of a key. The secret half never leaves the person's device or password manager."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, models.CASCADE, related_name="passkeys")
    # As the device calls it.
    credential = models.BinaryField(max_length=1023, unique=True)
    public_key = models.BinaryField()
    created_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True)

    def __str__(self) -> str:
        return f"Passkey of {self.created_at:%Y-%m-%d}"


class AccessLink(models.Model):
    """Lets somebody without a passkey set one up. At most one per person: a new link replaces the old one."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, models.CASCADE, primary_key=True, related_name="+")
    secret_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()

    def __str__(self) -> str:
        return f"Link until {self.expires_at:%Y-%m-%d %H:%M}"
