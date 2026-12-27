"""Short words for setting up tests: people, a project, a place, a survey with answers."""

import copy
import json
from typing import Any
from uuid import UUID, uuid4

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from wellspace.accounts import contract as accounts
from wellspace.accounts.models import User
from wellspace.files import disk
from wellspace.files.models import File, Kind, State
from wellspace.places import contract as places
from wellspace.projects import contract as projects
from wellspace.projects.models import Membership
from wellspace.surveys import contract as surveys

CORNER = (2_681_200.0, 1_249_200.0)
BOUNDARY = [CORNER, (2_681_300.0, 1_249_200.0), (2_681_300.0, 1_249_300.0), (2_681_200.0, 1_249_300.0)]
INSIDE = {"e": 2_681_250.0, "n": 1_249_250.0, "h": 402.5}
OUTSIDE = {"e": 2_681_350.0, "n": 1_249_250.0, "h": 402.5}

DOCUMENT: dict[str, Any] = {
    "title": {"de": "Hitze im Quartier", "en": "Heat in the area"},
    "languages": ["de", "en"],
    "default_language": "de",
    "info": {"de": "Worum es geht", "en": "What this is about"},
    "questions": [
        {
            "key": "mood",
            "type": "slider",
            "label": {"de": "Wie fühlst du dich?", "en": "How do you feel?"},
            "low": {"de": "schlecht", "en": "bad"},
            "high": {"de": "gut", "en": "good"},
        },
        {
            "key": "why",
            "type": "choice",
            "multiple": True,
            "label": {"de": "Warum?", "en": "Why?"},
            "options": [
                {"key": "shade", "label": {"de": "Schatten", "en": "Shade"}},
                {"key": "noise", "label": {"de": "Lärm", "en": "Noise"}},
            ],
            "other": {"label": {"de": "Anderes", "en": "Other"}},
        },
        {
            "key": "influence",
            "type": "influence",
            "label": {"de": "Einfluss", "en": "Influence"},
            "options": [{"key": "trees", "label": {"de": "Bäume", "en": "Trees"}}],
            "low": {"de": "negativ", "en": "negative"},
            "high": {"de": "positiv", "en": "positive"},
        },
        {"key": "note", "type": "text", "label": {"de": "Bemerkung", "en": "Remark"}},
    ],
    "questionnaires": [
        {
            "key": "main",
            "name": "Interner Name",
            "slots": [
                {"kind": "fixed", "question": "mood"},
                {"kind": "fixed", "question": "why", "required": True},
                {"kind": "pool", "questions": ["influence", "note"], "draw": 1},
            ],
        }
    ],
    "default_questionnaire": "main",
    "stations": [{"key": "bench", "name": {"de": "Bank", "en": "Bench"}, "position": INSIDE}],
    "marker_question": "mood",
}


def document(**changes: Any) -> dict[str, Any]:
    return {**copy.deepcopy(DOCUMENT), **changes}


def fixed(*questions: str) -> dict[str, Any]:
    """A questionnaire that always shows exactly these questions."""
    slots = [{"kind": "fixed", "question": key} for key in questions]
    return {"questionnaires": [{"key": "main", "slots": slots}]}


class World:
    def __init__(self) -> None:
        self.owner = self.person("Olga")
        self.access = projects.create(self.owner, "Zürich")
        self.project = self.access.project

    @staticmethod
    def person(name: str) -> accounts.Person:
        email = f"{name.lower()}@example.org"
        return accounts.create(email, name, None, can_create_projects=True)

    def member(self, name: str, role: str) -> accounts.Person:
        user = self.person(name)
        Membership.objects.create(project_id=self.project.id, user_id=user.id, role=role)
        return user

    @staticmethod
    def client(person: accounts.Person) -> Client:
        client = Client()
        World.sign_in(client, person)
        return client

    @staticmethod
    def sign_in(client: Client, person: accounts.Person) -> None:
        client.force_login(User.objects.get(pk=person.id))

    def place(self, name: str = "Turbinenplatz", boundary: Any = BOUNDARY) -> UUID:
        place = places.create(self.access, name)
        self.new_place_version(place.id, boundary)
        return place.id

    def new_place_version(self, place: UUID, boundary: Any = BOUNDARY) -> UUID:
        task = places.PlainTask(kind="plain", boundary=boundary, height=402, credit="Test")
        return places.start_import(self.access, place, task).id

    def draft(self, key: str = "hitze", **changes: Any) -> surveys.Survey:
        content = document(**changes)
        content.setdefault("place", str(self.place()))
        return surveys.create(self.access, key, surveys.SurveyDocument.model_validate(content))

    def published(self, key: str = "hitze", **changes: Any) -> surveys.Version:
        survey = self.draft(key, **changes)
        surveys.publish(self.access, survey.id, survey.revision)
        return surveys.for_participants(key)

    def url(self, path: str = "") -> str:
        return f"/api/studio/projects/{self.project.id}{path}"


def send(client: Client, method: str, url: str, body: Any = None) -> Any:
    return client.generic(method, url, "" if body is None else _json(body), content_type="application/json")


def fetch(client: Client, url: str) -> tuple[int, Any, str]:
    """Status, content and caching rule of a file, with the file closed again."""
    reply: Any = client.get(url)
    content = read_to_the_end(reply)
    return reply.status_code, json.loads(content or "null"), reply.get("Cache-Control", "")


def clean_photo(world: World, submission: UUID) -> UUID:
    """A photo that came with these answers and was cleaned already."""
    row = File.objects.create(
        project_id=world.project.id, visit=uuid4(), question="view", kind=Kind.PHOTO, bytes=1,
        id=uuid4(), state=State.READY, submission=submission,
    )  # fmt: skip
    disk.kept(row.pk, "photo").parent.mkdir(parents=True, exist_ok=True)
    disk.kept(row.pk, "photo").write_bytes(b"clean")
    return row.pk


def read_to_the_end(reply: Any) -> bytes:
    """The content of any reply, with its file closed again."""
    content = b"".join(reply.streaming_content) if reply.streaming else reply.content
    # Not reply.close(): that would also close the test's database connection.
    for close in reply._resource_closers:
        close()
    return bytes(content)


def _json(body: Any) -> str:
    return json.dumps(body, default=str)


NOT_SENT = object()
ANSWERS: dict[str, dict[str, Any]] = {
    "mood": {"state": "answered", "value": 80},
    "why": {"state": "answered", "value": {"options": ["shade"], "other": None}},
    "influence": {"state": "answered", "value": {"trees": 0.5}},
    "note": {"state": "answered", "value": "Schön kühl"},
}


class Visit:
    """A participant with a phone."""

    def __init__(self, client: Client, key: str = "hitze", **options: Any) -> None:
        self.client, self.key = client, key
        reply = send(client, "POST", f"/api/survey/{key}/visits", {"language": "de", **options})
        assert reply.status_code == 201, reply.content
        self.data: dict[str, Any] = reply.json()

    @property
    def shown(self) -> list[str]:
        return [entry["question"] for entry in self.data["shown"]]

    def submit(
        self, submission: UUID | None = None, position: Any = None, floor: Any = NOT_SENT, **changes: Any
    ) -> Any:
        """Answers everything that was shown. `changes` replaces answers, None leaves one out."""
        given = {key: ANSWERS[key] for key in self.shown if key not in changes} | changes
        body = {
            "visit": self.data["id"],
            "position": position or INSIDE,
            "answers": [{"question": key, **answer} for key, answer in given.items() if answer],
        }
        if floor is not NOT_SENT:
            body["floor"] = floor
        self.last = submission or uuid4()
        return send(self.client, "PUT", f"/api/survey/{self.key}/submissions/{self.last}", body)

    def file(self, question: str, number: UUID, content: bytes = b"photo") -> Any:
        """Sends a file for a question, before the answer that names it."""
        url = f"/api/survey/{self.key}/visits/{self.data['id']}/questions/{question}/files/{number}"
        return self.client.post(url, {"file": SimpleUploadedFile("x", content)})

    def withdraw(self) -> Any:
        url = f"/api/survey/{self.key}/submissions/{self.last}?visit={self.data['id']}"
        return send(self.client, "DELETE", url)


def new_key(account: UUID | None = None) -> accounts.NewPasskey:
    """As if a device had just made it. Ceremonies themselves are in test_accounts.py."""
    return accounts.NewPasskey(account or uuid4(), uuid4().bytes, b"public")


def codes(reply: Any) -> set[str]:
    """Which problems the server names."""
    return {problem["code"] for problem in reply.json()["problems"]}
