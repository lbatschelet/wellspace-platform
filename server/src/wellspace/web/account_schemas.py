"""What is sent and received at the entrance, and about accounts."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from typing import TYPE_CHECKING, Annotated, Any, Self
from uuid import UUID

from pydantic import StringConstraints

from wellspace.common.schema import Strict

if TYPE_CHECKING:
    from wellspace.accounts.contract import Person

PersonName = Annotated[str, StringConstraints(min_length=1, max_length=120, strip_whitespace=True)]
# What a browser hands to the device, as the WebAuthn standard writes it.
Question = dict[str, Any]


class PersonOut(Strict):
    id: UUID
    name: str
    email: str
    is_administrator: bool
    can_create_projects: bool
    is_active: bool

    @classmethod
    def of(cls, person: Person) -> Self:
        return cls(**asdict(person))


class SessionOut(Strict):
    person: PersonOut | None


class PasskeyIn(Strict):
    """What the browser says after asking the device, as the WebAuthn standard writes it."""

    answer: dict[str, Any]


class SecretIn(Strict):
    """What stands in a link behind the `#`."""

    secret: Annotated[str, StringConstraints(max_length=100)]


class SecretPasskeyIn(SecretIn, PasskeyIn):
    pass


class NewcomerIn(SecretIn):
    name: PersonName


class NewcomerPasskeyIn(NewcomerIn, PasskeyIn):
    pass


class PasskeyOut(Strict):
    id: UUID
    created_at: datetime
    used_at: datetime | None


class SwitchIn(Strict):
    is_active: bool


class InvitedOut(Strict):
    """What someone sees who follows an invitation link."""

    email: str
    project: str | None
    invited_by: str | None
    has_account: bool
