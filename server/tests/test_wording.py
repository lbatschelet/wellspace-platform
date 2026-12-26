"""What the survey app says: brought along, changed for all, changed by a project."""

import pytest
from django.apps import apps
from django.core.management.sql import emit_post_migrate_signal
from django.db.models.signals import post_migrate

from tests.world import World
from wellspace.accounts import contract as accounts
from wellspace.common.errors import ConflictError, NotAllowedError, RefusedError
from wellspace.common.schema import Text
from wellspace.projects import contract as projects
from wellspace.wording import contract as wording
from wellspace.wording import start
from wellspace.wording.models import ProjectText, StandardText

SAVE = wording.START["save"]


def new(text: str, before: str = "", key: str = "save", language: str = "de") -> wording.NewText:
    return wording.NewText(key=key, language=language, before=before, text=text)


@pytest.fixture
def admin(world: World) -> accounts.Person:
    return accounts.make_administrator(world.owner)


def said(world: World, key: str = "save") -> Text:
    return wording.of_project(world.project.id)[key]


def entry(entries: list[wording.Entry], key: str = "save") -> wording.Entry:
    return next(entry for entry in entries if entry.key == key)


@pytest.mark.promise("P1")
def test_a_project_goes_before_the_administrators_and_they_before_the_start(
    world: World, admin: accounts.Person
) -> None:
    assert said(world) == SAVE
    wording.change_for_all(admin, [new(" Senden ")])
    assert said(world) == SAVE | {"de": "Senden"}
    wording.change_for_project(world.access, [new("Los"), new("Trametter", language="rm")])
    assert said(world) == SAVE | {"de": "Los", "rm": "Trametter"}
    assert entry(wording.for_all(admin)) == wording.Entry("save", SAVE, {"de": "Senden"})
    own = {"de": "Los", "rm": "Trametter"}
    assert entry(wording.for_project(world.access)) == wording.Entry("save", SAVE | {"de": "Senden"}, own)

    wording.change_for_project(world.access, [new("  ", before="Los")])
    assert said(world)["de"] == "Senden"
    wording.change_for_all(admin, [new("", before="Senden")])
    assert said(world)["de"] == SAVE["de"]
    assert [entry.key for entry in wording.for_all(admin)] == list(wording.START)


@pytest.mark.promise("P1")
def test_a_project_hears_nothing_of_another(world: World) -> None:
    wording.change_for_project(world.access, [new("Los")])
    other = projects.create(world.owner, "Second")
    assert wording.of_project(other.project.id)["save"] == SAVE
    assert entry(wording.for_project(other)).own == {}


@pytest.mark.promise("P2")
def test_an_update_brings_better_texts_and_keeps_what_people_wrote(
    world: World, admin: accounts.Person, monkeypatch: pytest.MonkeyPatch
) -> None:
    wording.change_for_all(admin, [new("Senden")])
    StandardText.objects.filter(key="next").delete()
    monkeypatch.setitem(start.START, "save", {"de": "Schicken", "en": "Submit"})
    start.put_in_place()
    assert said(world) == SAVE | {"de": "Senden", "en": "Submit"}
    assert said(world, "next") == wording.START["next"]


@pytest.mark.promise("P2")
@pytest.mark.django_db
def test_the_texts_come_with_every_change_of_the_database() -> None:
    app = apps.get_app_config("wording")
    post_migrate.disconnect(start.put_in_place, sender=app)
    app.ready()
    StandardText.objects.all().delete()
    emit_post_migrate_signal(verbosity=0, interactive=False, db="default")
    assert StandardText.objects.count() == sum(len(texts) for texts in wording.START.values())


def test_a_text_of_an_older_version_is_not_said_any_more(world: World) -> None:
    StandardText.objects.create(key="gone", language="de", start="Weg")
    assert "gone" not in wording.of_project(world.project.id)


@pytest.mark.promise("P3")
def test_who_may_change_which_texts(world: World, admin: accounts.Person) -> None:
    rita = projects.access(world.member("Rita", "reviewer"), world.project.id)
    assert entry(wording.for_project(rita)).usual == SAVE
    with pytest.raises(NotAllowedError):
        wording.change_for_project(rita, [new("Los")])
    with pytest.raises(NotAllowedError):
        wording.change_for_all(rita.person, [new("Los")])
    with pytest.raises(NotAllowedError):
        wording.for_all(rita.person)
    assert said(world) == SAVE
    wording.change_for_all(admin, [new("Los")])
    row = StandardText.objects.get(key="save", language="de")
    assert (row.changed_by, row.changed_at is not None) == (admin.id, True)


@pytest.mark.promise("P3")
def test_what_a_project_changes_is_recorded(world: World) -> None:
    wording.change_for_project(world.access, [new("Los"), new("Go", language="en")])
    wording.change_for_project(world.access, [new("Ab damit", before="Los")])
    last, first = projects.changes(world.access, slice(2))[0]
    assert (last.action, last.details) == ("words.changed", {"before": {"save.de": "Los"}})
    assert first.details == {"before": {"save.de": "", "save.en": ""}}


@pytest.mark.promise("P4")
def test_nothing_that_somebody_else_wrote_meanwhile_is_lost(world: World, admin: accounts.Person) -> None:
    wording.change_for_all(admin, [new("Senden")])
    wording.change_for_project(world.access, [new("Los")])
    with pytest.raises(ConflictError):
        wording.change_for_all(admin, [new("Next", key="next", language="en"), new("Schicken")])
    with pytest.raises(ConflictError):
        wording.change_for_project(world.access, [new("Schicken", before="Senden")])
    assert said(world)["de"] == "Los"
    assert entry(wording.for_all(admin), "next").own == {}


@pytest.mark.promise("P5")
def test_what_cannot_be_said_is_refused_with_everything_that_is_wrong(world: World) -> None:
    changes = [
        new("Weg", key="gone"),
        new("Frage {n}", key="questionOf"),
        new("Los {n}"),
        new("{total}: {n}", key="questionOf", language="en"),
        new("", key="questionOf", language="fr"),
    ]
    with pytest.raises(RefusedError) as refused:
        wording.change_for_project(world.access, changes)
    assert [(problem.code, problem.where) for problem in refused.value.problems] == [
        ("text_unknown", "gone.de"),
        ("gaps_changed", "questionOf.de"),
        ("gaps_changed", "save.de"),
    ]
    assert "“{n} {total}”" in refused.value.problems[1].message
    assert not ProjectText.objects.exists()
    wording.change_for_project(world.access, changes[3:])
    assert said(world, "questionOf")["en"] == "{total}: {n}"


@pytest.mark.promise("P6")
def test_missing_translations_are_counted_and_said_in_another_language() -> None:
    words = {
        "save": {"de": "Los", "rm": "Trametter"},
        "next": {"de": "Weiter"},
        "back": {"fr": "Retour"},
    }
    assert [wording.untranslated(words, language) for language in ("de", "rm", "de-CH", "sq")] == [1, 2, 1, 3]
    swiss = {"save": {"de": "Los", "de-CH": "Ab"}}
    assert wording.spoken(swiss, ["de-CH", "de-AT"], "de") == {"save": {"de-CH": "Ab", "de-AT": "Los"}}
    assert wording.spoken(words, ["rm", "de-CH"], "de") == {
        "save": {"rm": "Trametter", "de-CH": "Los"},
        "next": {"rm": "Weiter", "de-CH": "Weiter"},
        "back": {"rm": "Back", "de-CH": "Back"},
    }


@pytest.mark.promise("P7")
def test_erasing_removes_the_texts_of_one_project_and_no_other(world: World) -> None:
    other = projects.create(world.owner, "Second")
    wording.change_for_project(world.access, [new("Los")])
    wording.change_for_project(other, [new("Ab")])
    wording.erase(world.project.id)
    assert said(world) == SAVE
    assert wording.of_project(other.project.id)["save"]["de"] == "Ab"
