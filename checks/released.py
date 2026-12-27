"""The releases that servers run now: the newest of all, and the newest full one. Their database is changed by
the next release. Servers with a full release skip the pre-releases after it, so both count.
"""

import os
import re
import subprocess
from pathlib import Path


def tags(root: Path) -> list[str]:
    """None if nothing was released yet. They are there as tags in this repository afterwards."""

    def run(*command: str, given: str = "") -> str:
        return subprocess.run(
            command, cwd=root, input=given, check=True, stdout=subprocess.PIPE, text=True
        ).stdout.strip()

    address = run("git", "config", "remote.origin.url")
    name = re.sub(r"^.*github\.com[:/]|\.git$", "", address)
    # GitHub's computers share the few questions that are free without a token.
    token = os.environ.get("GH_TOKEN")
    releases = run(
        *("curl", "--fail", "--silent", "--show-error", "--max-time", "60", "--header", "@-"),
        f"https://api.github.com/repos/{name}/releases?per_page=100",
        given=f"Authorization: Bearer {token}\n" if token else "",
    )
    choose = ("python3", "-I", str(Path(__file__).resolve().parents[1] / "scripts/choose_release.py"))
    found = {run(*choose, follows, given=releases) for follows in ("pre-releases", "releases")} - {""}
    for tag in found:
        run("git", "fetch", "--quiet", "origin", f"refs/tags/{tag}:refs/tags/{tag}")
    return sorted(found)
