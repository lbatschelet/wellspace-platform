"""The measurement of the speed forgives a slow computer, but no slow application."""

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
