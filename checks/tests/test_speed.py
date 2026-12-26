"""The measurement of the speed forgives a slow computer, but no slow application."""

from pathlib import Path

import pytest
import speed

FAST, SLOW = [0.1] * 100, [0.1] * 90 + [0.9] * 10


def test_one_measurement_within_the_limit_is_enough() -> None:
    results = iter([(SLOW, []), (FAST, [])])
    assert speed.fast_enough(lambda: next(results))


def test_an_application_that_is_always_slow_fails() -> None:
    results = iter([(SLOW, [])] * 3)
    assert not speed.fast_enough(lambda: next(results))
    assert next(results, None) is None


def test_a_fault_is_never_forgiven() -> None:
    with pytest.raises(SystemExit, match="1 of 200 people had a problem"):
        speed.fast_enough(lambda: (FAST, ["timed out"]))


def test_every_measurement_gets_a_new_application() -> None:
    events: list[str] = []

    class Application:
        def terminate(self) -> None:
            events.append("ends")

        def wait(self) -> None:
            events.append("is gone")

    def start(database: str, data: str) -> Application:
        events.append(f"starts with {database} and {len(list(Path(data).iterdir()))} files")
        return Application()

    results = iter([(SLOW, []), (FAST, [])])
    assert speed.fast_enough(lambda: speed.with_new_application("x_speed", start, lambda: next(results)))
    assert events == ["starts with x_speed and 0 files", "ends", "is gone"] * 2
