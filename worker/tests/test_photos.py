"""Contract K as far as the helper keeps it: photos of participants are written anew."""

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from PIL import Image, PngImagePlugin

from wellspace_worker.jobs import Limits
from wellspace_worker.photos import command, faces, one_photo
from wellspace_worker.photos.command import Cleaner

# Eileen Collins, photographed by NASA, which put the picture into the public domain.
PORTRAIT = Path(__file__).parent / "recorded" / "collins.jpg"
FACE = (68, 58, 158, 178)
"""Left, top, right and bottom of the face in it."""
NAMES = ["b", "a"]


def portrait(across: int, size: tuple[int, int] = (1600, 1200), at: tuple[int, int] = (100, 60)) -> Any:
    """A wall with the portrait on it, whose face is so many pixels wide. And where the face is."""
    factor = across / (FACE[2] - FACE[0])
    with Image.open(PORTRAIT) as picture:
        small = picture.resize((round(picture.width * factor), round(picture.height * factor)))
    wall = Image.new("RGB", size, (120, 130, 140))
    wall.paste(small, at)
    left, top, right, bottom = (round(side * factor) for side in FACE)
    return np.array(wall), (left + at[0], top + at[1], right + at[0], bottom + at[1])


def photo(path: Path, picture: Any = None, **hidden: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    plain = Image.new("RGB", (60, 40), (10, 200, 30)) if picture is None else Image.fromarray(picture)
    plain.save(path, "JPEG", quality=95, **hidden)
    return path


@pytest.mark.promise("K5")
def test_nothing_hidden_survives(tmp_path: Path) -> None:
    exif = Image.Exif()
    exif[0x010F] = "SecretPhone"
    exif.get_ifd(0x8825)[1] = "N"
    hidden = {
        "exif": exif,
        "comment": b"SecretComment",
        "icc_profile": b"SecretProfile",
        "xmp": b"SecretPlace",
    }
    source = photo(tmp_path / "in", **hidden)
    assert source.read_bytes().count(b"Secret") == 4
    one_photo.rewrite(source, tmp_path / "out.jpg")
    assert b"Secret" not in (tmp_path / "out.jpg").read_bytes()
    with Image.open(tmp_path / "out.jpg") as copy:
        assert (copy.format, copy.size, copy.mode) == ("JPEG", (60, 40), "RGB")
        assert copy.info.keys() <= {"jfif", "jfif_version", "jfif_unit", "jfif_density"}
        assert np.allclose(np.array(copy), (10, 200, 30), atol=4)
    assert [path.name for path in tmp_path.iterdir() if path.suffix == ".part"] == []


def test_a_photo_taken_sideways_stands_upright(tmp_path: Path) -> None:
    exif = Image.Exif()
    exif[0x0112] = 6
    picture = np.zeros((40, 60, 3), np.uint8)
    picture[:, :30] = 255
    one_photo.rewrite(photo(tmp_path / "in", picture, exif=exif), tmp_path / "out.jpg")
    with Image.open(tmp_path / "out.jpg") as copy:
        assert copy.size == (40, 60)
        assert np.array(copy)[10, 20].min() > 240
        assert np.array(copy)[50, 20].max() < 15


def test_the_copy_looks_like_the_photo(tmp_path: Path) -> None:
    with Image.open(PORTRAIT) as picture:
        scene = np.array(picture)
    scene[:200] = 90
    one_photo.rewrite(photo(tmp_path / "in", scene), tmp_path / "out.jpg")
    with Image.open(tmp_path / "out.jpg") as copy:
        assert np.abs(np.array(copy).astype(int) - scene).mean() < 3


@pytest.mark.parametrize("across", [24, 60, 200, 700])
def test_a_face_is_no_longer_recognisable(across: int) -> None:
    picture, (left, top, right, bottom) = portrait(across)
    before = picture.copy()
    assert faces.cover(picture) > 0
    face, was = picture[top:bottom, left:right], before[top:bottom, left:right]
    changed = (face != was).any(axis=2)
    assert changed.mean() > 0.95
    # What is left are a few squares: nearly all neighbours are the same.
    assert (np.diff(face.astype(int), axis=1) == 0).all(axis=2).mean() > 0.7
    # Hair and ears are covered with it, and the wall far away stays.
    beside = max(2, across // 12)
    assert (picture[top:bottom, left - beside : left] != before[top:bottom, left - beside : left]).any()
    far = (slice(-100, None), slice(-300, None))
    assert across > 200 or (picture[far] == before[far]).all()


def test_a_face_at_the_edge_is_covered_and_a_picture_without_one_stays() -> None:
    picture, (_, top, right, bottom) = portrait(200, size=(480, 640), at=(-250, -20))
    before = picture.copy()
    assert faces.cover(picture) > 0
    assert (picture[top:bottom, :right] != before[top:bottom, :right]).any(axis=2).mean() > 0.9
    wall = np.full((300, 500, 3), 120, np.uint8)
    assert faces.cover(wall) == 0
    assert (wall == 120).all()


def test_even_the_smallest_picture_can_be_searched() -> None:
    assert faces.cover(np.zeros((1, 1, 3), np.uint8)) == 0


@pytest.mark.promise("K4", "K7")
@pytest.mark.parametrize("kind", ["text", "png", "half", "huge"])
def test_what_is_no_photo_is_refused(tmp_path: Path, kind: str, monkeypatch: pytest.MonkeyPatch) -> None:
    source = photo(tmp_path / "in")
    if kind == "text":
        source.write_text("<svg onload=alert(1)>")
    if kind == "png":
        Image.new("RGB", (9, 9)).save(source, "PNG", pnginfo=PngImagePlugin.PngInfo())
    if kind == "half":
        source.write_bytes(source.read_bytes()[:-300])
    if kind == "huge":
        monkeypatch.setattr(one_photo, "MOST_PIXELS", 60 * 40 - 1)
    limits: list[Any] = []
    monkeypatch.setattr(one_photo, "limit", lambda *given: limits.append(given))
    monkeypatch.setattr(one_photo, "forbid_internet", lambda: limits.append("offline"))
    monkeypatch.setattr(sys, "argv", ["one_photo", str(source), str(tmp_path / "out.jpg"), "100", "60"])
    with pytest.raises(SystemExit) as ended:
        one_photo.main()
    assert ended.value.code == one_photo.UNREADABLE
    assert limits == [(100, 60), "offline"]
    assert not (tmp_path / "out.jpg").exists()


def test_a_photo_of_exactly_the_most_pixels_is_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(one_photo, "MOST_PIXELS", 60 * 40)
    one_photo.rewrite(photo(tmp_path / "in"), tmp_path / "out.jpg")
    assert (tmp_path / "out.jpg").exists()


@pytest.mark.promise("K7")
def test_every_photo_ends_clean_or_unreadable(tmp_path: Path) -> None:
    """For real, with a process for each photo."""
    picture, _ = portrait(200)
    photo(tmp_path / "incoming" / "good", picture)
    (tmp_path / "incoming" / "bad").write_text("no photo")
    (tmp_path / "incoming" / "coming.part").write_text("half")
    command.main([str(tmp_path), "--once"])
    assert {path.name for path in (tmp_path / "cleaned").iterdir()} == {"good.jpg", "bad.unreadable"}
    # The application deletes what arrived, once it has the copy.
    assert (tmp_path / "incoming" / "good").exists()


@pytest.fixture
def asked(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """The commands that were to be run. Each of them crashes."""
    found: list[Any] = []

    def run(command: list[str], **options: Any) -> Any:
        found.append((command[1:], options))
        if len(found) == 1:
            raise subprocess.TimeoutExpired(command, 1)
        return subprocess.CompletedProcess(command, -9)

    monkeypatch.setattr(subprocess, "run", run)
    for age, name in enumerate(NAMES):
        os.utime(photo(tmp_path / "incoming" / name), (1000 + age, 1000 + age))
    return found


@pytest.mark.promise("K7")
def test_a_photo_that_always_crashes_is_given_up_after_three_times(tmp_path: Path, asked: list[Any]) -> None:
    cleaner = Cleaner(tmp_path, Limits(700, 9))
    first, second = cleaner.waiting()
    assert [first.name, second.name] == NAMES
    for attempt in range(1, 4):
        assert cleaner.waiting() == [first, second], attempt
        cleaner.clean(first)
    assert cleaner.waiting() == [second]
    assert (tmp_path / "cleaned" / "b.unreadable").exists()
    module = ["-m", "wellspace_worker.photos.one_photo"]
    files = [str(first), str(tmp_path / "cleaned" / "b.jpg")]
    assert asked == [([*module, *files, "700", "9"], {"check": False, "timeout": 9})] * 3


@pytest.mark.promise("K7")
def test_a_full_disk_is_not_the_fault_of_the_photo(tmp_path: Path) -> None:
    with pytest.raises(OSError, match="nowhere"):
        one_photo.rewrite(photo(tmp_path / "in"), tmp_path / "nowhere" / "out.jpg")


def test_a_photo_that_goes_away_meanwhile_stops_nothing(tmp_path: Path, monkeypatch: Any) -> None:
    photo(tmp_path / "incoming" / "b")
    gone = tmp_path / "incoming" / "a"
    monkeypatch.setattr(Path, "glob", lambda folder, _: [folder / "b", gone])
    assert [path.name for path in Cleaner(tmp_path, Limits(1, 1)).waiting()] == ["a", "b"]


def test_it_keeps_looking_until_it_is_stopped(tmp_path: Path, asked: list[Any], monkeypatch: Any) -> None:
    pauses: list[float] = []

    def sleep(seconds: float) -> None:
        pauses.append(seconds)
        if len(pauses) == 2:
            raise KeyboardInterrupt

    monkeypatch.setattr("time.sleep", sleep)
    with pytest.raises(KeyboardInterrupt):
        command.main([str(tmp_path)])
    assert pauses == [command.PAUSE_S] * 2
    assert [command[2].rsplit("/", 1)[1] for command, _ in asked] == ["b", "a", "b", "a"]
    assert asked[0][0][-2:] == ["2500", "60"]


def test_a_crash_never_stops_it_for_good(tmp_path: Path, asked: list[Any], monkeypatch: Any) -> None:
    monkeypatch.setattr("time.sleep", lambda _: None)
    command.main([str(tmp_path), "--once", "--memory-mb", "1", "--seconds", "2"])
    assert {path.name for path in (tmp_path / "cleaned").iterdir()} == {"a.unreadable", "b.unreadable"}
    assert asked[0][0][-2:] == ["1", "2"]


def test_a_face_smaller_than_a_pixel_is_nothing_to_cover(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(faces, "_faces", lambda *_: [(5.0, 5.0, 5.3, 5.3)])
    picture = np.arange(300, dtype=np.uint8).reshape(10, 10, 3)
    before = picture.copy()
    faces.cover(picture)
    assert (picture == before).all()
