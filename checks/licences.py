"""Every package we use must have a licence that fits AGPL-3.0.

<python of a part> checks/licences.py       the Python packages installed there
pnpm licenses list --json --prod | python3 checks/licences.py --web
"""

import json
import re
import sys
from importlib.metadata import Distribution, distributions

FITTING = {
    "0BSD", "AGPL-3.0-only", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "CC0-1.0", "ISC", "LGPL-3.0-only",
    "MIT", "MIT-0", "MIT-CMU", "MPL-2.0", "OFL-1.1", "PSF-2.0", "Zlib",
}  # fmt: skip
# Older packages use these names. "BSD License" may be any of the three, and all fit.
OLD_NAMES = {
    "Apache Software License": "Apache-2.0",
    "BSD License": "BSD-3-Clause",
    "MIT License": "MIT",
    "Mozilla Public License 2.0 (MPL 2.0)": "MPL-2.0",
    "Python Software Foundation License": "PSF-2.0",
}


def fits(licence: str) -> bool:
    """`A OR B` needs one that fits, `A AND B` needs both."""
    return any(
        all(name in FITTING for name in re.split(r"\s+AND\s+", choice))
        for choice in re.split(r"\s+OR\s+", licence.strip("()"))
    )


def licence_of(package: Distribution) -> str:
    data = package.metadata
    if expression := data.get("License-Expression"):
        return expression
    named = [c.split(" :: ")[-1] for c in data.get_all("Classifier") or [] if c.startswith("License ::")]
    return " AND ".join(OLD_NAMES.get(name, name) for name in named) or data.get("License") or "none named"


def main(arguments: list[str]) -> int:
    if arguments == ["--web"]:
        found = {p["name"]: licence for licence, group in json.load(sys.stdin).items() for p in group}
    else:
        found = {package.metadata["Name"]: licence_of(package) for package in distributions()}
    wrong = {name: licence for name, licence in sorted(found.items()) if not fits(licence)}
    sys.stdout.write(
        "".join(f"{name}: {licence} is not known to fit AGPL-3.0\n" for name, licence in wrong.items())
    )
    return int(bool(wrong))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
