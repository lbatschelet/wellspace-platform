"""Talking to somebody's device about passkeys. Every question is asked once and answered within minutes.

The rules are those of the WebAuthn standard. A library checks the signatures.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit
from uuid import UUID

import webauthn
from django.conf import settings
from django.utils import timezone
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url, options_to_json_dict
from webauthn.helpers.exceptions import WebAuthnException
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from wellspace.common.errors import refuse

if TYPE_CHECKING:
    from collections.abc import Collection

    from django.http import HttpRequest

    from wellspace.common.errors import RefusedError

SECONDS = 300
_QUESTION = "passkey_question"
# The device must have asked for a face, a finger or a code, not just for a touch.
_VERIFIED = UserVerificationRequirement.REQUIRED


@dataclass(frozen=True, slots=True)
class NewPasskey:
    """Checked, but not stored yet."""

    account: UUID
    credential: bytes
    public_key: bytes


def _site() -> str:
    """Passkeys belong to this name. A browser never offers them to another website."""
    return urlsplit(settings.PUBLIC_URL).hostname or ""


def _remember(request: HttpRequest, challenge: bytes, account: UUID | None) -> None:
    request.session[_QUESTION] = {
        "challenge": bytes_to_base64url(challenge),
        "account": str(account) if account else None,
        "at": timezone.now().timestamp(),
    }


def _asked(request: HttpRequest) -> tuple[bytes, UUID | None]:
    """The open question. It is gone afterwards, whatever the answer was."""
    question = request.session.pop(_QUESTION, None)
    if question is None or timezone.now().timestamp() - question["at"] > SECONDS:
        raise refuse("passkey_too_late", "That took too long. Please try again.")
    account = question["account"]
    return base64url_to_bytes(question["challenge"]), UUID(account) if account else None


def ask_for_new(
    request: HttpRequest, account: UUID, email: str, name: str, known: Collection[bytes] = ()
) -> dict[str, Any]:
    """What a browser needs to make a passkey. `known` are those the person has already."""
    options = webauthn.generate_registration_options(
        rp_id=_site(),
        rp_name="Wellspace",
        user_id=account.bytes,
        user_name=email,
        user_display_name=name or email,
        timeout=SECONDS * 1000,
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.REQUIRED, user_verification=_VERIFIED
        ),
        exclude_credentials=[PublicKeyCredentialDescriptor(id=credential) for credential in known],
    )
    _remember(request, options.challenge, account)
    return options_to_json_dict(options)


def check_new(request: HttpRequest, answer: dict[str, Any]) -> NewPasskey:
    challenge, account = _asked(request)
    if account is None:
        raise _unknown()
    try:
        made = webauthn.verify_registration_response(
            credential=answer,
            expected_challenge=challenge,
            expected_rp_id=_site(),
            expected_origin=settings.PUBLIC_URL,
            require_user_verification=True,
        )
    except WebAuthnException as error:
        raise _unknown() from error
    return NewPasskey(account, made.credential_id, made.credential_public_key)


def ask_to_sign_in(request: HttpRequest) -> dict[str, Any]:
    """Names nobody: the device itself knows which accounts it has."""
    options = webauthn.generate_authentication_options(
        rp_id=_site(), timeout=SECONDS * 1000, user_verification=_VERIFIED
    )
    _remember(request, options.challenge, None)
    return options_to_json_dict(options)


def credential_of(answer: dict[str, Any]) -> bytes:
    """Which passkey says it answers. Nothing is proven yet."""
    try:
        return base64url_to_bytes(str(answer.get("rawId")))
    except ValueError as error:
        raise _unknown() from error


def check_answer(request: HttpRequest, answer: dict[str, Any], public_key: bytes | None) -> None:
    """Refuses unless the passkey with this public key answered our question."""
    challenge, _ = _asked(request)
    if public_key is None:
        raise _unknown()
    try:
        webauthn.verify_authentication_response(
            credential=answer,
            expected_challenge=challenge,
            expected_rp_id=_site(),
            expected_origin=settings.PUBLIC_URL,
            credential_public_key=public_key,
            # Passkeys that exist on several devices do not count how often they were used.
            credential_current_sign_count=0,
            require_user_verification=True,
        )
    except WebAuthnException as error:
        raise _unknown() from error


def _unknown() -> RefusedError:
    return refuse("wrong_passkey", "This passkey does not open an account here.")
