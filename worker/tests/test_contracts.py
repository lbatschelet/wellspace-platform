import copy
from typing import Any

import pytest
from jsonschema import ValidationError

from wellspace_worker import contracts

ORIGIN = {"e": 2681250.0, "n": 1249250.0, "h": 402.0}
BOUNDARY = [[2681200.0, 1249200.0], [2681300.0, 1249200.0], [2681300.0, 1249300.0]]
PLACE: dict[str, Any] = {
    "format": 1,
    "origin": ORIGIN,
    "boundary": BOUNDARY,
    "extent": {"min": ORIGIN, "max": {**ORIGIN, "h": 460.0}},
    "tileset": "tileset.json",
    "credits": [{"text": "© swisstopo", "url": "https://www.swisstopo.admin.ch", "data_date": "2025-06-01"}],
    "start_view": {"target": ORIGIN, "distance": 200, "bearing": 0},
    "floors": [],
    "size": {"first_view_bytes": 1000, "total_bytes": 2000},
}
AREA = {
    "format": 1,
    "id": "0b0f3c56-7e0e-4c5c-9d0e-0a5a6c0f2f11",
    "task": {"kind": "area", "source": "swisstopo", "boundary": BOUNDARY},
}


def test_examples_follow_the_contract() -> None:
    contracts.check("place", PLACE)
    contracts.check("job", AREA)


@pytest.mark.parametrize("field", ["origin", "boundary", "credits", "size"])
def test_a_place_without_an_essential_part_is_refused(field: str) -> None:
    place = copy.deepcopy(PLACE)
    del place[field]
    with pytest.raises(ValidationError):
        contracts.check("place", place)


@pytest.mark.parametrize("outcome", ["refused", "failed"])
def test_a_job_that_did_not_finish_must_say_why(outcome: str) -> None:
    result = {"format": 1, "job": AREA["id"], "outcome": outcome, "problems": [], "report": {}}
    with pytest.raises(ValidationError):
        contracts.check("job-result", result)
    contracts.check(
        "job-result", {**result, "problems": [{"code": "too_large", "message": "Make the area smaller."}]}
    )
