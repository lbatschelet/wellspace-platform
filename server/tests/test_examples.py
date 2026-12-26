"""The examples can be published as they are."""

import json
import runpy
from pathlib import Path
from uuid import uuid4

import pytest

from wellspace.surveys.checks import problems
from wellspace.surveys.document import SurveyDocument
from wellspace.wording import contract as wording

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


@pytest.mark.parametrize("file", sorted(EXAMPLES.glob("*/*.json")), ids=lambda file: file.stem)
def test_an_example_survey_can_be_published(file: Path) -> None:
    boundary = [tuple(point) for point in runpy.run_path(str(file.parent / "create.py"))["BOUNDARY"]]
    document = SurveyDocument.model_validate({**json.loads(file.read_text()), "place": str(uuid4())})
    assert list(problems(document, boundary, wording.START)) == []


@pytest.mark.parametrize("creates", sorted(EXAMPLES.glob("*/create.py")), ids=lambda file: file.parent.name)
def test_every_example_survey_is_created(creates: Path) -> None:
    created = runpy.run_path(str(creates))["SURVEYS"].values()
    assert sorted(created) == sorted(file.name for file in creates.parent.glob("*.json"))
