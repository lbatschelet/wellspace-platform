"""Contract B: what the application promises the studio."""

import re
from collections.abc import Iterator
from datetime import timedelta
from io import BytesIO
from typing import Any
from uuid import uuid4

import pytest
from django.db import IntegrityError, transaction
from django.test import Client
from django.utils import timezone

from tests.world import INSIDE, OUTSIDE, Visit, World, codes, document, fixed, send
from wellspace.answers.models import Answer
from wellspace.projects.look import contrast
from wellspace.projects.models import Change, Invitation, Project
from wellspace.surveys import contract as surveys
from wellspace.surveys.models import Survey
from wellspace.web.api import api

PROJECT_PATH = "/api/studio/projects/{project}"
# Requests a reviewer may make although they are not GET: leaving the project, checked separately.
OPEN_PATHS = {"/api/studio/session", "/api/studio/login", "/api/studio/logout"}


def operations() -> Iterator[tuple[str, str]]:
    """Every request the studio can make, from the interface's own description."""
    for path, methods in api.get_openapi_schema(path_prefix="/api/")["paths"].items():
        for method in methods:
            if path.startswith("/api/studio/"):
                yield method.upper(), path


PROTECTED = [(m, p) for m, p in operations() if p not in OPEN_PATHS and "/invitations/{secret}" not in p]
IN_PROJECT = [(m, p) for m, p in PROTECTED if p.startswith(PROJECT_PATH)]


@pytest.fixture
def filled(world: World, visitor: Client) -> dict[str, str]:
    """A project with one of everything, and what its paths need."""
    version = world.published()
    visit = Visit(visitor)
    visit.submit()
    world.client(world.owner).post(
        world.url("/invitations"), {"email": "a@b.ch", "role": "reviewer"}, "application/json"
    )
    return {
        "project": str(world.project.id),
        "survey": str(version.survey),
        "place": str(version.document.place),
        "member": str(world.owner.id),
        "invitation": str(Invitation.objects.get().pk),
        "submission": str(visit.last),
    }


LOOK = {"slanted": "", "field": "#2166ac", "on_field": "#ffffff"}


def bodies(values: dict[str, str]) -> dict[str, Any]:
    """A valid request for every operation that changes something, by the end of its path."""
    chosen = [values["submission"]]
    task = {
        "kind": "area",
        "source": "x",
        "boundary": [[2.6e6, 1.2e6], [2.60001e6, 1.2e6], [2.6e6, 1.20001e6]],
    }
    return {
        "{project}": {"name": "x", "reviewers_may_download": True, "look": LOOK},
        "{member}": {"role": "reviewer"},
        "invitations": {"email": "x@example.org", "role": "owner"},
        "places": {"name": "x"},
        "{place}": {"name": "x", "retired": False},
        "imports": {"task": task},
        "surveys": {"key": "x", "document": document()},
        "draft": {"revision": 1, "document": document()},
        "publish": {"revision": 1},
        "open": {"open": False},
        "approval": {"submissions": chosen, "approval": "approved"},
        "set-aside": {"submissions": chosen, "reason": "x"},
        "take-back": {"submissions": chosen},
    }


def ask(client: Client, method: str, path: str, values: dict[str, str]) -> Any:
    url = re.sub(r"{(\w+)}", lambda match: values.get(match[1], str(uuid4())), path)
    if path.endswith("/models"):
        task = '{"kind": "model", "credit": "x", "reference_points": %s}'
        point = '{"model": [0, 0, 0], "position": {"e": 2600000, "n": 1200000, "h": 400}}'
        file = BytesIO(b"glTF")
        file.name = "x.glb"
        return client.post(url, {"task": task % f"[{point}, {point}, {point}]", "file": file})
    return send(client, method, url, bodies(values).get(path.rsplit("/", 1)[1]) if method != "GET" else None)


@pytest.mark.promise("B1")
@pytest.mark.parametrize(("method", "path"), PROTECTED)
def test_nothing_works_without_login(filled: dict[str, str], method: str, path: str) -> None:
    assert ask(Client(), method, path, filled).status_code == 401


@pytest.mark.promise("B1", "B2")
@pytest.mark.parametrize(("method", "path"), IN_PROJECT)
def test_a_strangers_project_does_not_exist(
    world: World, filled: dict[str, str], method: str, path: str
) -> None:
    stranger = world.client(world.person("Stranger"))
    changes = Change.objects.count()
    real = ask(stranger, method, path, filled)
    unknown = ask(stranger, method, path, filled | {"project": str(uuid4())})
    assert real.status_code == unknown.status_code == 404
    assert real.content == unknown.content
    assert Change.objects.count() == changes


@pytest.mark.promise("B1", "B3")
@pytest.mark.parametrize(("method", "path"), IN_PROJECT)
def test_reviewers_only_look(world: World, filled: dict[str, str], method: str, path: str) -> None:
    reviewer = world.client(world.member("Rita", "reviewer"))
    changes = Change.objects.count()
    reply = ask(reviewer, method, path, filled)
    if method == "GET" and not path.endswith("/invitations"):
        assert reply.status_code == 200, reply.content
        return
    assert reply.status_code == 403, reply.content
    assert Change.objects.count() == changes


@pytest.mark.promise("B3")
@pytest.mark.parametrize(("method", "path"), IN_PROJECT)
def test_owners_may_do_everything(world: World, filled: dict[str, str], method: str, path: str) -> None:
    world.member("Otto", "owner")
    reply = ask(world.client(world.owner), method, path, filled)
    assert reply.status_code in {200, 201, 202, 204}, (reply.status_code, reply.content)


@pytest.mark.promise("B1")
def test_things_of_another_own_project_cannot_be_reached_through_this_one(
    world: World, filled: dict[str, str]
) -> None:
    client = world.client(world.owner)
    second = send(client, "POST", "/api/studio/projects", {"name": "Second"}).json()["id"]
    for path in ("/places/{place}", "/surveys/{survey}", "/surveys/{survey}/submissions"):
        assert ask(client, "GET", PROJECT_PATH + path, filled).status_code == 200
        assert ask(client, "GET", PROJECT_PATH + path, filled | {"project": second}).status_code == 404


@pytest.mark.promise("B1")
def test_requests_from_other_websites_are_refused(world: World) -> None:
    client = Client(enforce_csrf_checks=True)
    world.sign_in(client, world.owner)
    assert send(client, "POST", "/api/studio/projects", {"name": "x"}).status_code == 403
    client.get("/api/studio/session")
    token = client.cookies["csrftoken"].value
    reply = client.post(
        "/api/studio/projects", {"name": "x"}, "application/json", headers={"X-CSRFToken": token}
    )
    assert reply.status_code == 201


@pytest.mark.promise("B5")
def test_two_people_editing_at_once_are_warned(world: World) -> None:
    survey = world.draft()
    url = world.url(f"/surveys/{survey.id}/draft")
    olga, otto = world.client(world.owner), world.client(world.member("Otto", "owner"))
    mine = {"revision": 1, "document": document(title={"de": "Olga"})}
    assert send(olga, "PUT", url, mine).json()["revision"] == 2
    reply = send(otto, "PUT", url, {"revision": 1, "document": document(title={"de": "Otto"})})
    assert reply.status_code == 409
    assert surveys.get(world.access, survey.id).document.title["de"] == "Olga"
    publish = send(otto, "POST", world.url(f"/surveys/{survey.id}/publish"), {"revision": 1})
    assert publish.status_code == 409


@pytest.mark.promise("B8")
def test_publishing_names_everything_that_is_missing(world: World) -> None:
    broken = document(
        place=None,
        title={"de": "Nur Deutsch"},
        info={},
        questionnaires=[
            {
                "key": "main",
                "slots": [
                    {"kind": "fixed", "question": "gone"},
                    {"kind": "pool", "questions": ["mood"], "draw": 2},
                ],
            },
            {"key": "empty", "slots": []},
        ],
        stations=[
            {"key": "a", "name": {"de": "A", "en": "A"}},
            {"key": "b", "name": {"de": "B", "en": "B"}, "position": INSIDE, "questionnaire": "gone"},
        ],
        marker_question="note",
    )
    broken["questions"][0]["low"] = {"de": "schlecht"}
    client = world.client(world.owner)
    survey = send(client, "POST", world.url("/surveys"), {"key": "x", "document": broken}).json()
    problems = client.get(world.url(f"/surveys/{survey['id']}/problems")).json()["problems"]
    assert {(p["code"], p["where"]) for p in problems} == {
        ("place_missing", "place"),
        ("text_missing", "title.en"),
        ("text_missing", "info.de"),
        ("text_missing", "info.en"),
        ("text_missing", "questions.mood.low.en"),
        ("question_gone", "questionnaires.main.slots.0"),
        ("pool_too_small", "questionnaires.main.slots.1"),
        ("no_questions", "questionnaires.empty"),
        ("position_missing", "stations.a"),
        ("questionnaire_gone", "stations.b"),
        ("marker_question", "marker_question"),
    }
    reply = send(client, "POST", world.url(f"/surveys/{survey['id']}/publish"), {"revision": 1})
    assert reply.status_code == 422
    assert reply.json()["problems"] == problems


@pytest.mark.promise("B8")
def test_a_station_outside_the_place_keeps_a_survey_from_being_published(world: World) -> None:
    station = {"key": "a", "name": {"de": "A", "en": "A"}, "position": OUTSIDE}
    survey = world.draft(stations=[station])
    problems = world.client(world.owner).get(world.url(f"/surveys/{survey.id}/problems"))
    assert codes(problems) == {"outside"}


@pytest.mark.promise("B9")
def test_what_was_published_can_be_retired_but_not_deleted(world: World, visitor: Client) -> None:
    version = world.published()
    url = world.url(f"/surveys/{version.survey}/draft")
    client = world.client(world.owner)
    place = version.document.place
    without = document(place=place, stations=[], **fixed("why", "note"))
    del without["questions"][0]
    without["marker_question"] = None
    reply = send(client, "PUT", url, {"revision": 1, "document": without})
    assert {p["where"] for p in reply.json()["problems"]} == {"questions.mood", "stations.bench"}
    other_type = document(place=place)
    other_type["questions"][3] = {**other_type["questions"][3], "type": "slider"}
    assert codes(send(client, "PUT", url, {"revision": 1, "document": other_type})) == {"type_changed"}
    retired = document(place=place, marker_question=None, **fixed("why", "note"))
    retired["questions"][0]["retired"] = retired["stations"][0]["retired"] = True
    saved = send(client, "PUT", url, {"revision": 1, "document": retired}).json()
    assert (
        send(client, "POST", url.replace("draft", "publish"), {"revision": saved["revision"]}).status_code
        == 200
    )
    seen = visitor.get("/api/survey/hitze").json()
    assert [question["key"] for question in seen["questions"]] == ["why", "note"]
    assert seen["stations"] == []


@pytest.mark.promise("B10")
def test_setting_aside_needs_a_reason_and_can_be_undone(world: World, visitor: Client) -> None:
    survey = world.published().survey
    visit = Visit(visitor)
    visit.submit()
    client, url = world.client(world.owner), world.url(f"/surveys/{survey}/submissions")
    chosen = {"submissions": [str(visit.last)]}
    assert codes(send(client, "POST", url + "/set-aside", {**chosen, "reason": " "})) == {"reason_missing"}
    assert send(client, "POST", url + "/set-aside", {**chosen, "reason": "Testlauf"}).status_code == 204
    assert send(client, "POST", url + "/set-aside", {**chosen, "reason": "Doppelt"}).status_code == 204
    [item] = client.get(url, {"shelf": "set_aside"}).json()["items"]
    assert item["set_aside"] == "Testlauf"
    assert client.get(url, {"shelf": "waiting"}).json()["total"] == 0
    assert send(client, "POST", url + "/take-back", chosen).status_code == 204
    [item] = client.get(url, {"shelf": "waiting"}).json()["items"]
    assert item["set_aside"] is None
    assert Answer.objects.count() == 3


@pytest.mark.promise("B11")
def test_changes_are_recorded_and_stay(world: World) -> None:
    before = timezone.now()
    client = world.client(world.owner)
    send(client, "PUT", world.url(), {"name": "Neu", "reviewers_may_download": False, "look": LOOK})
    [latest, first] = client.get(world.url("/changes")).json()["items"]
    assert (latest["person"], latest["action"], latest["subject"]) == ("Olga", "project.changed", "Neu")
    assert latest["at"] >= before.isoformat()[:19]
    assert latest["details"]["before"]["name"] == "Zürich"
    assert first["action"] == "project.created"
    for change in (lambda: Change.objects.update(action="x"), lambda: Change.objects.all().delete()):
        with pytest.raises(IntegrityError), transaction.atomic():
            change()


@pytest.mark.promise("B11")
@pytest.mark.parametrize(("method", "path"), [(m, p) for m, p in IN_PROJECT if m != "GET"])
def test_every_change_leaves_a_record(world: World, filled: dict[str, str], method: str, path: str) -> None:
    world.member("Otto", "owner")
    before = Change.objects.count()
    reply = ask(world.client(world.owner), method, path, filled)
    if reply.status_code < 300:
        assert Change.objects.count() == before + 1


def test_a_deleted_project_can_be_brought_back(world: World) -> None:
    client = world.client(world.owner)
    send(client, "DELETE", world.url())
    assert client.get("/api/studio/projects").json() == []
    [gone] = client.get("/api/studio/deleted-projects").json()
    restore = f"/api/studio/deleted-projects/{gone['id']}/restore"
    stranger = world.client(world.person("Stranger"))
    assert send(stranger, "POST", restore).status_code == 404
    assert send(client, "POST", restore).status_code == 200
    Project.objects.update(deleted_at=timezone.now() - timedelta(days=30, minutes=1))
    assert send(client, "POST", restore).status_code == 404


def test_an_address_is_given_only_once(world: World) -> None:
    world.draft()
    body = {"key": "hitze", "document": document()}
    assert codes(send(world.client(world.owner), "POST", world.url("/surveys"), body)) == {"address_taken"}
    assert Survey.objects.count() == 1


def test_the_list_of_surveys_counts_answers(world: World, visitor: Client) -> None:
    world.published()
    Visit(visitor).submit()
    world.draft("zweite")
    first, second = world.client(world.owner).get(world.url("/surveys")).json()
    assert (first["published"], first["answers"], first["waiting"]) == (1, 1, 1)
    assert (second["published"], second["answers"]) == (0, 0)


def test_a_project_shows_its_own_colours_and_name(world: World) -> None:
    client = world.client(world.owner)
    world.published()
    look = {"slanted": "wohl", "field": "#0e4a3b", "on_field": "#d8f26e"}
    body = {"name": "wohlOpti", "reviewers_may_download": True, "look": look}
    assert send(client, "PUT", world.url(), body).json()["look"] == look
    assert Client().get("/api/survey/hitze").json()["project"] == {"name": "wohlOpti", **look}


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"field": "#ffd21f", "on_field": "#ffffff"}, "too_little_contrast"),
        ({"slanted": "Opti"}, "not_the_beginning"),
        ({"slanted": "wohlOpti"}, "not_the_beginning"),
        ({"field": "red"}, "invalid"),
    ],
)
def test_a_look_that_cannot_be_read_is_refused(world: World, change: dict[str, str], code: str) -> None:
    body = {"name": "wohlOpti", "reviewers_may_download": True, "look": LOOK | change}
    reply = send(world.client(world.owner), "PUT", world.url(), body)
    assert reply.status_code == 422
    assert [problem["code"] for problem in reply.json()["problems"]] == [code]


def test_contrast_is_measured_by_the_international_rules() -> None:
    assert contrast("#ffffff", "#000000") == pytest.approx(21)
    assert contrast("#777777", "#ffffff") == pytest.approx(4.48, abs=0.01)
