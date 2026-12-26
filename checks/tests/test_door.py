"""The door of a test server, with stand-ins for docker, systemctl and journalctl."""

import hashlib
import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

REPOSITORY = Path(__file__).resolve().parents[2]
KEY = "a key for trying out"
INVITATION = "Zk3_" + "x" * 39
VERSION = "3c6bd3e2b168d63a4ebd9ccca590cccf6f2691c1"
TOOL = f"""#!/bin/sh
echo "$(basename "$0") $*" >> "$STAGE/calls"
[ -e "$STAGE/broken" ] && {{ echo 'secret detail' >&2; exit 1; }}
case "$*" in
  *" ps "*) echo 'server: Up 2 hours (healthy)' ;;
  show*) printf 'Result=success\\nActiveState=inactive\\n' ;;
  *open_session*) echo thesession ;;
  *) echo 'GET /studio/invitation/{INVITATION} of {VERSION}' ;;
esac
"""


class Door:
    def __init__(self, folder: Path) -> None:
        self.folder, self.settings = folder, folder / "door.json"
        for name in ("tools", "state/public", "backups"):
            (folder / name).mkdir(parents=True)
        for name in ("docker", "systemctl", "journalctl"):
            (folder / "tools" / name).write_text(TOOL)
            (folder / "tools" / name).chmod(0o755)
        (folder / "state/public/version").write_text(VERSION + "\n")
        (folder / "backups/last-night").mkdir()
        self.open_with(KEY)

    def open_with(self, key: str) -> None:
        settings = {"key_sha256": hashlib.sha256(key.encode()).hexdigest(), "account": "helper@example.org"}
        self.settings.write_text(json.dumps(settings))

    def ask(
        self, method: str, path: str, sent: str | None = f"Bearer {KEY}"
    ) -> tuple[int, str, dict[str, str]]:
        connection = http.client.HTTPConnection("door", timeout=10)
        connection.sock = socket.socket(socket.AF_UNIX)
        connection.sock.connect(str(self.folder / "state/door/door.sock"))
        connection.request(method, path, headers={"Authorization": sent} if sent else {})
        reply = connection.getresponse()
        content = reply.read().decode()
        connection.close()
        return reply.status, content, dict(reply.getheaders())

    @property
    def calls(self) -> list[str]:
        file = self.folder / "calls"
        return file.read_text().splitlines() if file.exists() else []


@pytest.fixture
def door() -> Iterator[Door]:
    # Not in pytest's own folder: the name of a socket may only have about 100 letters.
    with tempfile.TemporaryDirectory(dir="/tmp") as folder:
        made = Door(Path(folder))
        environment = {
            **os.environ,
            "PATH": f"{folder}/tools:{os.environ['PATH']}",
            "STAGE": folder,
            "DOOR_PLATFORM": folder,
            "DOOR_SETTINGS": str(made.settings),
            "DOOR_BACKUPS": f"{folder}/backups",
        }
        with (made.folder / "log").open("w") as log:
            running = subprocess.Popen(
                [sys.executable, REPOSITORY / "deploy/door.py"], env=environment, stderr=log
            )
        for _ in range(100):
            if (made.folder / "state/door/door.sock").exists():
                break
            time.sleep(0.05)
        yield made
        running.terminate()
        running.wait()


@pytest.mark.parametrize("sent", [None, "", KEY, "Bearer", "Bearer wrong", f"Basic {KEY}"])
def test_without_the_key_nothing_happens_and_nothing_is_said(door: Door, sent: str | None) -> None:
    for method, path in (("GET", "/door/state"), ("POST", "/door/update"), ("GET", "/door/nothing")):
        status, content, _ = door.ask(method, path, sent)
        assert status == 403
        assert json.loads(content) == {"error": "The key is missing or wrong."}
    assert door.calls == []


def test_the_key_can_be_taken_back_at_any_moment(door: Door) -> None:
    assert door.ask("GET", "/door/state")[0] == 200
    door.open_with("another key")
    assert door.ask("GET", "/door/state")[0] == 403
    door.settings.unlink()
    assert door.ask("GET", "/door/state")[0] == 403
    door.settings.write_text("{}")
    assert door.ask("GET", "/door/state", "Bearer ")[0] == 403


def test_the_state_says_what_runs(door: Door) -> None:
    status, content, _ = door.ask("GET", "/door/state")
    state = json.loads(content)
    assert status == 200
    assert state["version"] == VERSION
    assert state["refused"] is None
    assert state["parts"] == ["server: Up 2 hours (healthy)"]
    assert state["update"] == {"Result": "success", "ActiveState": "inactive"}
    assert state["last_backup"] == {"name": "last-night", "hours_ago": 0.0}
    assert state["disk_free_gb"] > 0


def test_logs_show_no_secret_of_an_invitation(door: Door) -> None:
    for part in ("server", "update"):
        status, content, _ = door.ask("GET", f"/door/logs/{part}")
        assert (status, content) == (200, f"GET /studio/invitation/[hidden] of {VERSION}\n")
    assert door.calls == [
        "docker compose logs --no-color --tail 200 server",
        "journalctl --unit wellspace-update --lines 200 --no-pager",
    ]


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/door/logs/server;id"),
        ("GET", "/door/logs/--help"),
        ("GET", "/door/logs/../state"),
        ("GET", "/door/state?x=1"),
        ("GET", "/door/update"),
        ("GET", "/door/session"),
        ("POST", "/door/state"),
    ],
)
def test_only_what_is_on_the_list_runs(door: Door, method: str, path: str) -> None:
    assert door.ask(method, path)[0] == 404
    assert door.calls == []


def test_an_update_can_be_started(door: Door) -> None:
    status, content, _ = door.ask("POST", "/door/update")
    assert (status, json.loads(content)) == (200, {"started": True})
    assert door.calls == ["systemctl start --no-block wellspace-update"]


def test_the_session_is_only_in_the_cookie(door: Door) -> None:
    status, content, headers = door.ask("POST", "/door/session")
    assert status == 200
    assert json.loads(content) == {"signed_in_as": "helper@example.org", "minutes": 60}
    cookie = "sessionid=thesession; Max-Age=3600; Path=/; Secure; HttpOnly; SameSite=Lax"
    assert headers["Set-Cookie"] == cookie
    assert door.calls[0].endswith("exec -T server python manage.py open_session helper@example.org")


def test_what_goes_wrong_stays_in_the_log_of_the_server(door: Door) -> None:
    (door.folder / "broken").touch()
    status, content, _ = door.ask("GET", "/door/logs/server")
    assert status == 502
    assert "secret detail" not in content
    log = (door.folder / "log").read_text()
    assert "secret detail" in log
    assert '"GET /door/logs/server HTTP/1.1" 502' in log
    assert KEY not in log
