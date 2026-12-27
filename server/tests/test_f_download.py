"""Contract F: what the download promises."""

import csv
import io
import time
import zipfile
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pytest
from django.test import Client
from pytest_django import DjangoAssertNumQueries

from tests.skylines import build
from tests.world import BOUNDARY, INSIDE, Visit, World, document, fixed
from wellspace.answers import contract as answers
from wellspace.answers.models import Submission
from wellspace.common.database import erasing
from wellspace.common.errors import NotAllowedError
from wellspace.export.contract import download
from wellspace.projects import contract as projects
from wellspace.surveys import contract as surveys

Rows = list[dict[str, str]]


def unpack(world: World, survey: UUID, shelf: answers.Shelf = "all") -> dict[str, Rows]:
    content = b"".join(download(world.access, survey, shelf).content)
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        return {
            name.rsplit("-", 1)[1].removesuffix(".csv"): list(
                csv.DictReader(io.StringIO(archive.read(name).decode("utf-8-sig")))
            )
            for name in archive.namelist()
        }


@pytest.fixture
def survey(world: World, visitor: Client) -> UUID:
    survey = world.published(**fixed("mood", "why", "influence")).survey
    visit = Visit(visitor, station="bench", language="en")
    visit.submit(
        mood={"state": "untouched"}, why={"state": "answered", "value": {"options": [], "other": "Wind"}}
    )
    return survey


@pytest.mark.promise("F1")
def test_columns_are_stable(world: World, survey: UUID) -> None:
    files = unpack(world, survey)
    base = [
        "format", "selection", "id", "visit_id", "survey_key", "survey_version", "place_version", "language",
        "station_key", "questionnaire_key", "lv95_e", "lv95_n", "ln02_h", "floor_key",
        "created_at_utc", "created_at_swiss", "approval", "set_aside", "set_aside_reason",
        "shade", "shade_share", "sun_height", "shade_scan_year",
    ]  # fmt: skip
    assert list(files["submissions"][0]) == [
        *base,
        "answer__mood__state",
        "answer__mood",
        "answer__why__state",
        "answer__why",
        "answer__why__other",
        "answer__influence__state",
        "answer__influence__trees",
        "answer__note__state",
        "answer__note",
    ]
    question = ["position", "question_key", "question_type", "question", "state", "part", "value"]
    assert list(files["answers"][0]) == [*base, *question]
    assert files["submissions"][0]["format"] == "1"


@pytest.mark.promise("F2")
def test_the_four_states_can_be_told_apart(world: World, visitor: Client) -> None:
    survey = world.published(**fixed("mood", "why", "influence")).survey
    Visit(visitor).submit(mood={"state": "untouched"}, influence={"state": "skipped"})
    [row] = unpack(world, survey)["submissions"]
    states = {key: row[f"answer__{key}__state"] for key in ("mood", "why", "influence", "note")}
    assert states == {"mood": "untouched", "why": "answered", "influence": "skipped", "note": "not_shown"}
    assert row["answer__mood"] == row["answer__note"] == ""
    assert row["answer__why"] == "shade"


@pytest.mark.promise("F3", "F4")
def test_every_row_says_where_it_comes_from(world: World, survey: UUID) -> None:
    files = unpack(world, survey)
    [saved] = Submission.objects.all()
    expected = {
        "id": str(saved.pk),
        "visit_id": str(saved.visit_id),
        "survey_key": "hitze",
        "survey_version": "1",
        "place_version": "1",
        "language": "en",
        "station_key": "bench",
        "lv95_e": "2681250",
        "lv95_n": "1249250",
        "ln02_h": str(INSIDE["h"]),
    }
    for row in files["submissions"] + files["answers"]:
        assert expected.items() <= row.items()


def test_the_long_file_has_one_row_per_part(world: World, survey: UUID) -> None:
    rows = unpack(world, survey)["answers"]
    assert [(r["position"], r["question_key"], r["part"], r["value"]) for r in rows] == [
        ("1", "mood", "", ""),
        ("2", "why", "", "other"),
        ("2", "why", "other", "Wind"),
        ("3", "influence", "trees", "0.5"),
    ]
    assert rows[0]["question"] == "Wie fühlst du dich?"


@pytest.fixture
def clock_in_tokyo(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Whoever runs their own server may have set its clock to any zone."""
    with monkeypatch.context() as changed:
        changed.setenv("TZ", "Asia/Tokyo")
        time.tzset()
        yield
    time.tzset()


@pytest.mark.promise("F5")
def test_times_in_utc_and_swiss_time(world: World, survey: UUID, clock_in_tokyo: None) -> None:
    with erasing():
        Submission.objects.update(created_at=datetime(2027, 7, 1, 22, 30, tzinfo=UTC))
    [row] = unpack(world, survey)["submissions"]
    assert row["created_at_utc"] == "2027-07-01T22:30:00+00:00"
    assert row["created_at_swiss"] == "2027-07-02T00:30:00+02:00"


@pytest.mark.promise("F11")
def test_every_row_says_if_the_spot_lay_in_the_sun(world: World, survey: UUID, visitor: Client) -> None:
    """A wall stands 8 m south of all answers. At noon in July it is too low to matter, in winter not."""
    place = surveys.versions(world.access, survey)[0].place
    west, south = INSIDE["e"] - 50, INSIDE["n"] - 50
    build(place, west, south, {(e, 42): 10 for e in range(100)}, INSIDE["h"])
    for _ in range(3):
        Visit(visitor).submit()
    moments = [
        datetime(2027, 7, 1, 11, 30, tzinfo=UTC),
        datetime(2027, 9, 13, 11, 30, tzinfo=UTC),
        datetime(2027, 12, 21, 11, 30, tzinfo=UTC),
        datetime(2027, 12, 21, 23, 30, tzinfo=UTC),
    ]
    for submission, moment in zip(Submission.objects.order_by("created_at"), moments, strict=True):
        with erasing():
            Submission.objects.filter(pk=submission.pk).update(created_at=moment)
    files = unpack(world, survey)
    columns = ("shade", "shade_share", "sun_height", "shade_scan_year")
    expected = [
        ("sun", "0", "65.7", "2024"),
        ("uncertain", "0.76", "46.4", "2024"),
        ("house", "1", "19.2", "2024"),
        ("night", "", "-66", "2024"),
    ]
    assert [tuple(row[name] for name in columns) for row in files["submissions"]] == expected
    assert {tuple(row[name] for name in columns) for row in files["answers"]} == set(expected)


@pytest.mark.promise("F11")
def test_without_a_laser_scan_nobody_can_tell(world: World, survey: UUID) -> None:
    with erasing():
        Submission.objects.update(created_at=datetime(2027, 7, 1, 11, 30, tzinfo=UTC))
    [row] = unpack(world, survey)["submissions"]
    assert (row["shade"], row["shade_share"], row["shade_scan_year"]) == ("unknown", "", "")
    assert row["sun_height"] == "65.7"


@pytest.mark.promise("F11")
def test_answers_count_for_the_houses_they_were_given_between(
    world: World, survey: UUID, visitor: Client
) -> None:
    """The place is imported again, and now there is a scan of it. The answer before knows none."""
    draft = surveys.get(world.access, survey)
    bigger = [*BOUNDARY[:2], (2_681_400.0, 1_249_400.0), BOUNDARY[3]]
    assert draft.document.place
    later = world.new_place_version(draft.document.place, bigger)
    build(later, INSIDE["e"] - 50, INSIDE["n"] - 50, {}, INSIDE["h"])
    surveys.publish(world.access, survey, draft.revision)
    Visit(visitor).submit()
    with erasing():
        Submission.objects.update(created_at=datetime(2027, 7, 1, 11, 30, tzinfo=UTC))
    rows = unpack(world, survey)["submissions"]
    assert {(row["place_version"], row["shade"]) for row in rows} == {("1", "unknown"), ("2", "sun")}


@pytest.mark.promise("F6")
def test_answers_set_aside_are_marked(world: World, survey: UUID, visitor: Client) -> None:
    Visit(visitor).submit()
    first = Submission.objects.order_by("created_at")[0]
    answers.set_aside(world.access, survey, [first.pk], "Testlauf")
    rows = unpack(world, survey)["submissions"]
    assert [(row["set_aside"], row["set_aside_reason"]) for row in rows] == [("1", "Testlauf"), ("0", "")]


@pytest.mark.promise("F7")
def test_the_codebook_holds_the_wording_of_every_version(world: World, survey: UUID) -> None:
    new = document(
        place=surveys.get(world.access, survey).document.place, **fixed("mood", "why", "influence")
    )
    new["questions"][0]["label"]["de"] = "Wie geht es dir?"
    saved = surveys.save_draft(world.access, survey, 1, surveys.SurveyDocument.model_validate(new))
    surveys.publish(world.access, saved.id, saved.revision)
    rows = unpack(world, survey)["codebook"]
    wording = {
        row["survey_version"]: row["text"]
        for row in rows
        if (row["item"], row["part"], row["language"]) == ("question mood", "label", "de")
    }
    assert wording == {"1": "Wie fühlst du dich?", "2": "Wie geht es dir?"}
    assert {
        "item": "question why",
        "part": "option shade",
        "language": "en",
        "text": "Shade",
    }.items() <= next(
        row for row in rows if row["part"] == "option shade" and row["language"] == "en"
    ).items()


@pytest.mark.promise("F1", "F7")
def test_the_codebook_explains_every_column(world: World, survey: UUID) -> None:
    files = unpack(world, survey)
    explained = {
        row["item"].removeprefix("column ") for row in files["codebook"] if row["survey_version"] == ""
    }
    assert explained == {*files["submissions"][0], *files["answers"][0]}


@pytest.mark.promise("F8")
def test_the_same_data_gives_the_same_file(world: World, survey: UUID, visitor: Client) -> None:
    for _ in range(10):
        Visit(visitor).submit()
    first, second = (b"".join(download(world.access, survey).content) for _ in range(2))
    assert first == second
    # The time of the download would show only if a second passed in between.
    with zipfile.ZipFile(io.BytesIO(first)) as archive:
        assert {entry.date_time for entry in archive.infolist()} == {(1980, 1, 1, 0, 0, 0)}


@pytest.mark.promise("F9")
@pytest.mark.parametrize("text", ["=1+1", "+41 79", "-3", "@SUM(A1)", "\uff1d1+1", "Zürich, „schön“\n=x"])
def test_no_answer_runs_as_a_formula(world: World, visitor: Client, text: str) -> None:
    survey = world.published(**fixed("note")).survey
    Visit(visitor).submit(note={"state": "answered", "value": text})
    content = b"".join(download(world.access, survey).content)
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        raw = archive.read("wellspace-hitze-submissions.csv")
    assert raw.startswith(b"\xef\xbb\xbf")
    [row] = unpack(world, survey)["submissions"]
    assert row["answer__note"].removeprefix("'") == text
    assert row["answer__note"][0] not in "=+-@\uff1d"


@pytest.mark.promise("F10")
def test_a_filtered_download_says_so(world: World, survey: UUID, visitor: Client) -> None:
    name = download(world.access, survey, "approved").name
    assert name == "wellspace-hitze-only-approved.zip"
    assert unpack(world, survey, "approved")["submissions"] == []
    answers.decide(world.access, survey, [Submission.objects.get().pk], "approved")
    Visit(visitor).submit()
    [row] = unpack(world, survey, "approved")["submissions"]
    assert row["selection"] == "approved"


def test_withdrawn_answers_are_gone(world: World, survey: UUID, visitor: Client) -> None:
    visit = Visit(visitor)
    visit.submit()
    visit.withdraw()
    assert len(unpack(world, survey)["submissions"]) == 1


@pytest.mark.promise("B3", "X1")
def test_reviewers_download_unless_switched_off(world: World, survey: UUID) -> None:
    rita = world.member("Rita", "reviewer")
    download(projects.access(rita, world.project.id), survey)
    recorded, _ = projects.changes(world.access, slice(0, 1))
    assert [(change.person, change.action) for change in recorded] == [("Rita", "answers.downloaded")]
    projects.change(world.access, name="x", reviewers_may_download=False, look=world.project.look)
    with pytest.raises(NotAllowedError):
        download(projects.access(rita, world.project.id), survey)


@pytest.mark.promise("X3")
def test_a_download_asks_the_database_a_fixed_number_of_times(
    world: World, survey: UUID, visitor: Client, django_assert_max_num_queries: Any
) -> None:
    for _ in range(20):
        Visit(visitor).submit()
    with django_assert_max_num_queries(14):
        download(world.access, survey)


@pytest.mark.promise("X2")
def test_a_download_is_whole_although_somebody_publishes_meanwhile(
    world: World, survey: UUID, visitor: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    def meanwhile(who: projects.Access, survey_id: UUID) -> list[surveys.Version]:
        found = versions(who, survey_id)
        monkeypatch.setattr(surveys, "versions", versions)
        surveys.publish(who, survey_id, 1)
        Visit(visitor).submit()
        return found

    versions = surveys.versions
    monkeypatch.setattr(surveys, "versions", meanwhile)
    assert [row["survey_version"] for row in unpack(world, survey)["submissions"]] == ["1"]
    assert [row["survey_version"] for row in unpack(world, survey)["submissions"]] == ["1", "2"]


@pytest.mark.promise("X4")
def test_the_browser_gets_the_file_in_pieces(
    world: World, survey: UUID, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    reply: Any = world.client(world.owner).get(world.url(f"/surveys/{survey}/download"))
    assert reply.streaming
    assert reply["Content-Type"] == "application/zip"
    assert reply["Content-Disposition"] == 'attachment; filename="wellspace-hitze.zip"'
    assert reply["Cache-Control"] == "no-store"
    # The project is closed again by now, so nothing may be missing from the database.
    with django_assert_num_queries(0):
        pieces = list(reply.streaming_content)
    assert len(pieces) > 3
    assert b"".join(pieces) == b"".join(download(world.access, survey).content)
