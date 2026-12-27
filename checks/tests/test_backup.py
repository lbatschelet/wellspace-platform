"""Backup and restore, with a stand-in for docker that works on folders of this computer."""

import os
import shlex
import subprocess
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
# `exec` and `run` do what they are told in $STAGE/data. The database is one file.
# The real docker sometimes does not pass on that its input has ended. This one never does for that of tar.
DOCKER = """#!/bin/bash
cd "$STAGE/data"
until [[ $1 =~ ^(db|server|migrate|caretaker)$ || $# = 0 ]]; do shift; done
shift
[ ! -e ../hangs ] || exec sleep 5
case "$*" in
  pg_dump*) cat ../database ;;
  psql*) echo 0 ;;
  pg_restore*) cat > ../database ;;
  "python manage.py gone") cat ../gone ;;
  "python manage.py gone --delete-again") cat > ../deleted-again ;;
  find*) "$@"; [ ! -e ../vanishes ] || rm -f "$(cat ../vanishes)" ;;
  "tar -C /data -xf -") tar -xf - ;;
  sh*)
    [ ! -e ../offline ] || exit 1
    "$@" < <(tee ../asked | sed "s|^$(cat ../unreadable)$|unreadable|"; exec sleep 5 2> /dev/null) ;;
esac
"""


class Stage:
    def __init__(self, folder: Path) -> None:
        self.folder, self.data, self.backups = folder, folder / "data", folder / "backups"
        kept = (self.data / name for name in ("originals", "places", "files"))
        for path in (*kept, folder / "tools", self.backups):
            path.mkdir(parents=True)
        (folder / "tools/docker").write_text(DOCKER)
        (folder / "tools/docker").chmod(0o755)
        (folder / "database").write_text("answers")
        (folder / "unreadable").write_text("nothing")
        (folder / "gone").write_text("")
        self.add("places/1/place.json")
        self.add("originals/1/a model with spaces.glb")
        self.add("files/1.jpg")

    def add(self, name: str) -> None:
        file = self.data / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(name)

    def run(self, script: str, where: Path) -> int:
        return self.start(script, where).returncode

    def start(self, script: str, where: Path) -> subprocess.CompletedProcess[str]:
        environment = {
            **os.environ, "PATH": f"{self.folder / 'tools'}:{os.environ['PATH']}", "STAGE": str(self.folder),
            "WELLSPACE_BACKUP_LIMIT": "1s",
        }  # fmt: skip
        return subprocess.run(
            [SCRIPTS / script, where], env=environment, check=False, stderr=subprocess.PIPE, text=True
        )

    def backup(self, name: str) -> Path:
        assert self.run("backup.sh", self.backups / name) == 0
        return self.backups / name


def files(folder: Path) -> dict[str, str]:
    return {str(f.relative_to(folder)): f.read_text() for f in folder.rglob("*") if f.is_file()}


@pytest.fixture
def stage(tmp_path: Path) -> Stage:
    return Stage(tmp_path)


def test_after_losing_everything_the_backup_brings_it_back(stage: Stage) -> None:
    before = files(stage.data)
    backup = stage.backup("monday")
    for name in before:
        (stage.data / name).unlink()
    (stage.folder / "database").write_text("empty")
    assert stage.run("restore.sh", backup) == 0
    assert files(stage.data) == before
    assert (stage.folder / "database").read_text() == "answers"


def test_a_file_is_copied_and_stored_only_once(stage: Stage) -> None:
    monday = stage.backup("monday")
    stage.add("places/2/place.json")
    tuesday = stage.backup("tuesday")
    assert (stage.folder / "asked").read_text() == "places/2/place.json\n"
    assert files(tuesday / "files") == files(stage.data)
    assert (monday / "files/places/1/place.json").samefile(tuesday / "files/places/1/place.json")


def test_nothing_is_asked_for_if_there_is_nothing_new(stage: Stage) -> None:
    stage.backup("monday")
    (stage.folder / "asked").unlink()
    assert files(stage.backup("tuesday") / "files") == files(stage.data)
    assert not (stage.folder / "asked").exists()


def test_a_backup_that_hangs_ends_and_says_so(stage: Stage) -> None:
    (stage.folder / "hangs").touch()
    ended = stage.start("backup.sh", stage.backups / "monday")
    assert ended.returncode != 0
    assert f"The backup failed. Nothing was saved to {stage.backups}/monday." in ended.stderr
    assert list(stage.backups.iterdir()) == []


def test_the_nightly_backup_keeps_thirty_days_and_nothing_of_others(stage: Stage) -> None:
    (stage.folder / "scripts").symlink_to(SCRIPTS)
    for name, days in {"nightly-old": 31, "nightly-recent": 28, "by-hand": 31}.items():
        (stage.backups / name).mkdir()
        then = time.time() - days * 24 * 3600
        os.utime(stage.backups / name, (then, then))
    unit = (SCRIPTS.parent / "deploy/wellspace-backup.service").read_text()
    environment = {
        **os.environ,
        "PATH": f"{stage.folder / 'tools'}:{os.environ['PATH']}",
        "STAGE": str(stage.folder),
    }
    for line in unit.splitlines():
        if line.startswith("ExecStart"):
            command = shlex.split(line.partition("=")[2].replace("%%", "%"))
            subprocess.run(command, cwd=stage.folder, env=environment, check=True)
    kept = {folder.name for folder in stage.backups.iterdir()}
    assert kept == {"nightly-recent", "by-hand", time.strftime("nightly-%Y-%m-%d")}
    assert files(stage.backups / time.strftime("nightly-%Y-%m-%d") / "files") == files(stage.data)


def test_every_backup_stands_alone(stage: Stage) -> None:
    monday = stage.backup("monday")
    tuesday = stage.backup("tuesday")
    subprocess.run(["rm", "-r", monday], check=True)
    assert files(tuesday / "files") == files(stage.data)


def test_a_deleted_file_is_in_no_later_backup(stage: Stage) -> None:
    stage.backup("monday")
    (stage.data / "places/1/place.json").unlink()
    assert "places/1/place.json" not in files(stage.backup("tuesday") / "files")


def test_a_changed_file_is_copied_again_and_the_older_backup_keeps_its_own(stage: Stage) -> None:
    monday = stage.backup("monday")
    (stage.data / "places/1/place.json").write_text("changed")
    tuesday = stage.backup("tuesday")
    assert (tuesday / "files/places/1/place.json").read_text() == "changed"
    assert (monday / "files/places/1/place.json").read_text() == "places/1/place.json"


def test_a_file_deleted_during_the_backup_does_not_stop_it(stage: Stage) -> None:
    (stage.folder / "vanishes").write_text("places/1/place.json")
    assert set(files(stage.backup("monday") / "files")) == {
        "originals/1/a model with spaces.glb", "files/1.jpg",
    }  # fmt: skip


def test_an_interrupted_backup_does_not_look_like_one_and_is_not_built_upon(stage: Stage) -> None:
    (stage.folder / "offline").touch()
    assert stage.run("backup.sh", stage.backups / "monday") != 0
    assert not (stage.backups / "monday").exists()
    assert list(stage.backups.iterdir()) == []
    (stage.folder / "offline").unlink()
    assert files(stage.backup("tuesday") / "files") == files(stage.data)


def test_a_backup_that_misses_a_file_is_none(stage: Stage) -> None:
    (stage.folder / "unreadable").write_text("places/1/place.json")
    assert stage.run("backup.sh", stage.backups / "monday") == 1
    assert list(stage.backups.iterdir()) == []


def test_the_same_name_replaces_a_backup_but_nothing_else(stage: Stage) -> None:
    stage.backup("monday")
    stage.add("places/2/place.json")
    assert files(stage.backup("monday") / "files") == files(stage.data)
    assert stage.run("backup.sh", stage.data) == 1
    assert (stage.data / "places/1/place.json").exists()


def test_only_its_owner_can_read_a_backup(stage: Stage) -> None:
    assert stage.backup("monday").stat().st_mode & 0o077 == 0


def test_a_new_folder_for_backups_is_for_its_owner_and_one_that_exists_stays_as_it_is(stage: Stage) -> None:
    stage.backups.chmod(0o755)
    stage.backup("monday")
    assert stage.backups.stat().st_mode & 0o777 == 0o755
    assert stage.run("backup.sh", stage.folder / "new/monday") == 0
    assert (stage.folder / "new").stat().st_mode & 0o777 == 0o700


def test_something_else_is_not_restored(stage: Stage) -> None:
    assert stage.run("restore.sh", stage.data) == 1
    assert (stage.folder / "database").read_text() == "answers"


def test_what_was_deleted_after_a_backup_is_deleted_again(stage: Stage) -> None:
    lists = {
        "monday": "submission 1\nfile 1\nproject a then\n",
        "tuesday": "submission 1\nsubmission 2\nproject b then\n",
        # Somebody had restored monday by now, which never knew the second submission.
        "wednesday": "submission 1\nproject c then\n",
    }
    for name, text in lists.items():
        (stage.folder / "gone").write_text(text)
        stage.backup(name)
    assert stage.run("restore.sh", stage.backups / "monday") == 0
    again = (stage.folder / "deleted-again").read_text()
    assert again == "file 1\nsubmission 1\nsubmission 2\nproject c then\n"


def test_nothing_is_deleted_again_if_nothing_was_deleted(stage: Stage) -> None:
    assert stage.run("restore.sh", stage.backup("monday")) == 0
    assert not (stage.folder / "deleted-again").exists()


def test_a_backup_without_a_list_can_be_restored(stage: Stage) -> None:
    (stage.backup("monday") / "gone.list").unlink()
    assert stage.run("restore.sh", stage.backups / "monday") == 0
    assert not (stage.folder / "deleted-again").exists()


def test_photos_that_were_not_cleaned_are_in_no_backup(stage: Stage) -> None:
    stage.add("exchange/incoming/2")
    stage.add("exchange/cleaned/2.jpg")
    assert set(files(stage.backup("monday") / "files")) == {
        "originals/1/a model with spaces.glb", "places/1/place.json", "files/1.jpg",
    }  # fmt: skip


def test_a_backup_from_before_there_were_photos_can_be_restored(stage: Stage) -> None:
    backup = stage.backup("monday")
    subprocess.run(["rm", "-r", backup / "files/files"], check=True)
    (stage.data / "places/1/place.json").unlink()
    assert stage.run("restore.sh", backup) == 0
    assert (stage.data / "places/1/place.json").exists()
