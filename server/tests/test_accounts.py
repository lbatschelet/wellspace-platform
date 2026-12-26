"""Contract G: what the accounts promise the rest of the server. See contracts/modules.yaml."""

from collections.abc import Callable
from dataclasses import fields
from uuid import uuid4

import pytest
from django.contrib.auth.hashers import check_password
from django.contrib.sessions.backends.db import SessionStore
from django.http import HttpRequest
from django.test import RequestFactory
from pytest_django import DjangoAssertNumQueries

from wellspace.accounts import contract as accounts
from wellspace.accounts.models import User
from wellspace.common.errors import RefusedError

PASSWORD = "a long enough password"
pytestmark = pytest.mark.django_db


def person(email: str = "olga@example.org", *, can_create_projects: bool = False) -> accounts.Person:
    return accounts.create(email, " Olga ", PASSWORD, can_create_projects=can_create_projects)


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


@pytest.mark.promise("G1")
@pytest.mark.parametrize("written", ["olga@example.org", " Olga@Example.ORG "])
def test_an_email_belongs_to_one_account_however_it_is_written(written: str) -> None:
    olga = person()
    assert accounts.find(written) == olga
    assert codes(lambda: person(written)) == {"email_taken"}
    assert User.objects.count() == 1


@pytest.mark.promise("G2")
def test_only_the_right_password_opens_an_account() -> None:
    olga = person()
    assert accounts.check_login("OLGA@example.org", PASSWORD) == olga
    assert accounts.check_login("olga@example.org", "wrong") is None
    assert accounts.check_login("nobody@example.org", PASSWORD) is None


@pytest.mark.promise("G2")
def test_an_unknown_email_takes_as_much_work_as_a_wrong_password(monkeypatch: pytest.MonkeyPatch) -> None:
    """Otherwise the time would tell who has an account."""
    person()
    checked = []

    def counting(password: str, encoded: str) -> bool:
        checked.append(encoded.split("$", maxsplit=1)[0])
        return check_password(password, encoded)

    monkeypatch.setattr("wellspace.accounts.services.check_password", counting)
    accounts.check_login("olga@example.org", "wrong")
    accounts.check_login("nobody@example.org", "wrong")
    assert len(checked) == 2
    assert checked[0] == checked[1]


@pytest.mark.promise("G3")
def test_a_weak_password_is_refused_with_every_reason() -> None:
    """Too short, and one of the most common."""
    with pytest.raises(RefusedError) as refused:
        accounts.create("olga@example.org", "Olga", "12345", can_create_projects=False)
    assert [problem.code for problem in refused.value.problems] == ["weak_password"] * 2
    assert {problem.where for problem in refused.value.problems} == {"password"}
    assert not User.objects.exists()


@pytest.mark.promise("G4")
def test_a_new_password_needs_the_old_one_and_ends_all_other_sessions() -> None:
    olga = person()
    here, elsewhere = browser(), browser()
    accounts.sign_in(here, olga)
    accounts.sign_in(elsewhere, olga)
    elsewhere.session.save()
    with pytest.raises(RefusedError) as refused:
        accounts.change_password(here, "wrong", "another long password")
    assert [(problem.code, problem.where) for problem in refused.value.problems] == [
        ("wrong_password", "old")
    ]
    assert codes(lambda: accounts.change_password(here, PASSWORD, "short")) == {"weak_password"}
    accounts.change_password(here, PASSWORD, "another long password")
    here.session.save()
    assert accounts.signed_in(next_request(here)) == olga
    assert accounts.signed_in(next_request(elsewhere)) is None
    assert accounts.check_login(olga.email, PASSWORD) is None
    assert accounts.check_login(olga.email, "another long password") == olga


@pytest.mark.promise("G4")
def test_nobody_changes_a_password_without_being_signed_in() -> None:
    person()
    assert codes(lambda: accounts.change_password(browser(), PASSWORD, "another long password")) == {
        "wrong_password"
    }


@pytest.mark.promise("G5")
def test_an_account_that_is_switched_off_is_shut_at_once() -> None:
    olga = person()
    request = browser()
    accounts.sign_in(request, olga)
    request.session.save()
    assert accounts.signed_in(next_request(request)) == olga
    User.objects.update(is_active=False)
    assert accounts.signed_in(next_request(request)) is None
    assert accounts.check_login(olga.email, PASSWORD) is None
    assert accounts.find(olga.email) is None


@pytest.mark.promise("G5")
def test_signing_out_ends_the_session() -> None:
    request = browser()
    accounts.sign_in(request, person())
    request.session.save()
    accounts.sign_out(request)
    assert accounts.signed_in(request) is None
    assert accounts.signed_in(next_request(request)) is None


@pytest.mark.promise("G6")
def test_others_learn_who_somebody_is_and_nothing_of_the_password() -> None:
    olga = person()
    assert (olga.email, olga.name) == ("olga@example.org", "Olga")
    assert (olga.is_administrator, olga.can_create_projects) == (False, False)
    assert {field.name for field in fields(olga)} == {
        "id",
        "email",
        "name",
        "is_administrator",
        "can_create_projects",
    }


@pytest.mark.promise("G6")
def test_people_are_looked_up_together(django_assert_num_queries: DjangoAssertNumQueries) -> None:
    olga, otto, gone = person(), person("otto@example.org"), uuid4()
    person("not-asked-for@example.org")
    User.objects.filter(pk=otto.id).update(is_active=False)
    with django_assert_num_queries(1):
        found = accounts.people({olga.id, otto.id, gone})
    assert found == {olga.id: olga, otto.id: otto}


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
