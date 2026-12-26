"""Contract B: who works on a project, and how people get in."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from django.db import connection
from django.test import Client
from django.utils import timezone

from tests.world import PASSWORD, World, codes, send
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
    url = f"/api/studio/invitations/{invite(world, 'rita@example.org')}"
    send(visitor, "POST", url, {"name": "Rita", "password": PASSWORD})
    [latest, *_] = world.client(world.owner).get(world.url("/changes")).json()["items"]
    assert (latest["person"], latest["action"]) == ("Rita", "member.joined")


def invite(world: World, email: str, role: str = "reviewer") -> str:
    reply = send(world.client(world.owner), "POST", world.url("/invitations"), {"email": email, "role": role})
    secret: str = reply.json()["link"].rsplit("/", 1)[1]
    return secret


@pytest.mark.promise("B12")
def test_an_invitation_works_once(world: World, visitor: Client) -> None:
    secret = invite(world, "Rita@Example.org")
    url = f"/api/studio/invitations/{secret}"
    assert visitor.get(url).json() == {
        "email": "rita@example.org",
        "project": "Zürich",
        "invited_by": "Olga",
        "has_account": False,
    }
    assert secret not in str(list(Invitation.objects.values()))
    weak = send(visitor, "POST", url, {"name": "Rita", "password": "short"})
    assert codes(weak) == {"weak_password"}
    reply = send(visitor, "POST", url, {"name": "Rita", "password": PASSWORD})
    assert reply.json()["person"]["can_create_projects"] is False
    assert visitor.get(world.url()).json()["role"] == "reviewer"
    assert send(Client(), "POST", url, {"name": "Eve", "password": PASSWORD}).status_code == 404


@pytest.mark.promise("B12")
def test_an_invitation_expires(world: World, visitor: Client) -> None:
    secret = invite(world, "rita@example.org")
    Invitation.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert visitor.get(f"/api/studio/invitations/{secret}").status_code == 404


@pytest.mark.promise("B12")
def test_an_invitation_for_an_existing_account_needs_its_password(world: World, visitor: Client) -> None:
    world.person("Rita")
    url = f"/api/studio/invitations/{invite(world, 'rita@example.org')}"
    assert codes(send(visitor, "POST", url, {"password": "something else"})) == {"wrong_password"}
    assert send(visitor, "POST", url, {"password": PASSWORD}).status_code == 200


def test_only_administrators_invite_to_the_platform(world: World, visitor: Client) -> None:
    client, url = world.client(world.owner), "/api/studio/invitations"
    assert send(client, "POST", url, {"email": "new@example.org"}).status_code == 403
    accounts.make_administrator(world.owner)
    link = send(client, "POST", url, {"email": "new@example.org"}).json()["link"]
    accept = f"{url}/{link.rsplit('/', 1)[1]}"
    person = send(visitor, "POST", accept, {"name": "Nina", "password": PASSWORD}).json()["person"]
    assert person["can_create_projects"]
    assert send(visitor, "POST", "/api/studio/projects", {"name": "Neu"}).status_code == 201


def test_login_logout_and_a_new_password(world: World, visitor: Client) -> None:
    def login(password: str) -> int:
        body = {"email": "OLGA@example.org", "password": password}
        return int(send(visitor, "POST", "/api/studio/login", body).status_code)

    assert visitor.get("/api/studio/session").json() == {"person": None}
    assert login("wrong") == 422
    assert login(PASSWORD) == 200
    assert visitor.get("/api/studio/session").json()["person"]["name"] == "Olga"
    new = "another long password"
    assert codes(send(visitor, "POST", "/api/studio/password", {"old": "x", "new": new})) == {
        "wrong_password"
    }
    elsewhere = world.client(world.owner)
    assert send(visitor, "POST", "/api/studio/password", {"old": PASSWORD, "new": new}).status_code == 204
    assert visitor.get("/api/studio/projects").status_code == 200
    assert elsewhere.get("/api/studio/projects").status_code == 401
    send(visitor, "POST", "/api/studio/logout")
    assert visitor.get("/api/studio/projects").status_code == 401
    assert (login(PASSWORD), login(new)) == (422, 200)
