"""Contract K as far as the helper keeps it: voice memos of participants are written anew."""

from pathlib import Path
from typing import Any

import av
import numpy as np
import pytest

from wellspace_worker.files import one_recording
from wellspace_worker.files.alone import UnusableError

RECORDED = Path(__file__).parent / "recorded"
RATE = 48_000
PHONES = {"webm": ("webm", "libopus"), "mp4": ("mp4", "aac")}
"""What Android phones and iPhones record."""


def tone(seconds: float, channels: int = 1, height: float = 440) -> Any:
    wave = 0.3 * np.sin(2 * np.pi * height * np.arange(round(seconds * RATE)) / RATE)
    return np.tile(wave.astype(np.float32), (channels, 1))


def recording(
    path: Path, sound: Any, phone: str = "webm", *, starts_at: int = 0, codec: str = "", rate: int = RATE
) -> Path:
    """As a phone would send it, with data nobody asked for."""
    container, usual = PHONES.get(phone, (phone, ""))
    layout = "mono" if len(sound) == 1 else "stereo"
    with av.open(path, "w", format=container) as file:
        file.metadata.update(title="SecretTitle", comment="SecretComment", location="SecretPlace")
        stream: Any = file.add_stream(codec or usual, rate=rate, layout=layout)
        frame = av.AudioFrame.from_ndarray(sound, format="fltp", layout=layout)
        frame.sample_rate, frame.pts = rate, starts_at
        file.mux(stream.encode(frame))
        file.mux(stream.encode(None))
    return path


def heard(path: Path) -> tuple[Any, Any]:
    """The sound in a clean copy, and what is known about it."""
    with av.open(path) as file:
        [stream] = file.streams
        assert isinstance(stream, av.AudioStream)
        about = (
            file.format.name,
            stream.codec_context.name,
            stream.codec_context.layout.name,
            stream.codec_context.rate,
        )
        return np.concatenate([frame.to_ndarray() for frame in file.decode(stream)], axis=1)[0], about


def loudest(sound: Any) -> float:
    """The height of the loudest tone."""
    return float(np.argmax(np.abs(np.fft.rfft(sound))) * RATE / len(sound))


@pytest.mark.promise("K5")
@pytest.mark.parametrize("phone", PHONES)
def test_only_the_sound_survives(tmp_path: Path, phone: str) -> None:
    source = recording(tmp_path / "in", tone(2), phone)
    assert b"Secret" in source.read_bytes()
    one_recording.rewrite(source, tmp_path / "out.m4a")
    copy = (tmp_path / "out.m4a").read_bytes()
    assert b"Secret" not in copy
    sound, about = heard(tmp_path / "out.m4a")
    assert about == ("mov,mp4,m4a,3gp,3g2,mj2", "aac", "mono", RATE)
    assert len(sound) / RATE == pytest.approx(2, abs=0.05)
    assert loudest(sound) == pytest.approx(440, abs=2)
    assert np.abs(sound).max() == pytest.approx(0.3, abs=0.05)
    # A browser can begin to play before it has all of it.
    assert copy.index(b"moov") < copy.index(b"mdat")
    assert [path.name for path in tmp_path.iterdir() if path.suffix == ".part"] == []


def test_what_a_real_browser_recorded_is_read(tmp_path: Path) -> None:
    """It comes in pieces, and says nowhere how long it is."""
    one_recording.rewrite(RECORDED / "memo.webm", tmp_path / "out.m4a")
    sound, about = heard(tmp_path / "out.m4a")
    assert about[1:] == ("aac", "mono", RATE)
    assert 2 < len(sound) / RATE < 4
    assert np.abs(sound).max() > 0.1


def test_a_minute_takes_half_a_megabyte(tmp_path: Path) -> None:
    noise = np.random.default_rng(1).normal(0, 0.1, (1, 60 * RATE)).astype(np.float32)
    one_recording.rewrite(recording(tmp_path / "in", noise), tmp_path / "out.m4a")
    assert (tmp_path / "out.m4a").stat().st_size == pytest.approx(490_000, rel=0.1)


def test_both_sides_of_a_stereo_recording_are_heard(tmp_path: Path) -> None:
    both = np.concatenate([tone(1), tone(1, height=1000)])
    one_recording.rewrite(recording(tmp_path / "in", both), tmp_path / "out.m4a")
    sound, _ = heard(tmp_path / "out.m4a")
    strength = np.abs(np.fft.rfft(sound[:RATE]))
    assert min(strength[440], strength[1000]) > 20 * strength[700]


def test_a_recording_with_another_rate_keeps_its_length_and_height(tmp_path: Path) -> None:
    source = recording(tmp_path / "in", tone(2, 2), "mp4", rate=44_100)
    one_recording.rewrite(source, tmp_path / "out.m4a")
    sound, about = heard(tmp_path / "out.m4a")
    assert about[2:] == ("mono", RATE)
    assert len(sound) / RATE == pytest.approx(2 * RATE / 44_100, abs=0.05)
    assert loudest(sound) == pytest.approx(440 * 44_100 / RATE, abs=2)


def test_of_a_film_only_the_sound_is_used(tmp_path: Path) -> None:
    source = tmp_path / "in"
    with av.open(source, "w", format="mp4") as file:
        picture, voice = (
            file.add_stream("mpeg4", rate=1, width=16, height=16),
            file.add_stream("aac", rate=RATE),
        )
        file.mux(picture.encode(av.VideoFrame(16, 16, "yuv420p")))
        file.mux(picture.encode(None))
        frame = av.AudioFrame.from_ndarray(tone(1, 2), format="fltp", layout="stereo")
        frame.sample_rate = RATE
        file.mux(voice.encode(frame))
        file.mux(voice.encode(None))
    one_recording.rewrite(source, tmp_path / "out.m4a")
    assert loudest(heard(tmp_path / "out.m4a")[0]) == pytest.approx(440, abs=2)


@pytest.mark.promise("K4")
def test_the_reader_does_not_guess_what_it_opens(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sources = {name: recording(tmp_path / name, tone(1), name) for name in PHONES}
    opened, readers = av.open, []

    def spy(file: Any, *mode: Any, **options: Any) -> Any:
        readers.append(options["format"])
        return opened(file, *mode, **options)

    monkeypatch.setattr(av, "open", spy)
    for source in sources.values():
        one_recording.rewrite(source, tmp_path / "out.m4a")
    assert readers == ["ipod", "matroska", "ipod", "mov"]


def test_a_recording_whose_time_starts_late_starts_at_once(tmp_path: Path) -> None:
    source = recording(tmp_path / "in", tone(1), starts_at=30 * RATE)
    one_recording.rewrite(source, tmp_path / "out.m4a")
    with av.open(tmp_path / "out.m4a") as copy:
        assert copy.duration is not None
        assert copy.duration / av.time_base == pytest.approx(1, abs=0.05)


@pytest.mark.promise("K4", "K7")
@pytest.mark.parametrize("trouble", ["text", "empty", "half", "wav", "flac", "no sound"])
def test_what_no_phone_records_is_refused(tmp_path: Path, trouble: str) -> None:
    source = tmp_path / "in"
    if trouble == "wav":
        recording(source, tone(1), "wav", codec="pcm_s16le")
    elif trouble == "flac":
        recording(source, tone(1), "matroska", codec="flac")
    elif trouble == "no sound":
        with av.open(source, "w", format="webm") as file:
            picture = file.add_stream("libvpx-vp9", rate=1, width=16, height=16, pix_fmt="yuv420p")
            file.mux(picture.encode(av.VideoFrame(16, 16, "yuv420p")))
            file.mux(picture.encode(None))
    else:
        content = recording(source, tone(1), "mp4").read_bytes()
        starts = {"text": b"#EXTM3U\nfile:///etc/passwd", "empty": b"", "half": content[:200]}
        source.write_bytes(starts[trouble])
    with pytest.raises(UnusableError, match=r"^\w+: .+"):
        one_recording.rewrite(source, tmp_path / "out.m4a")
    assert not (tmp_path / "out.m4a").exists()


@pytest.mark.promise("K7")
def test_a_recording_without_a_single_tone_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = recording(tmp_path / "in", tone(1))
    monkeypatch.setattr(one_recording, "_decoded", lambda _: iter([]))
    with pytest.raises(UnusableError, match=r"^There is no sound in it$"):
        one_recording.rewrite(source, tmp_path / "out.m4a")


@pytest.mark.promise("K7")
def test_a_recording_may_be_as_long_as_allowed_and_no_longer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = recording(tmp_path / "in", tone(1))
    with av.open(source) as file:
        samples = sum(frame.samples for frame in file.decode(audio=0))
    monkeypatch.setattr(one_recording, "MOST_SECONDS", samples / RATE)
    one_recording.rewrite(source, tmp_path / "out.m4a")
    monkeypatch.setattr(one_recording, "MOST_SECONDS", (samples - 1) / RATE)
    with pytest.raises(UnusableError, match=r"^The recording is too long$"):
        one_recording.rewrite(source, tmp_path / "out.m4a")


@pytest.mark.promise("K7")
def test_a_full_disk_is_not_the_fault_of_the_recording(tmp_path: Path) -> None:
    with pytest.raises(OSError, match="nowhere"):
        one_recording.rewrite(recording(tmp_path / "in", tone(1)), tmp_path / "nowhere" / "out.m4a")
