import os
import subprocess
import sys
from pathlib import Path

import pytest

SERVER = Path(__file__).resolve().parents[1]


@pytest.mark.promise("Q9")
def test_a_new_question_type_changes_no_other_module() -> None:
    """In a process of its own: the list of types is read once, when the application starts."""
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "tests.invented.plugin", "tests/invented/journey.py"],
        cwd=SERVER,
        env={**os.environ, "WELLSPACE_DB_NAME": f"wellspace_invented_{os.getpid()}"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stdout[-3000:]
