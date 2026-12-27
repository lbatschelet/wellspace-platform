"""Contract B: who works on a project, and how people get in."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

import pytest
from authenticator import Device
from django.conf import settings
from django.db import connection
from django.test import Client
from django.utils import timezone

from tests.world import World, codes, send
from wellspace.accounts import contract as accounts
from wellspace.projects.models import Invitation, Membership


@pytest.mark.promise("B4")
def test_the_last_owner_stays(world: World) -> None:
    client, member = world.client(world.owner), world.url(f"/members/{world.owner.id}")
    for method, body in (("DELETE", None), ("PUT", {"role": "reviewer"})):
        assert codes(send(client, method, member, body)) == {"last_owner"}
    world.member("Otto", "owner")
    assert send(client, "DELETE", member).status_code == 204
    assert client.get(world.url()).status_code == 404


@pytest.mark.promise("B4")
@pytest.mark.django_db(transaction=True)
def test_two_owners_cannot_remove_each_other_at_the_same_moment() -> None:
    world = World()
    otto = world.member("Otto", "owner")
    both = Barrier(2)

    def remove(who: accounts.Person, other: accounts.Person) -> int:
        client = world.client(who)
        both.wait()
        try:
            return int(send(client, "DELETE", world.url(f"/members/{other.id}")).status_code)
        finally:
            connection.close()

    for _ in range(10):
        with ThreadPoolExecutor(2) as pool:
            replies = [pool.submit(remove, world.owner, otto), pool.submit(remove, otto, world.owner)]
            [reply.result() for reply in replies]
        assert Membership.objects.filter(role="owner").count() == 1
        for person in (world.owner, otto):
            Membership.objects.get_or_create(
                project_id=world.project.id, user_id=person.id, defaults={"role": "owner"}
            )


def test_a_reviewer_may_leave(world: World) -> None:
    rita = world.member("Rita", "reviewer")
    assert send(world.client(rita), "DELETE", world.url(f"/members/{rita.id}")).status_code == 204
    assert Membership.objects.count() == 1


@pytest.mark.promise("B11")
def test_joining_a_project_is_recorded(world: World, visitor: Client) -> None:
    join(visitor, invite(world, "rita@example.org"), "Rita")
    [latest, *_] = world.client(world.owner).get(world.url("/changes")).json()["items"]
    assert (latest["person"], latest["action"]) == ("Rita", "member.joined")


def invite(world: World, email: str, role: str = "reviewer") -> str:
    reply = send(world.client(world.owner), "POST", world.url("/invitations"), {"email": email, "role": role})
    return secret_of(reply)


def secret_of(reply: Any) -> str:
    """Behind the `#`, which no browser sends to a server. So it appears in no log."""
    link: str = reply.json()["link"]
    return urlsplit(link).fragment


def ask(client: Client, path: str, body: Any = None) -> Any:
    return send(client, "POST", f"/api/studio{path}", body)


def join(client: Client, secret: str, name: str, device: Device | None = None) -> Any:
    known = {"secret": secret, "name": name}
    question = ask(client, "/invitation/question", known).json()
    answer = (device or Device(settings.PUBLIC_URL)).make(question)
    return ask(client, "/invitation/newcomer", {**known, "answer": answer})


def enter(client: Client, device: Device) -> Any:
    return ask(client, "/login", {"answer": device.use(ask(client, "/login/question").json())})


@pytest.mark.promise("B12")
def test_an_invitation_works_once(world: World, visitor: Client) -> None:
    secret = invite(world, "Rita@Example.org")
    assert ask(visitor, "/invitation", {"secret": secret}).json() == {
        "email": "rita@example.org",
        "project": "Zürich",
        "invited_by": "Olga",
        "has_account": False,
    }
    assert secret not in str(list(Invitation.objects.values()))
    assert join(visitor, secret, " Rita ").json()["person"]["can_create_projects"] is False
    assert visitor.get(world.url()).json()["role"] == "reviewer"
    assert visitor.get("/api/studio/session").json()["person"]["name"] == "Rita"
    assert ask(Client(), "/invitation/question", {"secret": secret, "name": "Eve"}).status_code == 404


@pytest.mark.promise("B12")
def test_an_invitation_expires(world: World, visitor: Client) -> None:
    secret = invite(world, "rita@example.org")
    Invitation.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert ask(visitor, "/invitation", {"secret": secret}).status_code == 404


@pytest.mark.promise("B12")
def test_an_invitation_for_an_existing_account_needs_its_owner(world: World, visitor: Client) -> None:
    secret = {"secret": invite(world, "rita@example.org")}
    rita = world.person("Rita")
    assert ask(visitor, "/invitation", secret).json()["has_account"] is True
    assert ask(visitor, "/invitation/member", secret).status_code == 401
    assert codes(ask(world.client(world.person("Eve")), "/invitation/member", secret)) == {"other_account"}
    client = world.client(rita)
    assert ask(client, "/invitation/member", secret).json()["person"]["name"] == "Rita"
    assert client.get(world.url()).status_code == 200


def test_only_administrators_invite_to_the_platform(world: World, visitor: Client) -> None:
    client = world.client(world.owner)
    assert ask(client, "/invitations", {"email": "new@example.org"}).status_code == 403
    accounts.make_administrator(world.owner)
    secret = secret_of(ask(client, "/invitations", {"email": "new@example.org"}))
    assert join(visitor, secret, "Nina").json()["person"]["can_create_projects"]
    assert ask(visitor, "/projects", {"name": "Neu"}).status_code == 201


@pytest.mark.promise("B13")
def test_a_passkey_opens_the_studio_until_somebody_signs_out(world: World, visitor: Client) -> None:
    device = Device(settings.PUBLIC_URL)
    join(visitor, invite(world, "rita@example.org"), "Rita", device)
    ask(visitor, "/logout")
    assert visitor.get("/api/studio/projects").status_code == 401
    assert codes(enter(visitor, Device(settings.PUBLIC_URL))) == {"wrong_passkey"}
    assert visitor.get("/api/studio/session").json() == {"person": None}
    assert enter(visitor, device).json()["person"]["name"] == "Rita"
    assert visitor.get("/api/studio/projects").status_code == 200


@pytest.mark.promise("B13")
def test_people_look_after_their_own_passkeys(world: World, visitor: Client) -> None:
    first, second = Device(settings.PUBLIC_URL), Device(settings.PUBLIC_URL)
    join(visitor, invite(world, "rita@example.org"), "Rita", first)
    question = ask(visitor, "/passkeys/question").json()
    assert ask(visitor, "/passkeys", {"answer": second.make(question)}).status_code == 204
    old, new = visitor.get("/api/studio/passkeys").json()
    assert (old["used_at"], new["used_at"]) == (None, None)
    stranger = world.client(world.owner)
    assert send(stranger, "DELETE", f"/api/studio/passkeys/{old['id']}").status_code == 404
    assert send(visitor, "DELETE", f"/api/studio/passkeys/{old['id']}").status_code == 204
    assert codes(send(visitor, "DELETE", f"/api/studio/passkeys/{new['id']}")) == {"last_passkey"}
    assert codes(enter(visitor, first)) == {"wrong_passkey"}
    assert enter(visitor, second).status_code == 200
    [left] = visitor.get("/api/studio/passkeys").json()
    assert left["used_at"]


@pytest.mark.promise("B14")
def test_an_administrator_lets_somebody_in_again(world: World, visitor: Client) -> None:
    rita, link = world.person("Rita"), f"/accounts/{world.owner.id}/link"
    signed_in = world.client(rita)
    assert ask(world.client(world.owner), link).status_code == 403
    accounts.make_administrator(world.owner)
    client = world.client(world.owner)
    assert ask(client, f"/accounts/{uuid4()}/link").status_code == 404
    secret = {"secret": secret_of(ask(client, f"/accounts/{rita.id}/link"))}
    assert ask(visitor, "/access", secret).json()["name"] == "Rita"
    device = Device(settings.PUBLIC_URL)
    answer = device.make(ask(visitor, "/access/question", secret).json())
    assert signed_in.get("/api/studio/projects").status_code == 200
    assert ask(visitor, "/access/passkey", {**secret, "answer": answer}).json()["person"]["name"] == "Rita"
    assert visitor.get("/api/studio/projects").status_code == 200
    assert signed_in.get("/api/studio/projects").status_code == 401
    assert ask(Client(), "/access", secret).status_code == 404


@pytest.mark.promise("B14")
def test_an_administrator_switches_accounts_off_and_on(world: World) -> None:
    rita, client = world.person("Rita"), world.client(world.owner)
    signed_in, off = world.client(rita), {"is_active": False}
    url = f"/api/studio/accounts/{rita.id}"
    assert client.get("/api/studio/accounts").status_code == 403
    assert send(client, "PUT", url, off).status_code == 403
    accounts.make_administrator(world.owner)
    assert send(client, "PUT", url, off).status_code == 204
    assert signed_in.get("/api/studio/projects").status_code == 401
    listed = {p["name"]: p["is_active"] for p in client.get("/api/studio/accounts").json()}
    assert listed == {"Olga": True, "Rita": False}
    assert send(client, "PUT", url, {"is_active": True}).status_code == 204
    assert world.client(rita).get("/api/studio/projects").status_code == 200
    own = f"/api/studio/accounts/{world.owner.id}"
    assert codes(send(client, "PUT", own, off)) == {"own_account"}


@pytest.mark.parametrize("path", ["/login/question", "/login", "/invitation", "/access/passkey"])
def test_the_entrance_too_is_only_for_our_own_pages(world: World, path: str) -> None:
    assert ask(Client(enforce_csrf_checks=True), path, {}).status_code == 403
