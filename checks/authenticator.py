"""A device with one passkey, for tests: what a phone or a password manager does when a browser asks it.

Needs only Python and the program `openssl`. It follows https://www.w3.org/TR/webauthn-3/.
"""

import base64
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

PRESENT, VERIFIED, WITH_KEY = 0x01, 0x04, 0x40


def text(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _openssl(*words: str, given: bytes = b"") -> bytes:
    return subprocess.run(["openssl", *words], input=given, capture_output=True, check=True).stdout


def _bytes(data: bytes) -> bytes:
    """In CBOR, for fewer than 65536 bytes."""
    size = len(data)
    return (bytes([0x58, size]) if size < 256 else bytes([0x59, *size.to_bytes(2)])) + data


class Device:
    def __init__(self, origin: str, *, verifies: bool = True) -> None:
        self.origin = origin
        self.flags = PRESENT | (VERIFIED if verifies else 0)
        self.id = os.urandom(32)
        self.secret = _openssl("genpkey", "-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:P-256")

    def _public_key(self) -> bytes:
        point = _openssl("pkey", "-pubout", "-outform", "DER", given=self.secret)[-64:]
        # A map of five: type EC, algorithm ES256, curve P-256, x and y.
        return b"\xa5\x01\x02\x03\x26\x20\x01\x21" + _bytes(point[:32]) + b"\x22" + _bytes(point[32:])

    def _about(self, site: str, flags: int, more: bytes = b"") -> bytes:
        return hashlib.sha256(site.encode()).digest() + bytes([flags]) + bytes(4) + more

    def _client(self, kind: str, challenge: str) -> bytes:
        return json.dumps({"type": kind, "challenge": challenge, "origin": self.origin}).encode()

    def _answer(self, response: dict[str, str]) -> dict[str, Any]:
        name = text(self.id)
        return {
            "id": name,
            "rawId": name,
            "type": "public-key",
            "response": response,
            "clientExtensionResults": {},
        }

    def make(self, question: dict[str, Any]) -> dict[str, Any]:
        """Answers the question for a new passkey."""
        key = bytes(16) + len(self.id).to_bytes(2) + self.id + self._public_key()
        about = self._about(question["rp"]["id"], self.flags | WITH_KEY, key)
        # A map of three: fmt "none", an empty attStmt, authData.
        attestation = b"\xa3\x63fmt\x64none\x67attStmt\xa0\x68authData" + _bytes(about)
        client = self._client("webauthn.create", question["challenge"])
        return self._answer({"clientDataJSON": text(client), "attestationObject": text(attestation)})

    def use(self, question: dict[str, Any]) -> dict[str, Any]:
        """Answers the question of who is there."""
        about = self._about(question["rpId"], self.flags)
        client = self._client("webauthn.get", question["challenge"])
        with tempfile.TemporaryDirectory() as folder:
            key = Path(folder, "key")
            key.write_bytes(self.secret)
            signed = about + hashlib.sha256(client).digest()
            signature = _openssl("dgst", "-sha256", "-sign", str(key), given=signed)
        return self._answer(
            {
                "clientDataJSON": text(client),
                "authenticatorData": text(about),
                "signature": text(signature),
            }
        )
