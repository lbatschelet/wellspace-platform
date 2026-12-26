"""Lets somebody with a key look after a test server over HTTPS, without a login to the server itself.

    GET  /door/state         what runs, how much room is left, the last backup and the last update
    GET  /door/logs/<part>   the last lines of one part of the platform, or of the updates
    POST /door/update        installs the newest tested version, as the timer does
    POST /door/session       one hour in the studio, with one account that is no administrator

Nothing else: what arrives here only chooses from this list, and never becomes part of a command.
The server knows the key only by its hash. Without the settings file, the door is closed.
Needs only Python itself. See docs/running.md.
"""

import hashlib
import hmac
import json
import os
import re
import shutil
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from socketserver import ThreadingMixIn, UnixStreamServer
from typing import Any, ClassVar

PLATFORM = Path(os.environ.get("DOOR_PLATFORM", "/opt/wellspace"))
SETTINGS = Path(os.environ.get("DOOR_SETTINGS", "/etc/wellspace/door.json"))
BACKUPS = Path(os.environ.get("DOOR_BACKUPS", "/var/backups/wellspace"))
SOCKET = PLATFORM / "state/door/door.sock"
PARTS = ("server", "caretaker", "files", "worker-models", "worker-areas", "migrate", "proxy", "db")
UPDATE = "wellspace-update"
HOUR_S = 3600
# Invitations have their secret in the address, and addresses are in the logs.
SECRET = re.compile(r"[\w-]{40,}")
HASH = re.compile(r"[0-9a-f]{40,}")


class FailedError(Exception):
    """A command did not work. What it said stays in this server's own log."""


def run(*command: str) -> str:
    done = subprocess.run(
        command,
        cwd=PLATFORM,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if done.returncode:
        sys.stderr.write(done.stderr[-1000:])
        raise FailedError
    return done.stdout


def without_secrets(text: str) -> str:
    return SECRET.sub(lambda found: found[0] if HASH.fullmatch(found[0]) else "[hidden]", text)


def state() -> dict[str, Any]:
    parts = run("docker", "compose", "ps", "--all", "--format", "{{.Service}}: {{.Status}}")
    shown = run("systemctl", "show", UPDATE, "--property=Result,ActiveState,ExecMainExitTimestamp")
    return {
        "version": _first_line("state/public/version"),
        "refused": _first_line("state/refused"),
        "parts": parts.splitlines(),
        "update": dict(line.split("=", 1) for line in shown.splitlines()),
        "disk_free_gb": round(shutil.disk_usage(PLATFORM).free / 1e9, 1),
        "last_backup": _last_backup(),
    }


def _last_backup() -> dict[str, Any] | None:
    found = sorted((file.stat().st_mtime, file.name) for file in BACKUPS.glob("*"))
    if not found:
        return None
    when, name = found[-1]
    return {"name": name, "hours_ago": round((time.time() - when) / HOUR_S, 1)}


def _first_line(file: str) -> str | None:
    path = PLATFORM / file
    return path.read_text().strip() if path.exists() else None


def logs(part: str) -> str:
    if part == "update":
        return without_secrets(run("journalctl", "--unit", UPDATE, "--lines", "200", "--no-pager"))
    return without_secrets(run("docker", "compose", "logs", "--no-color", "--tail", "200", part))


def update() -> dict[str, Any]:
    run("systemctl", "start", "--no-block", UPDATE)
    return {"started": True}


class Door(BaseHTTPRequestHandler):
    timeout = 20
    server_version, sys_version = "door", ""
    gets: ClassVar = {
        "/door/state": state,
        **{f"/door/logs/{part}": lambda part=part: logs(part) for part in (*PARTS, "update")},
    }

    def do_GET(self) -> None:
        self._answer(self.gets.get(self.path))

    def do_POST(self) -> None:
        self._answer({"/door/update": update, "/door/session": self._session}.get(self.path))

    def _answer(self, action: Any) -> None:
        self.cookie = None
        settings = json.loads(SETTINGS.read_text()) if SETTINGS.exists() else {}
        # Before anything else, so that without the key even the list of what there is stays unknown.
        if not self._has_key(settings.get("key_sha256", "")):
            return self._reply(403, {"error": "The key is missing or wrong."})
        if action is None:
            return self._reply(404, {"error": "There is no such thing."})
        self.account = settings.get("account", "")
        try:
            return self._reply(200, action())
        except (FailedError, subprocess.TimeoutExpired):
            return self._reply(502, {"error": "It did not work. The server's own log says why."})

    def _has_key(self, expected: str) -> bool:
        kind, _, key = self.headers.get("Authorization", "").partition(" ")
        given = hashlib.sha256(key.strip().encode()).hexdigest()
        return kind == "Bearer" and bool(expected) and hmac.compare_digest(given, expected)

    def _session(self) -> dict[str, Any]:
        """The cookie goes into the reply's header, so that it does not end up on a screen."""
        command = ("docker", "compose", "exec", "-T", "server", "python", "manage.py", "open_session")
        self.cookie = run(*command, self.account).strip()
        return {"signed_in_as": self.account, "minutes": HOUR_S // 60}

    def _reply(self, status: int, body: Any) -> None:
        plain = isinstance(body, str)
        content = body.encode() if plain else json.dumps(body, indent=2).encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8" if plain else "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        if self.cookie:
            rules = f"Max-Age={HOUR_S}; Path=/; Secure; HttpOnly; SameSite=Lax"
            self.send_header("Set-Cookie", f"sessionid={self.cookie}; {rules}")
        self.end_headers()
        self.wfile.write(content)

    def address_string(self) -> str:
        return "door"


class Server(ThreadingMixIn, UnixStreamServer):
    daemon_threads = True


def main() -> None:
    SOCKET.parent.mkdir(parents=True, exist_ok=True)
    SOCKET.unlink(missing_ok=True)
    with Server(str(SOCKET), Door) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
