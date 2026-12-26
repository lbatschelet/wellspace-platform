"""Contract C: what the worker promises the application."""

import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from threading import Timer
from typing import Any

import pytest

from tests.builders import JOB_ID, as_glb, house, job, model_task
from tests.viewing import document
from wellspace_worker import command, confined, contracts, jobs, one_job
from wellspace_worker.area import contract as area
from wellspace_worker.command import main
from wellspace_worker.jobs import Limits, run, waiting
from wellspace_worker.problems import Failed, Refused

LIMITS = Limits()


def result_of(folder: Path, limits: Limits = LIMITS) -> dict[str, Any]:
    result = run(folder, limits)
    assert result is not None
    contracts.check("job-result", document(folder, "result.json"))
    return result


@pytest.mark.promise("C1")
def test_a_good_model_is_finished_a_bad_one_refused_a_broken_job_failed(tmp_path: Path) -> None:
    good = job(tmp_path / "a", as_glb(house()))
    assert result_of(good)["outcome"] == "finished"
    bad = job(tmp_path / "b", b"this is not a model")
    assert result_of(bad)["outcome"] == "refused"
    broken = job(tmp_path / "c", as_glb(house()))
    (broken / "job.json").write_text("{")
    assert result_of(broken) == {
        **result_of(broken),
        "job": JOB_ID,
        "outcome": "failed",
    }


@pytest.mark.promise("C1")
def test_a_fault_in_our_own_code_still_gives_a_result(tmp_path: Path) -> None:
    folder = job(tmp_path, as_glb(house()))
    (folder / "input" / "model.glb").unlink()
    result = result_of(folder)
    assert result["outcome"] == "failed"
    assert "internal_error" in [problem["code"] for problem in result["problems"]]


@pytest.mark.promise("C1")
def test_a_job_interrupted_by_a_restart_is_done_afresh(tmp_path: Path) -> None:
    folder = job(tmp_path, as_glb(house()))
    (folder / "output").mkdir()
    (folder / "output" / "half-written.glb").write_bytes(b"x")
    (folder / ".attempts").write_text("1")
    assert waiting(tmp_path) == [folder]
    assert result_of(folder)["outcome"] == "finished"
    assert not (folder / "output" / "half-written.glb").exists()
    assert waiting(tmp_path) == []


@pytest.mark.promise("C6")
def test_the_worker_with_internet_access_never_takes_an_upload(tmp_path: Path) -> None:
    upload = job(tmp_path / "a", as_glb(house()))
    unreadable, area = tmp_path / "a" / "unreadable", tmp_path / "a" / "area"
    for folder, content in ((unreadable, "{"), (area, json.dumps({"task": {"kind": "area"}}))):
        folder.mkdir()
        (folder / "job.json").write_text(content)
    assert waiting(tmp_path / "a", only="area") == [area]
    assert set(waiting(tmp_path / "a", only="model")) == {upload, unreadable}


@pytest.mark.promise("C1")
def test_a_job_that_keeps_stopping_the_worker_is_given_up(tmp_path: Path) -> None:
    folder = job(tmp_path, as_glb(house()))
    (folder / ".attempts").write_text(str(jobs.MOST_ATTEMPTS))
    result = result_of(folder)
    assert (result["outcome"], result["problems"][0]["code"]) == ("failed", "interrupted")


@pytest.mark.promise("C2")
def test_the_same_job_twice_gives_one_result(tmp_path: Path) -> None:
    folder = job(tmp_path / "first", as_glb(house()))
    first = result_of(folder)
    written = (folder / "result.json").stat().st_mtime_ns
    assert result_of(folder) == first
    assert (folder / "result.json").stat().st_mtime_ns == written

    again = job(tmp_path / "second", as_glb(house()))
    result_of(again)
    names = sorted(path.name for path in (folder / "output").iterdir())
    assert names == sorted(path.name for path in (again / "output").iterdir())
    for name in names:
        assert (folder / "output" / name).read_bytes() == (again / "output" / name).read_bytes()


@pytest.mark.promise("C2")
def test_two_workers_never_do_the_same_job(tmp_path: Path) -> None:
    folder = job(tmp_path, as_glb(house()))
    with jobs._claimed(folder) as mine:
        assert mine
        assert run(folder, LIMITS) is None
    assert not (folder / "result.json").exists()


@pytest.mark.promise("C4")
def test_the_result_appears_only_when_every_file_is_there(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = job(tmp_path, as_glb(house()))
    seen: list[set[str]] = []
    rename = Path.replace

    def watching(self: Path, target: Path) -> Path:
        assert not (folder / "result.json").exists()
        json.loads(self.read_text())
        seen.append({path.name for path in (folder / "output").iterdir()})
        return rename(self, target)

    monkeypatch.setattr(Path, "replace", watching)
    result_of(folder)
    assert {"place.json", "tileset.json"} < seen[0]


@pytest.mark.promise("C4")
def test_a_refused_job_leaves_no_half_place(tmp_path: Path) -> None:
    task = model_task(as_glb(house()), [[0, 0, 0], [20, 0, 0], [20, 10, 6]])
    task["reference_points"][2]["position"]["e"] += 500
    folder = job(tmp_path, as_glb(house()), task)
    assert result_of(folder)["outcome"] == "refused"
    assert not (folder / "output").exists()


@pytest.mark.promise("C5")
def test_the_upload_stays_as_it_was(tmp_path: Path) -> None:
    data = as_glb(house())
    folder = job(tmp_path, data)
    result_of(folder)
    assert [path.name for path in (folder / "input").iterdir()] == ["model.glb"]
    assert (folder / "input" / "model.glb").read_bytes() == data


OFFLINE = """
import socket
from wellspace_worker.confined import forbid_internet
forbid_internet()
for attempt in (
    lambda: socket.create_connection(("127.0.0.1", {port})),
    lambda: socket.getaddrinfo("example.com", 443),
    lambda: socket.socket().sendto(b"x", ("127.0.0.1", {port})),
):
    try:
        attempt()
    except PermissionError:
        continue
    raise SystemExit("a connection was possible")
"""


@pytest.mark.promise("C6")
def test_a_process_that_opens_uploads_cannot_connect_anywhere() -> None:
    with socket.create_server(("127.0.0.1", 0)) as server:
        code = OFFLINE.format(port=server.getsockname()[1])
        done = subprocess.run([sys.executable, "-c", code], check=False, capture_output=True, text=True)  # noqa: S603 - our own code
    assert done.returncode == 0, done.stderr


@pytest.mark.promise("C6")
def test_uploads_are_opened_only_after_the_internet_is_gone(tmp_path: Path) -> None:
    """The real process, watched from inside: opening a connection while the model is read fails the job."""
    data = as_glb(house())
    folder = job(tmp_path, data)
    code = (
        "import socket, sys\n"
        "from wellspace_worker import model, one_job\n"
        "def curious(*_):\n"
        "    socket.create_connection(('127.0.0.1', 9))\n"
        "model.read_glb = curious\n"
        f"sys.argv = ['one_job', {str(folder)!r}, '6000', '60']\n"
        "one_job.main()\n"
    )
    done = subprocess.run([sys.executable, "-c", code], check=True, capture_output=True, text=True)  # noqa: S603 - our own code
    assert "PermissionError" in done.stderr
    assert document(folder, "child-result.json")["outcome"] == "failed"


@pytest.mark.promise("C7")
def test_the_worker_needs_no_database_and_no_password(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It runs with an empty environment and without any code of the application. See also import-linter."""
    folder = job(tmp_path, as_glb(house()))
    for name in ("DATABASE_URL", "PGPASSWORD", "DJANGO_SETTINGS_MODULE"):
        monkeypatch.delenv(name, raising=False)
    assert result_of(folder)["outcome"] == "finished"
    code = "import sys, wellspace_worker.command, wellspace_worker.one_job, wellspace_worker.area.importer\n"
    code += "print([n for n in sys.modules if n.split('.')[0] in ('django', 'psycopg', 'wellspace')])"
    done = subprocess.run([sys.executable, "-c", code], check=True, capture_output=True, text=True)  # noqa: S603 - our own code
    assert done.stdout.strip() == "[]"


@pytest.mark.promise("C8", "C1")
@pytest.mark.parametrize("limits", [Limits(memory_mb=150), Limits(seconds=0)], ids=["memory", "time"])
def test_a_job_that_takes_too_much_is_stopped_and_the_worker_goes_on(tmp_path: Path, limits: Limits) -> None:
    folder = job(tmp_path / "a", as_glb(house()))
    result = result_of(folder, limits)
    assert result["outcome"] == "refused"
    assert result["problems"][0]["code"] in {"too_much_work", "too_much_memory"}
    assert result_of(job(tmp_path / "b", as_glb(house())))["outcome"] == "finished"


@pytest.mark.promise("C8")
def test_a_job_that_only_waits_is_stopped_too(tmp_path: Path) -> None:
    """Waiting uses no processor time, so only the clock can stop it."""
    folder = job(tmp_path, as_glb(house()))
    model = folder / "input" / "model.glb"
    model.unlink()
    os.mkfifo(model)
    # Without a limit the job would wait for ever. This ends it, but with another result.
    writer = Timer(15, lambda: os.close(os.open(model, os.O_RDWR)))
    writer.start()
    assert result_of(folder, Limits(seconds=5))["problems"][0]["code"] == "too_much_work"
    writer.cancel()


@pytest.mark.promise("C8")
def test_an_import_lets_surveys_go_first() -> None:
    code = "import os; from wellspace_worker.confined import limit; limit(1000, 10); print(os.nice(0))"
    done = subprocess.run([sys.executable, "-c", code], check=True, capture_output=True, text=True)  # noqa: S603 - our own code
    assert int(done.stdout) == os.nice(0) + 10


@pytest.mark.promise("C9")
def test_the_result_reports_size_dimensions_and_fit(tmp_path: Path) -> None:
    data = as_glb(house())
    task = model_task(data)
    task["reference_points"][0]["position"]["e"] += 0.3
    report = result_of(job(tmp_path, data, task))["report"]
    assert report["input_bytes"] == len(data)
    assert report["dimensions_m"] == pytest.approx([20, 10, 9], abs=0.3)
    assert 0.1 < report["reference_error_m"] < 0.3
    assert report["triangles"] > 0
    assert report["seconds"] >= 0


def test_the_command_does_what_is_waiting(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    job(tmp_path, as_glb(house()))
    assert main([str(tmp_path), "--once"]) == 0
    assert capsys.readouterr().out == f"{JOB_ID}: finished\n"
    shutil.rmtree(tmp_path / JOB_ID)
    assert main([str(tmp_path), "--once"]) == 0


@pytest.mark.promise("C1")
def test_a_job_with_an_odd_name_still_ends(tmp_path: Path) -> None:
    folder = tmp_path / "not-a-number"
    folder.mkdir()
    (folder / "job.json").write_text("{}")
    assert result_of(folder)["job"] == jobs.NO_ID


@pytest.mark.promise("C1")
@pytest.mark.parametrize(
    ("trouble", "outcome", "code"),
    [
        (Refused("a", "b"), "refused", "a"),
        (Failed("c", "d"), "failed", "c"),
        (MemoryError(), "refused", "too_much_memory"),
        (ZeroDivisionError(), "failed", "internal_error"),
    ],
)
def test_every_kind_of_trouble_becomes_a_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, trouble: Exception, outcome: str, code: str
) -> None:
    def stumble(_: Any) -> Any:
        raise trouble

    monkeypatch.setattr(area, "import_area", stumble)
    task = {"kind": "area", "source": "swisstopo", "boundary": [[0, 0], [1, 0], [0, 1]]}
    result = one_job.do({"id": JOB_ID, "task": task}, tmp_path)
    contracts.check("job-result", result)
    assert (result["outcome"], result["problems"][0]["code"]) == (outcome, code)


@pytest.mark.promise("C6")
def test_only_connections_are_forbidden() -> None:
    confined.refuse_internet("open", ())
    with pytest.raises(PermissionError):
        confined.refuse_internet("socket.connect", ())


@pytest.mark.promise("C2")
def test_the_command_leaves_a_job_that_another_worker_has(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    class WaitedError(Exception):
        pass

    def stop(seconds: float) -> None:
        assert seconds == command.PAUSE_S
        raise WaitedError

    monkeypatch.setattr("time.sleep", stop)
    folder = job(tmp_path, as_glb(house()))
    with jobs._claimed(folder), pytest.raises(WaitedError):
        main([str(tmp_path)])
    assert capsys.readouterr().out == ""
