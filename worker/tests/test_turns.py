"""Several workers on a server with little memory."""

from pathlib import Path
from threading import Event, Thread
from typing import Any

import pytest

from tests.builders import as_glb, house, job
from wellspace_worker import command
from wellspace_worker.command import main
from wellspace_worker.jobs import taking_turns


def busy(folder: Path, monkeypatch: pytest.MonkeyPatch, *options: str) -> bool:
    """Whether a worker starts its job while another one is at work."""
    started = Event()

    def watched(*_: Any) -> None:
        started.set()

    monkeypatch.setattr(command, "run", watched)
    worker = Thread(target=main, args=([str(folder), "--once", *options],))
    with taking_turns(folder):
        worker.start()
        at_once = started.wait(0.5)
    worker.join(10)
    assert started.is_set()
    return at_once


@pytest.mark.promise("C10")
def test_a_worker_waits_for_its_turn_if_told_so(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    job(tmp_path, as_glb(house()))
    assert busy(tmp_path, monkeypatch)
    assert not busy(tmp_path, monkeypatch, "--take-turns")
    monkeypatch.setenv("WELLSPACE_TAKE_TURNS", "1")
    assert not busy(tmp_path, monkeypatch)
