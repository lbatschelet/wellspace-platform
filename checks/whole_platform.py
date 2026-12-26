"""Uses a freshly started platform from outside, like its first owner would, and restores it from a backup.

    COMPOSE_PROJECT_NAME=wellspace-check docker compose up --detach --build
    COMPOSE_PROJECT_NAME=wellspace-check python checks/whole_platform.py

It empties the platform it is pointed at. That is why it insists on that project name.
"""

import os
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

from client import Browser
from samples import answers, block, model_task, survey

ADDRESS = os.environ.get("WELLSPACE_PUBLIC_URL", "http://localhost:8080")
EMAIL, PASSWORD = "check@example.org", uuid.uuid4().hex
REPOSITORY = Path(__file__).resolve().parents[1]
PROJECT = "wellspace-check"
RECORDED = REPOSITORY / "worker" / "tests" / "recorded"
SENT = {
    # A photo with a face, from NASA.
    "view": (RECORDED / "collins.jpg", b"\xff\xd8"),
    # What a browser recorded from a microphone that beeps.
    "say": (RECORDED / "memo.webm", b"\0\0\0"),
}
"""What is sent for a question, and how the clean copy begins."""


def compose(*command: str, given: str = "") -> str:
    done = subprocess.run(
        ["docker", "compose", *command],
        cwd=REPOSITORY,
        input=given,
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode:
        raise SystemExit(f"docker compose {' '.join(command)}\n{done.stderr}")
    return done.stdout


def wait_for(what: str, seconds: int, attempt: Any) -> Any:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            result = attempt()
        except OSError:
            result = None
        if result:
            return result
        time.sleep(0.5)
    raise SystemExit(f"Waited {seconds} s in vain: {what}")


def step(text: str) -> None:
    sys.stdout.write(f"✓ {text}\n")
    sys.stdout.flush()


def import_place(owner: Browser, project: str) -> str:
    place = owner.send("POST", f"{project}/places", {"name": "Block"})["id"]
    owner.send("POST", f"{project}/places/{place}/models", form={"task": model_task(), "file": block()})

    def finished() -> Any:
        [found] = [entry for entry in owner.send("GET", f"{project}/places") if entry["id"] == place]
        version = found["versions"][-1]
        if version["state"] in {"refused", "failed"}:
            raise SystemExit(f"The import was {version['state']}: {version['problems']}")
        return version["state"] == "ready"

    wait_for("the import of a model", 60, finished)
    return str(place)


def take_part() -> Any:
    """Answers the survey. Gives back a way to take the answer back."""
    phone = Browser(ADDRESS)
    phone.send("GET", "/s/check")
    seen = phone.send("GET", "/api/survey/check")
    place = phone.send("GET", seen["place"])
    phone.send("GET", seen["place"].replace("place.json", place["tileset"]))
    visit = phone.send("POST", "/api/survey/check/visits", {"language": "en"})["id"]
    submission = f"/api/survey/check/submissions/{uuid.uuid4()}"
    numbers = {question: str(uuid.uuid4()) for question in SENT}
    for question, (file, _) in SENT.items():
        address = f"/api/survey/check/visits/{visit}/questions/{question}/files/{numbers[question]}"
        phone.send("POST", address, form={"file": file.read_bytes()})
    phone.send("PUT", submission, answers(visit, numbers["view"], numbers["say"]))
    return lambda: phone.send("DELETE", f"{submission}?visit={visit}")


def wait_for_copies(owner: Browser, project: str, answered: str) -> dict[str, bytes]:
    """The clean copies of the only photo and the only recording there are."""

    def numbers() -> Any:
        [answer] = owner.send("GET", answered)["items"]
        files = answer["files"]
        assert {file["state"] for file in files} <= {"arrived", "ready"}, files
        assert {file["question"] for file in files} == set(SENT), files
        return all(file["state"] == "ready" for file in files) and {
            file["question"]: file["id"] for file in files
        }

    copies = {}
    for question, number in wait_for("the clean copies", 60, numbers).items():
        copy = bytes(owner.send("GET", f"{project}/files/{number}"))
        file, begins = SENT[question]
        assert copy.startswith(begins), f"The copy of {file.name} is something else"
        assert copy != file.read_bytes()
        copies[question] = copy
    return copies


def main() -> None:
    if os.environ.get("COMPOSE_PROJECT_NAME") != PROJECT:
        raise SystemExit(f"Set COMPOSE_PROJECT_NAME={PROJECT}: this check deletes everything in the end.")
    wait_for("the start", 90, lambda: Browser(ADDRESS).send("GET", "/health"))
    step("The platform starts")
    compose(
        "exec",
        "-T",
        "server",
        "python",
        "manage.py",
        "create_administrator",
        EMAIL,
        "Check",
        given=PASSWORD + "\n",
    )
    owner = Browser(ADDRESS)
    owner.sign_in(EMAIL, PASSWORD)
    project = "/api/studio/projects/" + owner.send("POST", "/api/studio/projects", {"name": "Check"})["id"]
    step("Its first owner signs in and creates a project")

    place = import_place(owner, project)
    step("The worker without internet access turns a model into a place")

    draft = owner.send("POST", f"{project}/surveys", {"key": "check", "document": survey(place)})
    owner.send("POST", f"{project}/surveys/{draft['id']}/publish", {"revision": draft["revision"]})
    take_part()
    answered = f"{project}/surveys/{draft['id']}/submissions?shelf=all"
    copies = wait_for_copies(owner, project, answered)
    before = owner.send("GET", answered)
    assert before["total"] == 1, before
    step("Someone sends a photo and a voice memo, which the helper without internet access cleans")

    with tempfile.TemporaryDirectory() as folder:
        backup = Path(folder, "monday")
        withdraw = take_part()
        subprocess.run([REPOSITORY / "scripts/backup.sh", backup], check=True)
        withdraw()
        subprocess.run([REPOSITORY / "scripts/backup.sh", Path(folder, "tuesday")], check=True)
        compose("down", "--volumes")
        compose("up", "--detach", "--no-build")
        wait_for("the new start", 90, lambda: Browser(ADDRESS).send("GET", "/health"))
        subprocess.run([REPOSITORY / "scripts/restore.sh", backup], check=True, capture_output=True)
        wait_for("the restored start", 60, lambda: Browser(ADDRESS).send("GET", "/health"))
    owner = Browser(ADDRESS)
    owner.sign_in(EMAIL, PASSWORD)
    assert owner.send("GET", answered) == before
    assert wait_for_copies(owner, project, answered) == copies
    take_part()
    assert owner.send("GET", answered)["total"] == 2
    step("After losing everything, the backup brings it all back, but nothing that was taken back later")


if __name__ == "__main__":
    main()
