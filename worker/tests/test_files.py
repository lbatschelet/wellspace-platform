"""Contract K as far as the helper keeps it: photos of participants are written anew."""

import os
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from PIL import Image, PngImagePlugin
from PIL.JpegImagePlugin import JpegImageFile

from tests.test_recordings import recording, tone
from wellspace_worker.files import alone, command, faces, one_photo
from wellspace_worker.files.command import Cleaner
from wellspace_worker.jobs import Limits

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


@pytest.mark.parametrize("mode", ["L", "CMYK"])
def test_a_photo_in_other_colours_becomes_an_ordinary_one(tmp_path: Path, mode: str) -> None:
    Image.new("RGB", (60, 40), (100, 100, 100)).convert(mode).save(tmp_path / "in", "JPEG")
    one_photo.rewrite(tmp_path / "in", tmp_path / "out.jpg")
    with Image.open(tmp_path / "out.jpg") as copy:
        assert (copy.mode, copy.size) == ("RGB", (60, 40))


def test_the_copy_looks_like_the_photo(tmp_path: Path) -> None:
    with Image.open(PORTRAIT) as picture:
        scene = np.array(picture)
    scene[:200] = 90
    one_photo.rewrite(photo(tmp_path / "in", scene), tmp_path / "out.jpg")
    with Image.open(tmp_path / "out.jpg") as copy:
        assert np.abs(np.array(copy).astype(int) - scene).mean() < 3
        Image.fromarray(scene).save(tmp_path / "good.jpg", quality=one_photo.QUALITY)
        with Image.open(tmp_path / "good.jpg") as good:
            assert isinstance(copy, JpegImageFile)
            assert isinstance(good, JpegImageFile)
            assert copy.quantization == good.quantization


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


class Network:
    """Stands in for the program that finds faces: it sees one at row 5 and column 3 of its squares."""

    def __init__(self) -> None:
        self.shown: Any = None

    def look_at(self, shown: Any) -> None:
        self.shown = shown

    def forward(self, names: list[str]) -> list[Any]:
        rows, columns = (side // 4 for side in self.shown.shape[2:])
        likely, size, shift = (np.zeros((1, depth, rows, columns), np.float32) for depth in (1, 2, 2))
        if rows > 5:
            likely[0, 0, 5, 3] = 0.21
            likely[0, 0, 1, 1] = 0.2
            size[0, :, 5, 3] = np.log(5), np.log(4)
            shift[0, :, 5, 3] = 0.25, -0.5
        assert names == ["537", "538", "539"]
        return [likely, size, shift]


def stand_in(monkeypatch: pytest.MonkeyPatch) -> Network:
    network = Network()
    called = SimpleNamespace(setInput=network.look_at, forward=network.forward)
    monkeypatch.setattr(faces, "_network", lambda: called)
    return network


def test_a_face_is_covered_exactly_where_it_was_found(monkeypatch: pytest.MonkeyPatch) -> None:
    network = stand_in(monkeypatch)
    # Looked at as 64 by 96 pixels, so everything is a little larger in the picture.
    [box] = faces._faces(np.zeros((108, 80, 3), np.uint8), 1)
    assert network.shown.shape == (1, 3, 96, 64)
    wide, high = 80 / 64, 108 / 96
    across, down = 4 * 4 * (0.5 + 0.15), 5 * 4 * (0.5 + 0.15)
    x, y = (3 - 0.5 + 0.5) * 4, (5 + 0.25 + 0.5) * 4
    expected = ((x - across) * wide, (y - down) * high, (x + across) * wide, (y + down) * high)
    assert box == pytest.approx(expected)
    # A tenth more on each side was too little for hair and ears, half a face more would hide the place.
    assert faces.MARGIN == 0.15


@pytest.mark.parametrize(
    ("size", "shrunk", "seen"),
    [((1, 1), 1, (32, 32)), ((256, 384), 4, (64, 96)), ((256, 384), 1, (256, 384))],
)
def test_it_looks_at_the_whole_picture_and_at_a_smaller_one(
    monkeypatch: pytest.MonkeyPatch, size: tuple[int, int], shrunk: int, seen: tuple[int, int]
) -> None:
    network = stand_in(monkeypatch)
    picture = np.zeros((*size, 3), np.uint8)
    # One line in four is white. Whoever leaves out pixels instead of mixing them sees all of it or none.
    picture[:, ::4] = 200
    faces._faces(picture, shrunk)
    assert network.shown.shape[2:] == seen
    if shrunk == 4:
        assert (network.shown == 50).all()


def test_the_colours_of_a_covered_face_are_mixed_up_to_the_edge() -> None:
    picture = np.zeros((20, 20, 3), np.uint8)
    picture[:, ::4] = 200
    faces._cover(picture, (-3.0, -3.0, 12.4, 11.6))
    assert (picture[:12, :12] == 50).all()
    assert (picture[12:, ::4] == 200).all()
    assert (picture[:, 12::4] == 200).all()


def test_the_process_does_what_its_arguments_say(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(alone, "limit", lambda *_: None)
    monkeypatch.setattr(alone, "forbid_internet", lambda: None)
    words = ["one_photo", str(photo(tmp_path / "in")), str(tmp_path / "out.jpg"), "100", "60"]
    monkeypatch.setattr(sys, "argv", words)
    alone.start(one_photo.rewrite)
    assert (tmp_path / "out.jpg").exists()


@pytest.mark.promise("K4", "K7")
@pytest.mark.parametrize("kind", ["text", "png", "half", "huge"])
def test_what_is_no_photo_is_refused(
    tmp_path: Path, kind: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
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
    monkeypatch.setattr(alone, "limit", lambda *given: limits.append(given))
    monkeypatch.setattr(alone, "forbid_internet", lambda: limits.append("offline"))
    monkeypatch.setattr(sys, "argv", ["one_photo", str(source), str(tmp_path / "out.jpg"), "100", "60"])
    with pytest.raises(SystemExit) as ended:
        alone.start(one_photo.rewrite)
    assert ended.value.code == alone.UNREADABLE
    # For whoever looks into the log. What is in the photo does not stand there.
    assert re.match(r"in: \w+Error: .+\n$", capsys.readouterr().err)
    assert limits == [(100, 60), "offline"]
    assert not (tmp_path / "out.jpg").exists()


def test_a_photo_of_exactly_the_most_pixels_is_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(one_photo, "MOST_PIXELS", 60 * 40)
    one_photo.rewrite(photo(tmp_path / "in"), tmp_path / "out.jpg")
    assert (tmp_path / "out.jpg").exists()


@pytest.mark.promise("K7")
def test_every_file_ends_clean_or_unreadable(tmp_path: Path) -> None:
    """For real, with a process for each file."""
    picture, _ = portrait(200)
    photo(tmp_path / "incoming" / "good.photo", picture)
    recording(tmp_path / "incoming" / "said.voice", tone(1))
    # Each kind has its own reader: a photo is no recording.
    photo(tmp_path / "incoming" / "bad.voice")
    (tmp_path / "incoming" / "bad.photo.part").write_text("half")
    command.main([str(tmp_path), "--once"])
    cleaned = {path.name for path in (tmp_path / "cleaned").iterdir()}
    assert cleaned == {"good.jpg", "said.m4a", "bad.unreadable"}
    # The application deletes what arrived, once it has the copy.
    assert (tmp_path / "incoming" / "good.photo").exists()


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
        os.utime(photo(tmp_path / "incoming" / f"{name}.photo"), (1000 + age, 1000 + age))
    return found


@pytest.mark.promise("K7")
def test_a_photo_that_always_crashes_is_given_up_after_three_times(tmp_path: Path, asked: list[Any]) -> None:
    cleaner = Cleaner(tmp_path, Limits(700, 9))
    first, second = cleaner.waiting()
    assert [first.stem, second.stem] == NAMES
    for attempt in range(1, 4):
        assert cleaner.waiting() == [first, second], attempt
        cleaner.clean(first)
    assert cleaner.waiting() == [second]
    assert (tmp_path / "cleaned" / "b.unreadable").exists()
    module = ["-m", "wellspace_worker.files.one_photo"]
    files = [str(first), str(tmp_path / "cleaned" / "b.jpg")]
    assert asked == [([*module, *files, "700", "9"], {"check": False, "timeout": 9})] * 3


@pytest.mark.promise("K7")
def test_a_broken_helper_is_no_clean_photo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    waiting = photo(tmp_path / "incoming" / "a.photo")
    monkeypatch.setattr(subprocess, "run", lambda command, **_: subprocess.CompletedProcess(command, 1))
    cleaner = Cleaner(tmp_path, Limits(1, 1))
    for _ in range(command.MOST_ATTEMPTS):
        cleaner.clean(waiting)
    assert (tmp_path / "cleaned" / "a.unreadable").exists()


def test_the_folder_for_copies_is_made_once(tmp_path: Path) -> None:
    for _ in range(2):
        assert Cleaner(tmp_path / "new", Limits(1, 1)).waiting() == []
    assert (tmp_path / "new" / "cleaned").is_dir()


def test_the_command_explains_itself(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        command.main(["--help"])
    words = " ".join(capsys.readouterr().out.split())
    assert words.startswith("usage: wellspace-files [-h]")
    for explanation in (
        "Cleans files of participants.",
        "exchange the folder shared with the application",
        "--once stop when nothing is waiting",
        "--memory-mb MEMORY_MB most memory for one file",
        "--seconds SECONDS most time for one file",
    ):
        assert explanation in words


@pytest.mark.parametrize("option", ["--memory-mb", "--seconds"])
def test_a_limit_is_a_number(tmp_path: Path, option: str, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        command.main([str(tmp_path), "--once", option, "many"])
    assert "invalid int value: 'many'" in capsys.readouterr().err


@pytest.mark.promise("K7")
def test_a_full_disk_is_not_the_fault_of_the_photo(tmp_path: Path) -> None:
    with pytest.raises(OSError, match="nowhere"):
        one_photo.rewrite(photo(tmp_path / "in"), tmp_path / "nowhere" / "out.jpg")


def test_a_photo_that_goes_away_meanwhile_stops_nothing(tmp_path: Path, monkeypatch: Any) -> None:
    os.utime(photo(tmp_path / "incoming" / "b.photo"), (0.5, 0.5))
    gone = tmp_path / "incoming" / "a.photo"
    monkeypatch.setattr(Path, "glob", lambda folder, _: [folder / "b.photo", gone])
    assert [path.stem for path in Cleaner(tmp_path, Limits(1, 1)).waiting()] == ["a", "b"]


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
    assert [command[2].rsplit("/", 1)[1] for command, _ in asked] == ["b.photo", "a.photo"] * 2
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
