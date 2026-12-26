"""Writes one recording anew. Runs as a process of its own, so that a harmful file hurts nothing else."""

from collections.abc import Iterator
from fractions import Fraction
from pathlib import Path
from typing import BinaryIO

import av
from av.audio.frame import AudioFrame

from wellspace_worker.files.alone import UnusableError, start

MOST_SECONDS = 330
"""The app stops after five minutes at most. A little more, because phones do not count exactly."""
READERS = {b"\x1a\x45\xdf\xa3": "matroska", b"ftyp": "mov"}
"""What the first or second four bytes say. Phones record WebM or MP4, and more would be more ways in."""
CODECS = {"opus", "libopus", "aac"}


def rewrite(source: Path, target: Path) -> None:
    """Only the sound goes over: no place, no time, no device, no comment. About 0.5 MB per minute."""
    part = target.with_suffix(".part")
    options = {"movflags": "+faststart", "fflags": "+bitexact"}
    with av.open(part, "w", format="ipod", options=options) as copy:
        voice = copy.add_stream("aac", layout="mono")
        for sound in _numbered(_sounds(source)):
            copy.mux(voice.encode(sound))
        copy.mux(voice.encode(None))
    part.replace(target)


def _numbered(sounds: Iterator[AudioFrame]) -> Iterator[AudioFrame]:
    """One after the other. The times in the recording may have gaps, or start anywhere."""
    samples = 0
    for sound in sounds:
        sound.pts, sound.time_base = samples, Fraction(1, sound.sample_rate)
        samples += sound.samples
        if samples > MOST_SECONDS * sound.sample_rate:
            raise UnusableError("The recording is too long")
        yield sound
    if not samples:
        raise UnusableError("There is no sound in it")


def _sounds(source: Path) -> Iterator[AudioFrame]:
    """Piece by piece. Only what is wrong with the recording is caught here, not a full disk of ours."""
    try:
        yield from _decoded(source)
    except (av.FFmpegError, ValueError) as error:
        raise UnusableError(f"{type(error).__name__}: {error}") from error


def _decoded(source: Path) -> Iterator[AudioFrame]:
    # An open file and not its name: this way it cannot lead to another one.
    with source.open("rb") as file, av.open(file, "r", format=_reader(file)) as recording:
        voice = next(iter(recording.streams.audio), None)
        if voice is None or voice.codec_context.name not in CODECS:
            raise ValueError("Not a sound that browsers record")
        yield from recording.decode(voice)


def _reader(file: BinaryIO) -> str:
    start = file.read(8)
    file.seek(0)
    for mark in (start[:4], start[4:]):
        if mark in READERS:
            return READERS[mark]
    raise ValueError("Not a recording")


if __name__ == "__main__":
    start(rewrite)
