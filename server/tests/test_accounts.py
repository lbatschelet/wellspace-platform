"""Contract G: what the accounts promise the rest of the server. See contracts/modules.yaml."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import fields, replace
from datetime import timedelta
from threading import Barrier
from typing import Any
from uuid import uuid4

import pytest
from authenticator import Device, text
from django.conf import settings
from django.contrib.sessions.backends.db import SessionStore
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.http import HttpRequest
from django.test import RequestFactory
from django.utils import timezone
from pytest_django import DjangoAssertNumQueries

from tests.world import new_key
from wellspace.accounts import contract as accounts
from wellspace.accounts.models import AccessLink, Passkey, User
from wellspace.common.errors import NotFoundError, RefusedError

HERE = settings.PUBLIC_URL
pytestmark = pytest.mark.django_db


def person(email: str = "olga@example.org", *, can_create_projects: bool = False) -> accounts.Person:
    return accounts.create(email, " Olga ", None, can_create_projects=can_create_projects)


def browser() -> HttpRequest:
    """A request of somebody who is not signed in."""
    request = RequestFactory().get("/")
    request.session = SessionStore()
    return request


def next_request(earlier: HttpRequest) -> HttpRequest:
    """The same browser asks again."""
    request = RequestFactory().get("/")
    request.session = SessionStore(earlier.session.session_key)
    return request


def codes(work: Callable[[], object]) -> set[str]:
    with pytest.raises(RefusedError) as refused:
        work()
    return {problem.code for problem in refused.value.problems}


def newcomer(device: Device, request: HttpRequest | None = None) -> accounts.Person:
    """Somebody who sets up a passkey on this device, and gets an account with it."""
    request = request or browser()
    question = accounts.ask_newcomer(request, "olga@example.org", "Olga")
    passkey = accounts.check_new(request, device.make(question))
    return accounts.create("olga@example.org", "Olga", passkey, can_create_projects=False)


def enter(device: Device) -> accounts.Person:
    request = browser()
    return accounts.owner_of(request, device.use(accounts.ask_to_sign_in(request)))


@pytest.mark.promise("G1")
@pytest.mark.parametrize("written", ["olga@example.org", " Olga@Example.ORG "])
def test_an_email_belongs_to_one_account_however_it_is_written(written: str) -> None:
    olga = person()
    assert accounts.find(written) == olga
    with pytest.raises(RefusedError) as refused:
        person(written)
    assert [(problem.code, problem.where) for problem in refused.value.problems] == [("email_taken", "email")]
    # Nor does a passkey for one account change it into another.
    with pytest.raises(RefusedError):
        accounts.create("otto@example.org", "Otto", new_key(olga.id))
    assert accounts.everybody() == [olga]


@pytest.mark.promise("G2")
def test_only_the_passkey_of_an_account_opens_it() -> None:
    device = Device(HERE)
    olga = newcomer(device)
    accounts.create("otto@example.org", "Otto", new_key(), can_create_projects=False)
    assert enter(device) == olga
    assert codes(lambda: enter(Device(HERE))) == {"wrong_passkey"}
    pretender = Device(HERE)
    pretender.id = device.id
    assert codes(lambda: enter(pretender)) == {"wrong_passkey"}


def test_looking_somebody_up_asks_the_database_once(
    django_assert_num_queries: DjangoAssertNumQueries,
) -> None:
    device, request = Device(HERE), browser()
    olga = newcomer(device)
    secret = accounts.new_link(olga.id).secret
    with django_assert_num_queries(1):
        accounts.link_for(secret)
    answer = device.use(accounts.ask_to_sign_in(request))
    # The second one writes down when the passkey was used.
    with django_assert_num_queries(2):
        accounts.owner_of(request, answer)


@pytest.mark.promise("G2")
def test_nothing_secret_is_stored_and_the_device_learns_who_it_is_for() -> None:
    request, device = browser(), Device(HERE)
    question = accounts.ask_newcomer(request, "olga@example.org", "")
    assert question["user"]["displayName"] == question["user"]["name"] == "olga@example.org"
    named = accounts.ask_newcomer(browser(), "olga@example.org", "Olga")
    assert (named["user"]["name"], named["user"]["displayName"]) == ("olga@example.org", "Olga")
    assert question["rp"] == {"name": "Wellspace", "id": "localhost"}
    assert question["authenticatorSelection"]["residentKey"] == "required"
    assert question["timeout"] == 300_000
    passkey = accounts.check_new(request, device.make(question))
    olga = accounts.create("olga@example.org", "Olga", passkey, can_create_projects=False)
    assert question["user"]["id"] == text(olga.id.bytes)
    assert Passkey.objects.get().user_id == olga.id
    assert accounts.ask_to_sign_in(browser())["timeout"] == 300_000


@pytest.mark.promise("G3")
@pytest.mark.parametrize("where", ["https://wellspace.example.com", "http://localhost:1234"])
def test_what_another_website_was_told_is_worth_nothing_here(where: str) -> None:
    device = Device(HERE)
    newcomer(device)
    device.origin = where
    assert codes(lambda: enter(device)) == {"wrong_passkey"}
    assert codes(lambda: newcomer(Device(where))) == {"wrong_passkey"}


@pytest.mark.promise("G3")
def test_a_device_that_did_not_check_who_holds_it_is_refused() -> None:
    device = Device(HERE)
    newcomer(device)
    device.flags = Device(HERE, verifies=False).flags
    assert codes(lambda: enter(device)) == {"wrong_passkey"}
    assert codes(lambda: newcomer(Device(HERE, verifies=False))) == {"wrong_passkey"}
    assert accounts.ask_to_sign_in(browser())["userVerification"] == "required"
    question = accounts.ask_newcomer(browser(), "x@example.org", "X")
    assert question["authenticatorSelection"]["userVerification"] == "required"


@pytest.mark.promise("G3")
def test_every_question_is_answered_once_and_within_minutes(monkeypatch: pytest.MonkeyPatch) -> None:
    device, request = Device(HERE), browser()
    newcomer(device)
    answer = device.use(accounts.ask_to_sign_in(request))
    accounts.owner_of(request, answer)
    assert codes(lambda: accounts.owner_of(request, answer)) == {"passkey_too_late"}

    def after(seconds: int) -> accounts.Person:
        times = [timezone.now().replace(microsecond=0)]
        with monkeypatch.context() as clock:
            clock.setattr("wellspace.accounts.ceremonies.timezone.now", lambda: times[-1])
            answer = device.use(accounts.ask_to_sign_in(request))
            times.append(times[0] + timedelta(seconds=seconds))
            return accounts.owner_of(request, answer)

    assert after(300) == accounts.find("olga@example.org")
    assert codes(lambda: after(301)) == {"passkey_too_late"}


@pytest.mark.promise("G3")
@pytest.mark.parametrize("answer", [{}, {"rawId": "x"}, {"rawId": "ü"}, {"rawId": None, "response": 3}])
def test_nonsense_is_refused(answer: dict[str, Any]) -> None:
    signing_in, new = browser(), browser()
    accounts.ask_to_sign_in(signing_in)
    accounts.ask_newcomer(new, "olga@example.org", "Olga")
    assert codes(lambda: accounts.owner_of(signing_in, answer)) == {"wrong_passkey"}
    assert codes(lambda: accounts.check_new(new, answer)) == {"wrong_passkey"}


@pytest.mark.promise("G3")
def test_the_answer_to_one_question_does_not_fit_another() -> None:
    request, device = browser(), Device(HERE)
    accounts.ask_to_sign_in(request)
    question = accounts.ask_newcomer(browser(), "olga@example.org", "Olga")
    assert codes(lambda: accounts.check_new(request, device.make(question))) == {"wrong_passkey"}


@pytest.mark.promise("G4")
def test_somebody_adds_passkeys_and_removes_all_but_the_last() -> None:
    first, second, request = Device(HERE), Device(HERE), browser()
    olga = newcomer(first)
    question = accounts.ask_person(request, olga)
    assert (question["user"]["name"], question["user"]["displayName"]) == (olga.email, "Olga")
    assert [known["id"] for known in question["excludeCredentials"]] == [text(first.id)]
    passkey = accounts.check_new(request, second.make(question))
    accounts.add_key(olga, passkey)
    assert codes(lambda: accounts.add_key(olga, passkey)) == {"passkey_known"}
    assert enter(first) == enter(second) == olga
    old, new = accounts.keys(olga)
    assert old.created_at < new.created_at
    assert old.used_at
    assert abs(timezone.now() - old.used_at) < timedelta(minutes=1)
    with pytest.raises(NotFoundError):
        accounts.remove_key(person("otto@example.org"), old.id)
    accounts.remove_key(olga, old.id)
    assert codes(lambda: enter(first)) == {"wrong_passkey"}
    assert codes(lambda: accounts.remove_key(olga, new.id)) == {"last_passkey"}
    assert enter(second) == olga


@pytest.mark.promise("G4")
def test_a_passkey_made_for_somebody_else_is_not_added() -> None:
    olga = person()
    assert codes(lambda: accounts.add_key(olga, new_key())) == {"wrong_passkey"}
    secret = accounts.new_link(olga.id).secret
    assert codes(lambda: accounts.use_link(secret, new_key())) == {"wrong_passkey"}
    assert not Passkey.objects.exists()
    assert accounts.link_for(secret) == olga


@pytest.mark.promise("G8")
def test_a_link_replaces_every_passkey_and_ends_every_session() -> None:
    lost, found, request = Device(HERE), Device(HERE), browser()
    olga = newcomer(lost)
    otto = person("otto@example.org")
    thief, other = browser(), browser()
    accounts.sign_in(thief, olga)
    accounts.sign_in(other, otto)
    thief.session.save()
    other.session.save()
    link = accounts.new_link(olga.id)
    assert enter(lost) == olga, "until the link is used, nothing changes"
    assert accounts.link_for(link.secret) == olga
    passkey = accounts.check_new(request, found.make(accounts.ask_person(request, olga)))
    assert accounts.use_link(link.secret, passkey) == olga
    assert codes(lambda: enter(lost)) == {"wrong_passkey"}
    assert enter(found) == olga
    assert accounts.signed_in(next_request(thief)) is None
    assert accounts.signed_in(next_request(other)) == otto
    with pytest.raises(NotFoundError):
        accounts.use_link(link.secret, passkey)


@pytest.mark.promise("G8")
@pytest.mark.django_db(transaction=True)
def test_a_link_used_twice_at_the_same_moment_works_once() -> None:
    olga, both = person(), Barrier(2)

    def use(secret: str) -> bool:
        both.wait()
        try:
            accounts.use_link(secret, new_key(olga.id))
        except NotFoundError:
            return False
        finally:
            connection.close()
        return True

    for _ in range(10):
        secret = accounts.new_link(olga.id).secret
        assert accounts.link_for(secret) == olga
        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(use, [secret, secret])) == [False, True]


@pytest.mark.promise("G8")
def test_a_link_works_for_a_day_and_only_the_newest() -> None:
    olga = person()
    first, second = accounts.new_link(olga.id), accounts.new_link(olga.id)
    assert timedelta(hours=23, minutes=59) < second.expires_at - timezone.now() <= timedelta(hours=24)
    assert len(second.secret) >= 40
    assert second.secret not in str(list(AccessLink.objects.values()))
    with pytest.raises(NotFoundError):
        accounts.link_for(first.secret)
    accounts.switch(olga.id, on=False)
    with pytest.raises(NotFoundError):
        accounts.link_for(second.secret)
    with pytest.raises(NotFoundError):
        accounts.new_link(olga.id)
    accounts.switch(olga.id, on=True)
    assert accounts.link_for(second.secret) == olga
    AccessLink.objects.update(expires_at=timezone.now())
    with pytest.raises(NotFoundError):
        accounts.use_link(second.secret, new_key(olga.id))


@pytest.mark.promise("G5")
def test_an_account_that_is_switched_off_is_shut_at_once_and_opens_again() -> None:
    device = Device(HERE)
    olga, request = newcomer(device), browser()
    accounts.sign_in(request, olga)
    request.session.save()
    assert accounts.signed_in(next_request(request)) == olga
    accounts.switch(olga.id, on=False)
    assert accounts.signed_in(next_request(request)) is None
    assert codes(lambda: enter(device)) == {"wrong_passkey"}
    assert accounts.find(olga.email) is None
    assert accounts.everybody() == [replace(olga, is_active=False)]
    accounts.switch(olga.id, on=True)
    assert accounts.signed_in(next_request(request)) is None, "the old session does not come back"
    assert enter(device) == olga
    with pytest.raises(NotFoundError):
        accounts.switch(uuid4(), on=False)


@pytest.mark.promise("G5")
def test_signing_out_ends_the_session() -> None:
    request = browser()
    accounts.sign_in(request, person())
    request.session.save()
    accounts.sign_out(request)
    assert accounts.signed_in(request) is None
    assert accounts.signed_in(next_request(request)) is None


@pytest.mark.promise("G5")
def test_accounts_from_before_there_were_passkeys_have_an_entrance_of_their_own() -> None:
    """The version before writes accounts without knowing the column."""
    with connection.cursor() as cursor:
        for number in range(2):
            cursor.execute(
                "INSERT INTO accounts_user (id, email, name, password, is_active, is_administrator, "
                "can_create_projects, created_at) VALUES (%s, %s, 'x', '', true, false, false, now())",
                [uuid4(), f"{number}@example.org"],
            )
    assert len(set(User.objects.values_list("entrance", flat=True))) == 2


@pytest.mark.promise("G2")
def test_passwords_from_before_there_were_passkeys_are_erased() -> None:
    olga = person()
    MigrationExecutor(connection).migrate([("accounts", "0002_passkeys")])
    with connection.cursor() as cursor:
        cursor.execute("UPDATE accounts_user SET password = 'argon2$a-trace'")
        MigrationExecutor(connection).migrate([("accounts", "0003_forget_passwords")])
        cursor.execute("SELECT password FROM accounts_user")
        assert cursor.fetchall() == [("",)]
    assert accounts.find(olga.email) == olga
    assert "password" not in {field.name for field in User._meta.get_fields()}


@pytest.mark.promise("G6")
def test_others_learn_who_somebody_is_and_nothing_that_opens_the_account() -> None:
    olga = person()
    assert (olga.email, olga.name) == ("olga@example.org", "Olga")
    assert (olga.is_administrator, olga.can_create_projects, olga.is_active) == (False, False, True)
    names = {field.name for field in fields(olga)}
    assert names == {"id", "email", "name", "is_administrator", "can_create_projects", "is_active"}
    accounts.add_key(olga, new_key(olga.id))
    [key] = accounts.keys(olga)
    assert {field.name for field in fields(key)} == {"id", "created_at", "used_at"}


def test_everybody_is_listed_by_name() -> None:
    for email, name in (("a@example.org", "Rita"), ("c@example.org", "Eve"), ("b@example.org", "Eve")):
        assert not accounts.create(email, name, None).can_create_projects
    assert [found.email[0] for found in accounts.everybody()] == ["b", "c", "a"]


@pytest.mark.promise("G6")
def test_people_are_looked_up_together(django_assert_num_queries: DjangoAssertNumQueries) -> None:
    olga, otto, gone = person(), person("otto@example.org"), uuid4()
    person("not-asked-for@example.org")
    accounts.switch(otto.id, on=False)
    with django_assert_num_queries(1):
        found = accounts.people({olga.id, otto.id, gone})
    assert found == {olga.id: olga, otto.id: replace(otto, is_active=False)}


@pytest.mark.promise("G7")
def test_rights_are_given_one_by_one() -> None:
    olga = person()
    allowed = accounts.allow_projects(olga)
    assert (allowed.can_create_projects, allowed.is_administrator) == (True, False)
    first = accounts.make_administrator(olga)
    assert (first.can_create_projects, first.is_administrator) == (True, True)
    assert accounts.find(olga.email) == first
    otto = accounts.make_administrator(person("otto@example.org"))
    assert (otto.can_create_projects, otto.is_administrator) == (True, True)
