"""Contract H: what the projects promise the rest of the server. See contracts/modules.yaml."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.utils import timezone
from pytest_django import DjangoAssertNumQueries

from tests.world import World, new_key
from wellspace.accounts import contract as accounts
from wellspace.common.errors import NotAllowedError, NotFoundError, RefusedError
from wellspace.projects import contract as projects
from wellspace.projects import models

pytestmark = pytest.mark.django_db
LOOK = projects.Look(slanted="", field="#2166ac", on_field="#ffffff")
OWNER, REVIEWER = projects.Role.OWNER, projects.Role.REVIEWER


def member(world: World, name: str, role: projects.Role) -> projects.Access:
    return projects.access(world.member(name, role), world.project.id)


def codes(work: Callable[[], object]) -> list[str]:
    with pytest.raises(RefusedError) as refused:
        work()
    return [problem.code for problem in refused.value.problems]


def actions(who: projects.Access) -> list[str]:
    return [change.action for change in projects.changes(who, slice(0, 100))[0]]


@pytest.mark.promise("H1")
def test_a_project_exists_for_its_members_only(world: World) -> None:
    rita, eve = member(world, "Rita", REVIEWER), world.person("Eve")
    assert (rita.project, rita.role) == (world.project, REVIEWER)
    assert projects.of(rita.person) == [rita]
    assert projects.of(eve) == []
    for project in (world.project.id, uuid4()):
        with pytest.raises(NotFoundError):
            projects.access(eve, project)


def test_somebodys_projects_come_newest_first(world: World) -> None:
    second = projects.create(world.owner, "Second")
    assert projects.of(world.owner) == [second, world.access]


@pytest.mark.promise("H1")
def test_only_who_may_start_projects_gets_one() -> None:
    nina = accounts.create("nina@example.org", "Nina", None, can_create_projects=False)
    with pytest.raises(NotAllowedError):
        projects.create(nina, "Mine")
    assert not models.Project.objects.exists()


@pytest.mark.promise("H2")
def test_reviewers_change_nothing_and_may_leave(world: World) -> None:
    rita = member(world, "Rita", REVIEWER)
    invitation = projects.invite(world.access, "new@example.org", REVIEWER)
    [waiting] = projects.invitations(world.access)
    before = actions(world.access)
    refused: list[Callable[[], object]] = [
        lambda: projects.change(rita, name="Mine", reviewers_may_download=True, look=LOOK),
        lambda: projects.delete(rita),
        lambda: projects.set_role(rita, rita.person.id, OWNER),
        lambda: projects.set_role(rita, world.owner.id, None),
        lambda: projects.invite(rita, "eve@example.org", OWNER),
        lambda: projects.invitations(rita),
        lambda: projects.withdraw(rita, waiting.id),
    ]
    for work in refused:
        with pytest.raises(NotAllowedError):
            work()
    assert actions(world.access) == before
    assert projects.invited(invitation.secret).email == "new@example.org"
    projects.set_role(rita, rita.person.id, None)
    assert projects.of(rita.person) == []


@pytest.mark.promise("H2")
def test_owners_decide_whether_reviewers_download(world: World) -> None:
    rita = member(world, "Rita", REVIEWER)
    assert rita.may_download
    changed = projects.change(world.access, name="Zürich", reviewers_may_download=False, look=LOOK)
    assert changed.may_download
    assert not projects.access(rita.person, world.project.id).may_download


@pytest.mark.promise("H3")
def test_the_last_owner_neither_leaves_nor_becomes_reviewer(world: World) -> None:
    olga = world.owner.id
    assert codes(lambda: projects.set_role(world.access, olga, None)) == ["last_owner"]
    assert codes(lambda: projects.set_role(world.access, olga, REVIEWER)) == ["last_owner"]
    otto = member(world, "Otto", REVIEWER)
    projects.set_role(world.access, otto.person.id, OWNER)
    projects.set_role(world.access, world.owner.id, REVIEWER)
    assert [(m.person.name, m.role) for m in projects.members(otto)] == [("Olga", REVIEWER), ("Otto", OWNER)]
    with pytest.raises(NotFoundError):
        projects.set_role(projects.access(otto.person, world.project.id), uuid4(), OWNER)


@pytest.mark.promise("H3")
@pytest.mark.django_db(transaction=True)
def test_two_owners_who_remove_each_other_at_the_same_moment_leave_one() -> None:
    world = World()
    otto = member(world, "Otto", OWNER)
    both = Barrier(2)

    def remove(who: projects.Access, other: UUID) -> None:
        both.wait()
        try:
            projects.set_role(who, other, None)
        except RefusedError:
            pass
        finally:
            connection.close()

    for _ in range(10):
        with ThreadPoolExecutor(2) as pool:
            pool.submit(remove, world.access, otto.person.id)
            pool.submit(remove, otto, world.owner.id)
        assert models.Membership.objects.filter(role=OWNER).count() == 1
        for person in (world.owner, otto.person):
            models.Membership.objects.get_or_create(
                project_id=world.project.id, user_id=person.id, defaults={"role": OWNER}
            )


@pytest.mark.promise("H4")
def test_a_deleted_project_is_gone_for_everybody_and_comes_back_for_its_owners(world: World) -> None:
    rita = member(world, "Rita", REVIEWER)
    secret = projects.invite(world.access, "new@example.org", REVIEWER).secret
    projects.delete(world.access)
    assert projects.of(world.owner) == projects.of(rita.person) == []
    with pytest.raises(NotFoundError):
        projects.access(world.owner, world.project.id)
    with pytest.raises(NotFoundError):
        projects.find(world.project.id)
    with pytest.raises(NotFoundError):
        projects.invited(secret)
    [gone] = projects.deleted(world.owner)
    assert (gone.id, gone.name) == (world.project.id, "Zürich")
    assert timezone.now() - gone.at < timedelta(minutes=1)
    assert projects.deleted(rita.person) == []
    with pytest.raises(NotFoundError):
        projects.restore(rita.person, world.project.id)
    assert projects.restore(world.owner, world.project.id) == world.access
    assert projects.find(world.project.id) == world.project
    assert actions(world.access)[:2] == ["project.restored", "project.deleted"]


@pytest.mark.promise("H4")
def test_after_30_days_a_project_is_due_to_be_erased(world: World) -> None:
    projects.delete(world.access)
    models.Project.objects.update(deleted_at=timezone.now() - timedelta(days=29, hours=23))
    assert projects.expired() == []
    models.Project.objects.update(deleted_at=timezone.now() - timedelta(days=30))
    assert projects.expired() == [world.project.id]
    assert projects.deleted(world.owner) == []
    with pytest.raises(NotFoundError):
        projects.restore(world.owner, world.project.id)


@pytest.mark.promise("H4")
def test_a_project_that_is_not_deleted_cannot_be_erased(world: World) -> None:
    projects.erase(world.project.id)
    assert projects.find(world.project.id) == world.project


@pytest.mark.promise("H5")
def test_a_look_says_everything_that_is_wrong_with_it(world: World) -> None:
    def change(name: str, **look: str) -> projects.Access:
        colours = {"slanted": "", "field": "#2166ac", "on_field": "#ffffff"} | look
        return projects.change(
            world.access, name=name, reviewers_may_download=True, look=projects.Look(**colours)
        )

    assert codes(lambda: change("Hitze", slanted="Kälte", on_field="#2166ad")) == [
        "too_little_contrast",
        "not_the_beginning",
    ]
    assert codes(lambda: change("Hitze", slanted="Hitze")) == ["not_the_beginning"]
    # #767676 on white is the lightest grey that can be read, #777777 is not.
    assert codes(lambda: change("Hitze", field="#777777")) == ["too_little_contrast"]
    assert projects.find(world.project.id) == world.project
    changed = change("Hitze in Zürich", slanted="Hitze", field="#767676").project
    assert (changed.name, changed.look.slanted, changed.look.field) == ("Hitze in Zürich", "Hitze", "#767676")
    assert projects.find(world.project.id) == changed


@pytest.mark.promise("H6")
def test_the_record_says_who_changed_what_and_what_stood_there(world: World) -> None:
    otto = member(world, "Otto", OWNER)
    projects.change(world.access, name="First", reviewers_may_download=True, look=LOOK)
    # Otto has not seen the first change. The record still tells what really stood there.
    projects.change(otto, name="Second", reviewers_may_download=False, look=LOOK)
    [latest, before, *_], _ = projects.changes(world.access, slice(0, 100))
    assert (latest.person, latest.action, latest.subject) == ("Otto", "project.changed", "Second")
    assert latest.details["before"] == {
        "name": "First",
        "reviewers_may_download": True,
        "slanted": "",
        "field": "#2166ac",
        "on_field": "#ffffff",
    }
    assert latest.at > before.at
    assert before.person == "Olga"


@pytest.mark.promise("H6")
def test_everything_done_to_members_is_recorded(world: World) -> None:
    secret = projects.invite(world.access, "rita@example.org", REVIEWER).secret
    rita = projects.accept_as_newcomer(secret, name="Rita", passkey=new_key())
    projects.set_role(world.access, rita.id, OWNER)
    projects.set_role(world.access, rita.id, None)
    projects.invite(world.access, "eve@example.org", REVIEWER)
    projects.withdraw(world.access, projects.invitations(world.access)[0].id)
    entries, total = projects.changes(world.access, slice(0, 100))
    assert [(entry.person, entry.action, entry.subject) for entry in entries] == [
        ("Olga", "member.uninvited", "eve@example.org"),
        ("Olga", "member.invited", "eve@example.org"),
        ("Olga", "member.changed", str(rita.id)),
        ("Olga", "member.changed", str(rita.id)),
        ("Rita", "member.joined", "Rita"),
        ("Olga", "member.invited", "rita@example.org"),
        ("Olga", "project.created", "Zürich"),
    ]
    assert total == 7
    assert projects.changes(world.access, slice(5, 6)) == ([entries[5]], 7)


@pytest.mark.promise("H6")
def test_other_modules_record_with_the_same_proof(world: World) -> None:
    projects.record(world.access, "place.created", "x" * 400, {"retired": False})
    [entry], _ = projects.changes(world.access, slice(0, 1))
    assert (entry.person, entry.subject, entry.details) == ("Olga", "x" * 300, {"retired": False})


@pytest.mark.promise("H7")
def test_an_invitation_works_once_and_only_with_its_secret(world: World) -> None:
    issued = projects.invite(world.access, " Rita@Example.org", REVIEWER)
    [waiting] = projects.invitations(world.access)
    assert (waiting.email, waiting.role) == ("rita@example.org", REVIEWER)
    assert waiting.expires_at == issued.expires_at
    assert issued.secret not in str(list(models.Invitation.objects.values()))
    assert projects.invited(issued.secret) == projects.Invited("rita@example.org", "Zürich", "Olga")
    projects.accept_as_newcomer(issued.secret, name="Rita", passkey=new_key())
    assert projects.invitations(world.access) == []
    for secret in (issued.secret, "guessed", str(waiting.id)):
        with pytest.raises(NotFoundError):
            projects.invited(secret)
        with pytest.raises(NotFoundError):
            projects.accept_as_newcomer(secret, name="Eve", passkey=new_key())
        with pytest.raises(NotFoundError):
            projects.accept(secret, world.owner)


@pytest.mark.promise("H7")
def test_an_invitation_ends_after_seven_days_or_when_it_is_withdrawn(world: World) -> None:
    issued = projects.invite(world.access, "rita@example.org", REVIEWER)
    assert timedelta(days=6, hours=23) < issued.expires_at - timezone.now() <= timedelta(days=7)
    [waiting] = projects.invitations(world.access)
    projects.withdraw(world.access, waiting.id)
    late = projects.invite(world.access, "rita@example.org", REVIEWER)
    models.Invitation.objects.update(expires_at=timezone.now())
    assert projects.invitations(world.access) == []
    for secret in (issued.secret, late.secret):
        with pytest.raises(NotFoundError):
            projects.accept_as_newcomer(secret, name="Rita", passkey=new_key())
    with pytest.raises(NotFoundError):
        projects.withdraw(world.access, waiting.id)


@pytest.mark.promise("H8")
def test_an_owner_invited_as_reviewer_stays_owner(world: World) -> None:
    secret = projects.invite(world.access, world.owner.email, REVIEWER).secret
    assert codes(lambda: projects.accept(secret, world.person("Eve"))) == ["other_account"]
    assert codes(lambda: projects.accept_as_newcomer(secret, name="Eve", passkey=new_key())) == [
        "email_taken"
    ]
    assert projects.accept(secret, world.owner) == world.owner
    assert projects.access(world.owner, world.project.id).role is OWNER


@pytest.mark.promise("H8")
def test_an_invitation_to_a_project_gives_no_right_to_start_others(world: World) -> None:
    secret = projects.invite(world.access, "rita@example.org", OWNER).secret
    rita = projects.accept_as_newcomer(secret, name="Rita", passkey=new_key())
    assert not rita.can_create_projects
    assert projects.access(rita, world.project.id).role is OWNER


@pytest.mark.promise("H8")
def test_only_administrators_invite_to_the_platform(world: World) -> None:
    with pytest.raises(NotAllowedError):
        projects.invite_to_platform(world.owner, "nina@example.org")
    administrator = accounts.make_administrator(world.owner)
    secret = projects.invite_to_platform(administrator, "nina@example.org").secret
    assert projects.invited(secret) == projects.Invited("nina@example.org", None, "Olga")
    nina = projects.accept_as_newcomer(secret, name="Nina", passkey=new_key())
    assert (nina.can_create_projects, nina.is_administrator) == (True, False)
    assert projects.of(nina) == []


@pytest.mark.promise("H8")
def test_somebody_with_an_account_may_start_projects_after_an_invitation_to_the_platform(
    world: World,
) -> None:
    rita = accounts.create("rita@example.org", "Rita", None, can_create_projects=False)
    secret = projects.invite_to_platform(accounts.make_administrator(world.owner), rita.email).secret
    assert projects.accept(secret, rita).can_create_projects
    assert accounts.find(rita.email) != rita


@pytest.mark.promise("H9")
def test_long_lists_ask_the_database_as_often_as_short_ones(
    world: World, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    for name in ("Rita", "Otto", "Eve"):
        projects.record(member(world, name, REVIEWER), "place.created")
        projects.create(world.owner, name)
    with django_assert_num_queries(1):
        assert len(projects.of(world.owner)) == 4
    with django_assert_num_queries(2):
        assert [entry.person.name for entry in projects.members(world.access)] == [
            "Eve",
            "Olga",
            "Otto",
            "Rita",
        ]
    with django_assert_num_queries(3):
        assert {entry.person for entry in projects.changes(world.access, slice(0, 100))[0]} == {
            "Olga",
            "Rita",
            "Otto",
            "Eve",
        }
