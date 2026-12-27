"""Problems and ideas that people report. Promises: contracts/modules.yaml, M, and contracts/promises.yaml."""

from collections.abc import Callable
from typing import Any
from uuid import uuid4

import pytest
from django.test import Client
from pytest_django import DjangoAssertNumQueries

from tests.world import World, send
from wellspace.accounts import contract as accounts
from wellspace.common.errors import NotFoundError
from wellspace.common.models import Attempts
from wellspace.reports import contract as reports

pytestmark = pytest.mark.django_db
DETAILS = {
    "page": "/s/hitze",
    "browser": "Mozilla/5.0",
    "screen": "390 × 844",
    "language": "de",
    "version": "4be91b4",
}


def tell(text: str = "Es geht nicht.", **more: Any) -> None:
    body = {"kind": "problem", "text": text, "details": DETAILS, **more}
    reports.receive(reports.NewReport.model_validate(body))


def texts() -> list[str]:
    return [report.text for report in reports.everything()]


@pytest.mark.promise("M1")
def test_a_report_is_stored_as_it_was_sent() -> None:
    tell("  Der Knopf\x00 klemmt. ", contact="lea@example.org\x00")
    tell("Mehr Bäume!", kind="idea", details=DETAILS | {"version": ""})
    idea, problem = reports.everything()
    assert (problem.kind, problem.text, problem.contact) == (
        "problem",
        "Der Knopf klemmt.",
        "lea@example.org",
    )
    assert (idea.kind, idea.text, idea.contact) == ("idea", "Mehr Bäume!", "")
    assert problem.details.model_dump() == DETAILS
    assert idea.details.version == ""
    assert not problem.done
    assert problem.created_at < idea.created_at


@pytest.mark.promise("M2")
def test_what_a_program_sends_is_thrown_away() -> None:
    tell(website="https://example.org")
    assert texts() == []


@pytest.mark.promise("M3")
def test_what_is_still_to_do_comes_first(django_assert_num_queries: DjangoAssertNumQueries) -> None:
    for text in ("a", "b", "c", "d"):
        tell(text)
    ids = {report.text: report.id for report in reports.everything()}
    reports.settle(ids["c"], done=True)
    reports.settle(ids["b"], done=True)
    with django_assert_num_queries(1):
        assert texts() == ["d", "a", "c", "b"]
    assert [report.done for report in reports.everything()] == [False, False, True, True]
    reports.settle(ids["c"], done=False)
    assert texts() == ["d", "c", "a", "b"]


def test_a_deleted_report_is_gone_and_no_other() -> None:
    tell("a")
    tell("b")
    reports.delete(reports.everything()[0].id)
    assert texts() == ["a"]
    with pytest.raises(NotFoundError):
        reports.settle(uuid4(), done=True)


def post(client: Client, **more: Any) -> int:
    body = {"kind": "other", "text": "Hallo", "details": DETAILS, **more}
    return int(send(client, "POST", "/api/reports", body).status_code)


@pytest.mark.promise("B15")
def test_everybody_reports_and_only_administrators_read(world: World) -> None:
    # Without an account, and without the cookie that the studio asks for.
    assert post(Client(enforce_csrf_checks=True)) == 204
    [stored] = reports.everything()
    one = f"/api/studio/reports/{stored.id}"
    client = world.client(world.owner)
    asked: list[Callable[[], Any]] = [
        lambda: client.get("/api/studio/reports"),
        lambda: send(client, "PUT", one, {"done": True}),
        lambda: send(client, "DELETE", one),
    ]
    assert [ask().status_code for ask in asked] == [403, 403, 403]
    assert reports.everything() == [stored]
    accounts.make_administrator(world.owner)
    [shown] = asked[0]().json()
    assert shown | {"created_at": ""} == {
        "id": str(stored.id),
        "kind": "other",
        "text": "Hallo",
        "contact": "",
        "details": DETAILS,
        "created_at": "",
        "done": False,
    }
    assert asked[1]().status_code == 204
    assert reports.everything()[0].done
    assert asked[2]().status_code == 204
    assert reports.everything() == []


@pytest.mark.promise("B16")
def test_one_address_reports_ten_times_an_hour_and_is_not_written_down(visitor: Client) -> None:
    assert [post(visitor) for _again in range(11)] == [204] * 10 + [429]
    assert send(Client(REMOTE_ADDR="10.0.0.9"), "POST", "/api/reports", {}).status_code == 422
    assert "127.0.0.1" not in f"{reports.everything()} {list(Attempts.objects.values())}"


@pytest.mark.parametrize(
    "wrong", [{"text": " "}, {"text": "x" * 5001}, {"contact": "x" * 501}, {"kind": "advert"}]
)
def test_what_is_no_report_is_refused(visitor: Client, wrong: dict[str, str]) -> None:
    assert post(visitor, **wrong) == 422
    assert texts() == []
