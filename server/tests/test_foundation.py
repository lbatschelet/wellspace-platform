import pytest
from django.conf import settings
from django.test import Client

from wellspace.common.errors import Problem, RefusedError
from wellspace.config import environment


def test_health_and_protective_headers(client: Client) -> None:
    reply = client.get("/health")
    assert reply.json() == {"status": "ok"}
    assert "default-src 'self'" in reply["Content-Security-Policy"]
    assert reply["X-Content-Type-Options"] == "nosniff"


@pytest.mark.django_db
def test_browsers_keep_nothing_that_the_studio_reads(client: Client) -> None:
    assert client.get("/api/studio/session")["Cache-Control"] == "no-store"
    assert "Cache-Control" not in client.get("/health")


@pytest.fixture
def built_pages() -> None:
    for app in ("survey", "studio"):
        page = settings.WEB / app / "dist" / "index.html"
        page.parent.mkdir(parents=True)
        page.write_text(app)


@pytest.mark.usefixtures("built_pages")
@pytest.mark.parametrize(
    ("address", "microphone"),
    [("/s/heat", "(self)"), ("/kiosk/heat", "()"), ("/studio", "()"), ("/studio/s/heat", "()")],
)
def test_only_the_survey_on_the_own_phone_may_record(client: Client, address: str, microphone: str) -> None:
    allowed = client.get(address)["Permissions-Policy"]
    assert allowed == f"camera=(), microphone={microphone}, geolocation=(self)"


@pytest.mark.usefixtures("built_pages")
def test_pages_may_play_what_was_just_recorded(client: Client) -> None:
    assert "media-src 'self' blob:;" in client.get("/s/heat")["Content-Security-Policy"]


def test_a_missing_setting_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("WELLSPACE_SECRET_KEY", raising=False)
    with pytest.raises(environment.MissingSettingError, match="WELLSPACE_SECRET_KEY"):
        environment.text("WELLSPACE_SECRET_KEY")


def test_a_refusal_carries_every_problem() -> None:
    error = RefusedError([Problem("a", "First."), Problem("b", "Second.")])
    assert str(error) == "First.; Second."
