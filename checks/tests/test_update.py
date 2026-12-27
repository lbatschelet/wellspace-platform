"""The update script, with throwaway repositories and a stand-in for docker that writes down its calls."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
# What a version is like stands in its own files: `broken` never becomes healthy.
DOCKER = """#!/bin/bash
echo "$*" >> "$STAGE/calls"
case "$*" in
  "compose config --images") printf 'wellspace-server\\nwellspace-worker\\npostgres:17-alpine\\n' ;;
  # As the real one, it fails if nobody listens to the end.
  "compose config --services") printf 'proxy\\n'; /bin/sleep 0.05; printf 'server\\nmigrate\\n' || exit 255 ;;
  "compose ps --services --status running") printf 'proxy\\nserver\\n' ;;
  "compose ps server") [ -e broken ] && echo 'server Restarting' || echo 'server Up (healthy)' ;;
  "compose build"*)
    # The build outlives the update that was killed.
    [ -e "$STAGE/interrupt" ] && { /bin/sleep 5 & kill -9 $PPID; }
    [ ! -e "$STAGE/offline" ] && cat name > "$STAGE/images/wellspace-server" ;;
  "image inspect"*) [ -e "$STAGE/images/$3" ] ;;
  "pull"*) [ ! -e "$STAGE/no-images" ] && touch "$STAGE/images/${!#}" ;;
  "tag"*) [ "${2%%:*}" = wellspace-worker ] || cp "$STAGE/images/$2" "$STAGE/images/$3" ;;
esac
"""


# GitHub's list of releases, if the script asks for that of the right repository.
CURL = """#!/bin/sh
[ -e "$STAGE/unreachable" ] && exit 6
case "$*" in
  *//api.github.com/repos/somebody/wellspace/releases\\?*) cat "$STAGE/releases" ;;
  *) exit 22 ;;
esac
"""


class Stage:
    def __init__(self, folder: Path) -> None:
        self.folder, self.github, self.server = folder, folder / "github", folder / "server"
        tools = folder / "tools"
        for path in (self.github / "scripts", tools, folder / "images"):
            path.mkdir(parents=True)
        for name, text in {"docker": DOCKER, "curl": CURL, "sleep": "#!/bin/sh\n"}.items():
            (tools / name).write_text(text)
            (tools / name).chmod(0o755)
        self.environment = {
            **os.environ,
            "PATH": f"{tools}:{os.environ['PATH']}",
            "STAGE": str(folder),
            "WELLSPACE_PATIENCE_S": "3",
            "GIT_CONFIG_GLOBAL": os.devnull,
        }
        self.git("init", "--quiet", "--initial-branch=main")
        for name in ("update.sh", "choose_release.py"):
            shutil.copy(SCRIPTS / name, self.github / "scripts")
        (self.github / "scripts/backup.sh").write_text('#!/bin/sh\necho "$1" >> "$STAGE/backups"\n')
        (self.github / "scripts/backup.sh").chmod(0o755)
        (self.github / ".gitignore").write_text("/state/\n/backups/\n/.env\n")
        self.releases: list[dict[str, object]] = []
        self.first = self.merge("first")
        subprocess.run(["git", "clone", "--quiet", self.github, self.server], check=True)
        address = "https://github.com/somebody/wellspace.git"
        for setting in (("remote.origin.url", address), (f"url.{self.github}.insteadOf", address)):
            subprocess.run(["git", "config", *setting], cwd=self.server, check=True)
        (folder / "images/wellspace-server").write_text("first")
        self.follows("pre-releases")
        self.publish()

    def git(self, *command: str) -> str:
        who = ("-c", "user.name=Test", "-c", "user.email=test@example.org")
        done = subprocess.run(
            # Without the settings of whoever runs this, who may have to confirm every commit.
            ["git", *who, *command], cwd=self.github, env=self.environment,
            check=True, capture_output=True, text=True,
        )  # fmt: skip
        return done.stdout.strip()

    def follows(self, what: str) -> None:
        (self.server / ".env").write_text(f"WELLSPACE_DOMAIN=example.org\nWELLSPACE_UPDATES={what}\n")

    def publish(self, tag: str = "", *, prerelease: bool = True) -> None:
        """Publishes the newest version, or makes a pre-release a full one."""
        if tag:
            self.releases = [release for release in self.releases if release["tag_name"] != tag]
            self.releases.insert(0, {"tag_name": tag, "prerelease": prerelease})
            if tag not in self.git("tag").split():
                self.git("tag", tag)
        (self.folder / "releases").write_text(json.dumps(self.releases))

    def release(self, name: str, *files: str) -> str:
        """A new version, published as a pre-release."""
        version = self.merge(name, *files)
        self.publish(f"v0.{len(self.releases) + 1}.0")
        return version

    def merge(self, name: str, *files: str) -> str:
        """A new version, which GitHub marks as tested."""
        (self.github / "name").write_text(name)
        for file in files:
            (self.github / file).write_text(name)
        self.git("add", "--all")
        self.git("commit", "--quiet", "--message", name)
        self.git("branch", "--force", "tested")
        return self.git("rev-parse", "HEAD")

    def update(self) -> int:
        (self.folder / "calls").write_text("")
        return subprocess.run(
            ["scripts/update.sh"], cwd=self.server, env=self.environment, check=False
        ).returncode

    def happens(self, what: str) -> None:
        (self.folder / what).touch()

    def passes(self, what: str) -> None:
        (self.folder / what).unlink()

    @property
    def calls(self) -> str:
        return (self.folder / "calls").read_text()

    def runs(self, version: str, name: str) -> bool:
        """Whether the server says so, has its code, and would start its image."""
        return (
            (self.server / "state/public/version").read_text().strip() == version
            and (self.server / "name").read_text() == name
            and (self.folder / "images/wellspace-server").read_text() == name
        )


@pytest.fixture
def stage(tmp_path: Path) -> Stage:
    return Stage(tmp_path)


def test_without_a_new_version_nothing_happens(stage: Stage) -> None:
    assert stage.update() == 0
    assert stage.runs(stage.first, "first")
    assert stage.calls == ""


def test_a_good_version_is_installed_after_a_backup(stage: Stage) -> None:
    good = stage.release("good")
    assert stage.update() == 0
    assert stage.runs(good, "good")
    assert (stage.folder / "backups").read_text() == f"backups/before-{good[:12]}\n"
    assert (stage.server / "backups").stat().st_mode & 0o777 == 0o700
    assert "--force-recreate" not in stage.calls


def test_a_new_caddyfile_restarts_the_proxy(stage: Stage) -> None:
    stage.release("good", "Caddyfile")
    assert stage.update() == 0
    assert "--force-recreate proxy" in stage.calls


def test_a_version_that_does_not_come_up_is_taken_back_and_not_tried_again(stage: Stage) -> None:
    stage.release("bad", "broken")
    assert stage.update() == 1
    assert stage.runs(stage.first, "first")
    assert stage.update() == 0
    assert stage.calls == ""


def test_after_a_bad_version_the_next_good_one_is_installed(stage: Stage) -> None:
    stage.release("bad", "broken")
    stage.update()
    (stage.github / "broken").unlink()
    good = stage.release("good")
    assert stage.update() == 0
    assert stage.runs(good, "good")


def test_a_failed_build_is_tried_again(stage: Stage) -> None:
    good = stage.release("good")
    stage.happens("offline")
    assert stage.update() == 1
    assert stage.runs(stage.first, "first")
    stage.passes("offline")
    assert stage.update() == 0
    assert stage.runs(good, "good")


def test_images_of_others_are_fetched_before_anything_stops(stage: Stage) -> None:
    good = stage.release("good")
    stage.happens("no-images")
    assert stage.update() == 1
    assert stage.runs(stage.first, "first")
    assert "wellspace-server:" in stage.calls, "it went back"
    stage.passes("no-images")
    assert stage.update() == 0
    assert stage.runs(good, "good")
    assert stage.calls.index("pull --quiet postgres:17-alpine") < stage.calls.index("compose up")
    stage.release("better")
    assert stage.update() == 0
    assert "pull" not in stage.calls, "it is there already"


def test_an_interrupted_update_is_finished_the_next_time(stage: Stage) -> None:
    good = stage.release("good")
    stage.happens("interrupt")
    assert stage.update() < 0
    assert (stage.server / "name").read_text() == "good"
    stage.passes("interrupt")
    assert stage.update() == 0
    assert stage.runs(good, "good")


def test_after_an_interruption_the_old_images_are_still_there_to_go_back_to(stage: Stage) -> None:
    stage.release("bad", "broken")
    stage.happens("interrupt")
    stage.update()
    stage.passes("interrupt")
    # The interrupted update had already built its image.
    (stage.folder / "images/wellspace-server").write_text("bad")
    assert stage.update() == 1
    assert stage.runs(stage.first, "first")


def test_a_release_that_was_not_tested_is_refused(stage: Stage) -> None:
    stage.release("untested")
    stage.git("branch", "--force", "tested", stage.first)
    assert stage.update() == 1
    assert stage.runs(stage.first, "first")
    assert stage.calls == ""


def test_a_release_that_is_not_on_main_is_refused(stage: Stage) -> None:
    """Main cannot be changed without its checks. The branch `tested` has no such protection."""
    stage.git("switch", "--quiet", "--create", "elsewhere")
    stage.release("smuggled")
    assert stage.update() == 1
    assert stage.runs(stage.first, "first")
    assert stage.calls == ""


def test_a_merge_alone_changes_no_server(stage: Stage) -> None:
    stage.merge("merged")
    assert stage.update() == 0
    assert stage.runs(stage.first, "first")
    assert stage.calls == ""


def test_a_server_for_releases_waits_until_the_pre_release_becomes_one(stage: Stage) -> None:
    stage.follows("releases")
    good = stage.release("good")
    assert stage.update() == 0
    assert stage.runs(stage.first, "first")
    stage.publish("v0.1.0", prerelease=False)
    assert stage.update() == 0
    assert stage.runs(good, "good")


def test_a_server_with_a_fixed_version_stays_on_it(stage: Stage) -> None:
    stage.follows("v0.1.0")
    fixed = stage.release("fixed")
    stage.release("newer")
    stage.publish("v0.2.0", prerelease=False)
    for _ in range(2):
        assert stage.update() == 0
        assert stage.runs(fixed, "fixed")


def test_it_never_goes_to_an_older_version(stage: Stage) -> None:
    stage.release("old")
    good = stage.release("good")
    stage.update()
    stage.follows("v0.1.0")
    assert stage.update() == 0
    assert stage.runs(good, "good")


def test_the_tenth_version_is_newer_than_the_ninth(stage: Stage) -> None:
    stage.merge("tenth")
    stage.publish("v0.10.0")
    tenth = stage.git("rev-parse", "HEAD")
    stage.git("checkout", "--quiet", "--detach", stage.first)
    stage.publish("v0.9.0")
    stage.publish("not-a-version")
    assert stage.update() == 0
    assert stage.runs(tenth, "tenth")


def test_a_tag_that_moved_to_another_version_is_refused(stage: Stage) -> None:
    good = stage.release("good")
    stage.update()
    stage.merge("other")
    stage.git("tag", "--force", "v0.1.0")
    assert stage.update() != 0
    assert stage.runs(good, "good")


@pytest.mark.parametrize("follows", ["", "main", "v0.7.0"])
def test_without_a_valid_setting_nothing_is_installed(stage: Stage, follows: str) -> None:
    stage.release("good")
    stage.follows(follows)
    assert stage.update() == 1
    assert stage.runs(stage.first, "first")
    assert stage.calls == ""


def test_if_github_does_not_answer_the_next_update_tries_again(stage: Stage) -> None:
    good = stage.release("good")
    stage.happens("unreachable")
    assert stage.update() != 0
    assert stage.runs(stage.first, "first")
    stage.passes("unreachable")
    assert stage.update() == 0
    assert stage.runs(good, "good")
