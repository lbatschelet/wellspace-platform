"""The entrance to the studio, and who has an account.

Every passkey takes two requests: `…/question` gives what the browser hands to the device, and the next one
brings the device's answer.
"""

from __future__ import annotations

from uuid import UUID

from django.http import HttpRequest
from django.middleware.csrf import get_token
from ninja import Router, Status

from wellspace.accounts import contract as accounts
from wellspace.common.errors import refuse
from wellspace.projects import contract as projects
from wellspace.web import account_schemas as s
from wellspace.web import guard, links
from wellspace.web.schemas import IssuedOut

entrance = Router(tags=["entrance"], auth=guard.entering)
router = Router(tags=["accounts"], auth=guard.signed_in)


def _session(person: accounts.Person | None) -> s.SessionOut:
    return s.SessionOut(person=s.PersonOut.of(person) if person else None)


def _enter(request: HttpRequest, person: accounts.Person) -> s.SessionOut:
    accounts.sign_in(request, person)
    return _session(person)


@entrance.get("/session", response=s.SessionOut, auth=None)
def session(request: HttpRequest) -> s.SessionOut:
    """Who is signed in. Also sets the cookie that protects later requests."""
    get_token(request)
    return _session(accounts.signed_in(request))


@entrance.post("/login/question", response=s.Question)
def ask_to_sign_in(request: HttpRequest) -> s.Question:
    return accounts.ask_to_sign_in(request)


@entrance.post("/login", response=s.SessionOut)
def login(request: HttpRequest, body: s.PasskeyIn) -> s.SessionOut:
    return _enter(request, accounts.owner_of(request, body.answer))


@entrance.post("/logout", response={204: None})
def logout(request: HttpRequest) -> Status[None]:
    accounts.sign_out(request)
    return Status(204, None)


@entrance.post("/invitation", response=s.InvitedOut)
def see_invitation(request: HttpRequest, body: s.SecretIn) -> s.InvitedOut:
    invitation = projects.invited(body.secret)
    return s.InvitedOut(
        email=invitation.email,
        project=invitation.project,
        invited_by=invitation.invited_by,
        has_account=accounts.find(invitation.email) is not None,
    )


@entrance.post("/invitation/question", response=s.Question)
def ask_newcomer(request: HttpRequest, body: s.NewcomerIn) -> s.Question:
    return accounts.ask_newcomer(request, projects.invited(body.secret).email, body.name)


@entrance.post("/invitation/newcomer", response=s.SessionOut)
def join_as_newcomer(request: HttpRequest, body: s.NewcomerPasskeyIn) -> s.SessionOut:
    passkey = accounts.check_new(request, body.answer)
    return _enter(request, projects.accept_as_newcomer(body.secret, name=body.name, passkey=passkey))


@router.post("/invitation/member", response=s.SessionOut)
def join(request: HttpRequest, body: s.SecretIn) -> s.SessionOut:
    """For somebody who has an account and is signed in."""
    return _session(projects.accept(body.secret, guard.person(request)))


@entrance.post("/access", response=s.PersonOut)
def see_link(request: HttpRequest, body: s.SecretIn) -> s.PersonOut:
    return s.PersonOut.of(accounts.link_for(body.secret))


@entrance.post("/access/question", response=s.Question)
def ask_with_link(request: HttpRequest, body: s.SecretIn) -> s.Question:
    return accounts.ask_person(request, accounts.link_for(body.secret))


@entrance.post("/access/passkey", response=s.SessionOut)
def use_link(request: HttpRequest, body: s.SecretPasskeyIn) -> s.SessionOut:
    return _enter(request, accounts.use_link(body.secret, accounts.check_new(request, body.answer)))


@router.get("/passkeys", response=list[s.PasskeyOut])
def list_passkeys(request: HttpRequest) -> list[s.PasskeyOut]:
    keys = accounts.keys(guard.person(request))
    return [s.PasskeyOut(id=key.id, created_at=key.created_at, used_at=key.used_at) for key in keys]


@router.post("/passkeys/question", response=s.Question)
def ask_for_another(request: HttpRequest) -> s.Question:
    return accounts.ask_person(request, guard.person(request))


@router.post("/passkeys", response={204: None})
def add_passkey(request: HttpRequest, body: s.PasskeyIn) -> Status[None]:
    accounts.add_key(guard.person(request), accounts.check_new(request, body.answer))
    return Status(204, None)


@router.delete("/passkeys/{passkey}", response={204: None})
def remove_passkey(request: HttpRequest, passkey: UUID) -> Status[None]:
    accounts.remove_key(guard.person(request), passkey)
    return Status(204, None)


@router.get("/accounts", response=list[s.PersonOut])
def list_accounts(request: HttpRequest) -> list[s.PersonOut]:
    guard.administrator(request)
    return [s.PersonOut.of(person) for person in accounts.everybody()]


@router.post("/accounts/{account}/link", response={201: IssuedOut})
def make_link(request: HttpRequest, account: UUID) -> Status[IssuedOut]:
    """For somebody who lost their passkey. Whoever has the link gets into the account."""
    guard.administrator(request)
    link = accounts.new_link(account)
    return Status(201, IssuedOut(link=links.access(link.secret), expires_at=link.expires_at))


@router.put("/accounts/{account}", response={204: None})
def switch_account(request: HttpRequest, account: UUID, body: s.SwitchIn) -> Status[None]:
    if guard.administrator(request).id == account:
        raise refuse("own_account", "You cannot switch off your own account.")
    accounts.switch(account, on=body.is_active)
    return Status(204, None)
