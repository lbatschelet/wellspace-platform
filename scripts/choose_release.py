"""Chooses the version that a server should run. Prints its tag, or nothing if there is none yet.

    curl https://api.github.com/repos/<owner>/<name>/releases | python3 -I scripts/choose_release.py releases

The argument is the server's setting WELLSPACE_UPDATES: `pre-releases` for the newest version of all,
`releases` for the newest full release, or one version such as `v0.4.0`. Needs nothing but Python.
"""

import json
import re
import sys

NUMBERS = re.compile(r"v(\d+)\.(\d+)\.(\d+)")
"""Other tags are not versions of ours."""


def numbers(tag: str) -> tuple[int, ...]:
    """As numbers, because 0.10.0 is newer than 0.9.0."""
    found = NUMBERS.fullmatch(tag)
    return tuple(int(number) for number in found.groups()) if found else ()


def choose(releases: list[dict[str, object]], follows: str) -> str:
    fixed = bool(numbers(follows))
    if not fixed and follows not in ("pre-releases", "releases"):
        sys.exit(f"WELLSPACE_UPDATES in .env must be pre-releases, releases or a version, not '{follows}'.")
    tags = [
        str(release["tag_name"]) for release in releases if follows != "releases" or not release["prerelease"]
    ]
    if fixed and follows not in tags:
        sys.exit(f"There is no release {follows}.")
    return follows if fixed else max(filter(numbers, tags), key=numbers, default="")


if __name__ == "__main__":
    sys.stdout.write(choose(json.load(sys.stdin), sys.argv[1]))
