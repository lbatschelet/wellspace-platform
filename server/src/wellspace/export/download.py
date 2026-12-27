"""The download: one row per submission, one row per question, and a codebook, packed in a ZIP file."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, tzinfo
from itertools import chain
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from wellspace.answers import contract as answers
from wellspace.common.errors import NotAllowedError
from wellspace.export import archive, attached, codebook, table
from wellspace.places import contract as places
from wellspace.projects import contract as projects
from wellspace.surveys import contract as surveys

if TYPE_CHECKING:
    from collections.abc import Iterator
    from uuid import UUID

    from wellspace.answers.contract import Answer, Shelf, Submission
    from wellspace.places.contract import Shade
    from wellspace.projects.contract import Access
    from wellspace.questiontypes.contract import Cell, Question
    from wellspace.surveys.contract import Survey, SurveyDocument, Version

# Goes up when a column is renamed, removed or changes its meaning.
FORMAT = 1
SWISS_TIME = ZoneInfo("Europe/Zurich")
_NO_VALUE: dict[str, Cell] = {"": None}

SHADE = (
    "Computed for the spot at the time the answer was saved, as if the sky was clear. Not what the person "
    "felt. sun, house (in the shade of a house), tree (in the shade of a tree, counted as if it had leaves "
    "all year), uncertain (a step to the side changes the result), low_sun (sun lower than 10 degrees), "
    "night, or unknown (no laser scan of the place)"
)
BASE_COLUMNS = {
    "format": "Version of this file format",
    "selection": "Which submissions this file contains: all, or only those with this status",
    "id": "The submission: one marker with its answers",
    "visit_id": "Random number of the visit. Several submissions of one visit share it",
    "survey_key": "Web address of the survey",
    "survey_version": "Published version the participant saw",
    "place_version": "Version of the 3D place the participant saw",
    "language": "Language of the survey app when the visit began",
    "station_key": "Station the visit began at, empty if none",
    "questionnaire_key": "Questionnaire that was shown",
    "lv95_e": "East in LV95, metres",
    "lv95_n": "North in LV95, metres",
    "ln02_h": "Height in LN02, metres above sea level",
    "floor_key": "Floor the marker was set on, empty if the survey has none",
    "created_at_utc": "Time the answer was saved, UTC",
    "created_at_swiss": "The same time in Switzerland",
    "approval": "Whether other participants may see it: waiting, approved or rejected",
    "set_aside": "1 if a project owner set it aside from the analysis, otherwise 0",
    "set_aside_reason": "Why it was set aside",
    "shade": SHADE,
    "shade_share": "Part of the spots within 2 metres that lay in the shade, from 0 to 1",
    "sun_height": "Height of the sun above the horizon, degrees",
    "shade_scan_year": "Year in which houses and trees were measured",
}
STATES = "not_shown, skipped (shown but not answered), untouched (slider left alone) or answered"
QUESTION_COLUMNS = {
    "position": "Place of the question in the questionnaire as shown, starting at 1",
    "question_key": "The question",
    "question_type": "Type of the question",
    "question": "Wording in the survey's default language",
    "state": STATES,
    "part": "Part of the answer, for questions with several parts",
    "value": "The answer",
}


@dataclass(frozen=True, slots=True)
class File:
    name: str
    # To be sent once, piece by piece.
    content: Iterator[bytes]


@dataclass(frozen=True, slots=True)
class _Column:
    question: str
    part: str

    @property
    def name(self) -> str:
        return f"answer__{self.question}" + (f"__{self.part}" if self.part else "")


class _Export:
    def __init__(self, who: Access, survey: Survey, shelf: Shelf) -> None:
        self.survey = survey
        self.shelf = shelf
        # Answers first: if somebody publishes meanwhile, their version is read as well.
        self.submissions = answers.submissions(who, survey.id, shelf)
        self.versions = {version.id: version for version in surveys.versions(who, survey.id)}
        self.places = places.versions({version.place for version in self.versions.values()})
        self.shades = self._shades()
        self.questions = self._questions()

    def _shades(self) -> dict[UUID, Shade]:
        """All of one place together: its heights are read only once."""
        groups: dict[UUID, list[Submission]] = {}
        for submission in self.submissions:
            groups.setdefault(self.version(submission).place, []).append(submission)
        found: dict[UUID, Shade] = {}
        for place, group in groups.items():
            found |= places.shades(place, {s.id: (s.position, s.created_at) for s in group})
        return found

    def _questions(self) -> dict[str, list[str]]:
        """Every question ever published with all parts it ever had, in order of first appearance."""
        found: dict[str, list[str]] = {}
        for version in self.versions.values():
            for question in version.document.questions:
                parts = found.setdefault(question.key, [])
                parts += [part for part in question.columns() if part not in parts]
        return found

    def version(self, submission: Submission) -> Version:
        return self.versions[submission.version]

    def document(self, submission: Submission) -> SurveyDocument:
        return self.version(submission).document

    def base(self, submission: Submission) -> list[Cell]:
        version, shade = self.version(submission), self.shades[submission.id]
        return [
            FORMAT,
            self.shelf,
            str(submission.id),
            str(submission.visit),
            self.survey.key,
            version.number,
            self.places[version.place].number,
            submission.language,
            submission.station,
            submission.questionnaire,
            submission.position.e,
            submission.position.n,
            submission.position.h,
            submission.floor,
            _time(submission.created_at, UTC),
            _time(submission.created_at, SWISS_TIME),
            submission.approval,
            int(submission.set_aside is not None),
            submission.set_aside or "",
            shade.kind,
            None if shade.share is None else round(shade.share, 2),
            round(shade.sun_height, 1),
            shade.scanned,
        ]

    def per_submission(self) -> bytes:
        columns = [_Column(key, part) for key, parts in self.questions.items() for part in parts]
        names = [name for key in self.questions for name in self._names(key, columns)]
        rows = (self.base(s) + self._wide(s) for s in self.submissions)
        return table.write([*BASE_COLUMNS, *names], rows)

    @staticmethod
    def _names(key: str, columns: list[_Column]) -> list[str]:
        return [f"answer__{key}__state", *(column.name for column in columns if column.question == key)]

    def _wide(self, submission: Submission) -> list[Cell]:
        given = {answer.question: answer for answer in submission.answers}
        cells: list[Cell] = []
        for key, parts in self.questions.items():
            answer = given.get(key)
            values = _parts(self.document(submission).question(key), answer)
            cells += [answer.state if answer else "not_shown", *(values.get(part) for part in parts)]
        return cells

    def per_question(self) -> bytes:
        rows = (row for submission in self.submissions for row in self._long(submission))
        return table.write([*BASE_COLUMNS, *QUESTION_COLUMNS], rows)

    def _long(self, submission: Submission) -> list[list[Cell]]:
        document, base = self.document(submission), self.base(submission)
        questions = {question.key: question for question in document.questions}
        given = {answer.question: answer for answer in submission.answers}
        rows: list[list[Cell]] = []
        for position, shown in enumerate(submission.shown, start=1):
            question, answer = questions[shown.question], given[shown.question]
            wording = question.label.get(document.default_language, "")
            values: dict[str, Cell] = {p: v for p, v in _parts(question, answer).items() if v is not None}
            for part, value in (values or _NO_VALUE).items():
                rows.append(
                    [*base, position, question.key, question.type, wording, answer.state, part, value]
                )
        return rows

    def codebook(self) -> bytes:
        columns = {**BASE_COLUMNS, **QUESTION_COLUMNS}
        for key, parts in self.questions.items():
            columns[f"answer__{key}__state"] = f"Question “{key}”: {STATES}"
            for part in parts:
                columns[_Column(key, part).name] = f"Question “{key}”: the answer" + (
                    f", part “{part}”" if part else ""
                )
        return codebook.write(columns, list(self.versions.values()), self.places)


def _time(moment: datetime, zone: tzinfo) -> str:
    return moment.astimezone(zone).isoformat(timespec="seconds")


def _parts(question: Question | None, answer: Answer | None) -> dict[str, Cell]:
    if question is None or answer is None or answer.state != "answered":
        return {}
    return dict(zip(question.columns(), question.cells(answer.value), strict=True))


def download(who: Access, survey_id: UUID, shelf: Shelf = "all", *, with_files: bool = False) -> File:
    """A download of only part of the answers says so in its name and in every row.

    Pictures and voices tell more about people than numbers do, so only owners get them, and only if they ask.
    """
    if not who.may_download:
        raise NotAllowedError
    if with_files:
        who.require_owner()
    survey = surveys.get(who, survey_id)
    export = _Export(who, survey, shelf)
    name = f"wellspace-{survey.key}" + ("" if shelf == "all" else f"-only-{shelf}")
    # Written before anything is sent: then a mistake is still an error message and not half a file, and
    # nothing has to be read from the database when the request is over and the project closed.
    files: list[archive.Part] = [
        (f"{name}-submissions.csv", [export.per_submission()]),
        (f"{name}-answers.csv", [export.per_question()]),
        (f"{name}-codebook.csv", [export.codebook()]),
    ]
    parts: Iterator[archive.Part] = iter(files)
    if with_files:
        parts = chain(files, attached.parts(name, _with_their_files(export.submissions, shelf)))
    projects.record(who, "answers.downloaded", survey.key, {"selection": shelf, "files": with_files})
    return File(f"{name}.zip", archive.stream(parts))


def _with_their_files(submissions: list[Submission], shelf: Shelf) -> list[UUID]:
    """Files of answers that were set aside come only with a download of just those."""
    return [entry.id for entry in submissions if shelf == "set_aside" or entry.set_aside is None]
