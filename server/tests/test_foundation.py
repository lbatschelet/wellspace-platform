import pytest
from django.test import Client

from wellspace.common.errors import Problem, RefusedError
from wellspace.common.schema import in_language
from wellspace.config import environment


def test_health_and_protective_headers(client: Client) -> None:
    reply = client.get("/health")
    assert reply.json() == {"status": "ok"}
    assert "default-src 'self'" in reply["Content-Security-Policy"]
    assert reply["X-Content-Type-Options"] == "nosniff"


def test_a_missing_setting_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("WELLSPACE_SECRET_KEY", raising=False)
    with pytest.raises(environment.MissingSettingError, match="WELLSPACE_SECRET_KEY"):
        environment.text("WELLSPACE_SECRET_KEY")


def test_a_refusal_carries_every_problem() -> None:
    error = RefusedError([Problem("a", "First."), Problem("b", "Second.")])
    assert str(error) == "First.; Second."


@pytest.mark.promise("A3")
@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ({"de": "Hallo", "fr": "Salut"}, "Salut"),
        ({"de": "Hallo"}, "Hallo"),
        ({"de": "Hallo", "fr": " "}, "Hallo"),
    ],
)
def test_missing_translations_fall_back(text: dict[str, str], shown: str) -> None:
    assert in_language(text, "fr", default="de") == shown
