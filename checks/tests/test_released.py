import json
import subprocess
from pathlib import Path

import pytest
import released

# GitHub's list of releases, if it is asked for the right repository. Writes down what it was sent.
CURL = """#!/bin/sh
cat > "$STAGE/sent"
case "$*"
  in *//api.github.com/repos/somebody/wellspace/releases\\?*) cat "$STAGE/releases" ;; *) exit 22 ;;
esac
"""

IDENTITY = ("-c", "user.name=T", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false")


@pytest.fixture
def stage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A copy of a repository on GitHub, which has tags that the copy does not know yet."""
    github, copy = tmp_path / "github", tmp_path / "copy"
    address = "https://github.com/somebody/wellspace.git"
    for command in (
        ["init", "--quiet", str(github)],
        ["-C", str(github), *IDENTITY, "commit", "--quiet", "--allow-empty", "--message", "x"],
        ["clone", "--quiet", str(github), str(copy)],
        ["-C", str(copy), "config", "remote.origin.url", address],
        ["-C", str(copy), "config", f"url.{github}.insteadOf", address],
        *(["-C", str(github), "tag", f"v0.{n}.0"] for n in (1, 2, 3)),
    ):
        subprocess.run(["git", *command], check=True)
    (tmp_path / "curl").write_text(CURL)
    (tmp_path / "curl").chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path), prepend=":")
    monkeypatch.setenv("STAGE", str(tmp_path))
    monkeypatch.delenv("GH_TOKEN", raising=False)
    return tmp_path


@pytest.mark.parametrize(
    ("full", "tags"),
    [
        ([], ["v0.3.0"]),
        (["v0.1.0"], ["v0.1.0", "v0.3.0"]),
        (["v0.1.0", "v0.2.0"], ["v0.2.0", "v0.3.0"]),
        (["v0.3.0"], ["v0.3.0"]),
    ],
)
def test_the_newest_release_and_the_newest_full_one_count(
    stage: Path, full: list[str], tags: list[str]
) -> None:
    every = [{"tag_name": f"v0.{n}.0", "prerelease": f"v0.{n}.0" not in full} for n in (1, 2, 3)]
    (stage / "releases").write_text(json.dumps(every))
    assert released.tags(stage / "copy") == tags
    known = subprocess.run(["git", "tag"], cwd=stage / "copy", check=True, capture_output=True, text=True)
    assert set(known.stdout.split()) >= set(tags)


def test_before_the_first_release_there_is_none(stage: Path) -> None:
    (stage / "releases").write_text("[]")
    assert released.tags(stage / "copy") == []
    assert (stage / "sent").read_text() == ""


def test_the_token_is_sent_along(stage: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (stage / "releases").write_text("[]")
    monkeypatch.setenv("GH_TOKEN", "secret")
    released.tags(stage / "copy")
    assert (stage / "sent").read_text() == "Authorization: Bearer secret\n"


def test_without_an_answer_the_check_does_not_go_on(stage: Path) -> None:
    with pytest.raises(subprocess.CalledProcessError):
        released.tags(stage / "copy")
