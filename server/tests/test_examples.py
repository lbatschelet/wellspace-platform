"""The examples can be published as they are, and a test server keeps them up to date by itself."""

import json
import logging
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from django.core.management import call_command
from pytest_django.fixtures import Settings

from tests.world import BOUNDARY, World, document
from wellspace.config import demo_survey, environment, examples
from wellspace.places import contract as places
from wellspace.places.models import PlaceVersion, State
from wellspace.projects import contract as projects
from wellspace.surveys import contract as surveys
from wellspace.surveys.checks import problems
from wellspace.wording import contract as wording

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
FOLDERS = sorted(file.parent for file in EXAMPLES.glob("*/example.json"))


@pytest.mark.parametrize("folder", FOLDERS, ids=lambda folder: folder.name)
def test_the_surveys_of_an_example_can_be_published(folder: Path) -> None:
    example = json.loads((folder / "example.json").read_text())
    task = places.AreaTask.model_validate(example["import"])
    files = {file.name for file in folder.glob("*.json")} - {"example.json"}
    assert set(example["surveys"].values()) == files
    for name in files:
        content = {**json.loads((folder / name).read_text()), "place": str(uuid4())}
        assert (
            list(problems(surveys.SurveyDocument.model_validate(content), task.boundary, wording.START)) == []
        )


def test_every_slider_we_bring_along_has_21_steps() -> None:
    files = [file for folder in FOLDERS for file in folder.glob("*.json") if file.name != "example.json"]
    brought = [json.loads(file.read_text())["questions"] for file in files]
    brought.append(demo_survey.document(uuid4()).model_dump()["questions"])
    sliders = [question for questions in brought for question in questions if question["type"] == "slider"]
    assert len(sliders) > len(files)
    assert {round((one["max"] - one["min"]) / one["step"]) + 1 for one in sliders} == {21}


def test_a_setting_may_be_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("WELLSPACE_SOMETHING", raising=False)
    assert environment.optional("WELLSPACE_SOMETHING") == ""
    monkeypatch.setenv("WELLSPACE_SOMETHING", "here")
    assert environment.optional("WELLSPACE_SOMETHING") == "here"


def finish_import() -> None:
    """As the worker does it. What the place looks like does not matter here."""
    manifest = PlaceVersion.objects.filter(state=State.READY).values_list("manifest", flat=True)[0]
    working = PlaceVersion.objects.filter(state=State.WORKING)
    working.update(state=State.READY, manifest=manifest)


class Example:
    """One example in a folder of its own, on a platform whose account for examples is Olga's."""

    def __init__(self, world: World, folder: Path) -> None:
        self.world, self.folder = world, folder / "street"
        self.folder.mkdir()
        world.place()
        area = {"kind": "area", "source": "swisstopo", "boundary": BOUNDARY}
        example = {
            "project": "Example",
            "place": "Street",
            "import": area,
            "surveys": {"street": "survey.json"},
        }
        (self.folder / "example.json").write_text(json.dumps(example))
        self.write()

    def write(self, **changes: Any) -> None:
        (self.folder / "survey.json").write_text(json.dumps(document(**changes)))

    @property
    def projects(self) -> list[projects.Access]:
        return [who for who in projects.of(self.world.owner) if who.project.name == "Example"]

    @property
    def survey(self) -> surveys.Survey:
        [who] = self.projects
        [found] = surveys.of_project(who)
        return surveys.get(who, found.id)

    def published(self) -> surveys.Survey:
        """As after the first start, once the worker has cut out the street."""
        examples.renew()
        finish_import()
        examples.renew()
        return self.survey


@pytest.fixture
def example(db: None, settings: Settings, tmp_path: Path, caplog: pytest.LogCaptureFixture) -> Example:
    settings.EXAMPLES, settings.EXAMPLES_BY = tmp_path, "olga@example.org"
    settings.DATA = tmp_path / "data"
    caplog.set_level(logging.INFO)
    return Example(World(), tmp_path)


def test_an_example_is_created_once_its_place_is_ready(
    example: Example, caplog: pytest.LogCaptureFixture
) -> None:
    examples.renew()
    [who] = example.projects
    assert surveys.of_project(who) == []
    assert PlaceVersion.objects.get(state=State.WORKING).task["source"] == "swisstopo"
    examples.renew()
    assert PlaceVersion.objects.filter(state=State.WORKING).count() == 1
    # Waiting is nothing to warn of.
    assert caplog.text == ""
    finish_import()
    examples.renew()
    assert example.survey.open
    assert [version.number for version in example.survey.published] == [1]
    assert len(example.projects) == 1


def test_an_example_is_published_again_only_if_it_changed(example: Example) -> None:
    example.published()
    examples.renew()
    assert len(example.survey.published) == 1
    example.write(title={"de": "Neu", "en": "New"})
    examples.renew()
    assert example.survey.document.title["en"] == "New"
    assert [version.changed for version in example.survey.published] == [True, False]


def test_what_an_example_no_longer_has_is_retired(example: Example) -> None:
    example.published()
    questions = [question for question in document()["questions"] if question["key"] != "why"]
    slots = [{"kind": "fixed", "question": "mood"}]
    example.write(
        questions=questions, questionnaires=[{"key": "new", "slots": slots}],
        default_questionnaire="new", stations=[],
    )  # fmt: skip
    examples.renew()
    now = example.survey.document
    assert [(q.key, q.retired) for q in now.questions] == [
        ("mood", False), ("influence", False), ("note", False), ("why", True)
    ]  # fmt: skip
    assert [(q.key, q.retired) for q in now.questionnaires] == [("new", False), ("main", True)]
    assert [(s.key, s.retired) for s in now.stations] == [("bench", True)]
    assert len(example.survey.published) == 2
    examples.renew()
    assert len(example.survey.published) == 2


def test_a_survey_that_somebody_else_changed_stays_as_it_is(
    example: Example, caplog: pytest.LogCaptureFixture
) -> None:
    before = example.published()
    [who] = example.projects
    lea = example.world.person("Lea")
    projects.record(projects.Access(who.project, lea, projects.Role.OWNER), "survey.closed", "another")
    example.write(title={"de": "Neu", "en": "New"})
    examples.renew()
    assert len(example.survey.published) == 2
    projects.record(projects.Access(who.project, lea, projects.Role.OWNER), "survey.closed", "street")
    example.write(title=before.document.title)
    examples.renew()
    assert example.survey.document.title["en"] == "New"
    assert "Somebody changed the example street" in caplog.text


def test_a_deleted_example_does_not_come_back(example: Example) -> None:
    example.published()
    projects.delete(example.projects[0])
    examples.renew()
    assert example.projects == []


def test_an_example_that_is_refused_keeps_no_other_from_being_renewed(
    example: Example, caplog: pytest.LogCaptureFixture
) -> None:
    example.world.draft("street")
    other = example.folder.parent / "well"
    other.mkdir()
    for file in example.folder.iterdir():
        text = file.read_text().replace('"Example"', '"Other"').replace('"street"', '"other"')
        (other / file.name).write_text(text)
    examples.renew()
    finish_import()
    examples.renew()
    assert "The example street stays as it is" in caplog.text
    assert "already in use" in caplog.text
    assert surveys.for_participants("other").number == 1


@pytest.mark.parametrize(("account", "warns"), [("", False), ("nobody@example.org", True)])
def test_without_an_account_nothing_is_created(
    example: Example, settings: Settings, caplog: pytest.LogCaptureFixture, account: str, warns: bool
) -> None:
    settings.EXAMPLES_BY = account
    examples.renew()
    assert example.projects == []
    assert ("There is no account nobody@example.org" in caplog.text) == warns


@pytest.mark.django_db(transaction=True)
def test_the_caretaker_renews_the_examples_at_its_start_and_after_each_import(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    renewed: list[int] = []
    imports = iter([0, 0, 1, 0])
    monkeypatch.setattr(places, "collect_results", lambda: next(imports))
    monkeypatch.setattr(examples, "renew", lambda: renewed.append(1))

    def pause(_: float) -> None:
        seen.append(len(renewed))
        if len(seen) == 4:
            raise KeyboardInterrupt

    seen: list[int] = []
    monkeypatch.setattr("time.sleep", pause)
    with pytest.raises(KeyboardInterrupt):
        call_command("caretaker")
    assert seen == [1, 1, 2, 2]
