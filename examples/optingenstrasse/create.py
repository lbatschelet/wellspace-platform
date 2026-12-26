"""Creates the example on a running platform, through the same interface as the studio.

    python3 examples/optingenstrasse/create.py https://test.example.org you@example.org

Needs only Python itself.
"""

import getpass
import json
import sys
import time
import urllib.error
import urllib.request
from http.cookiejar import CookieJar
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent
SURVEYS = {"optingenstrasse": "survey.json", "optingenstrasse-short": "short.json"}
BOUNDARY = [[2_600_720, 1_200_290], [2_600_880, 1_200_240], [2_601_010, 1_200_680], [2_600_850, 1_200_720]]
PATIENCE_S = 300


class Studio:
    def __init__(self, address: str) -> None:
        self.address = address.rstrip("/")
        self.cookies = CookieJar()
        self.browser = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cookies))

    def send(self, method: str, path: str, body: Any = None) -> Any:
        headers = {"Content-Type": "application/json", "Referer": f"{self.address}/studio"}
        for cookie in self.cookies:
            if cookie.name.endswith("csrftoken"):
                headers["X-CSRFToken"] = cookie.value or ""
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"{self.address}/api/studio{path}", data, headers, method=method)
        try:
            with self.browser.open(request, timeout=30) as reply:
                return json.loads(reply.read() or b"null")
        except urllib.error.HTTPError as error:
            sys.exit(f"{method} {path}: {error.code} {error.read().decode(errors='replace')}")


def import_street(studio: Studio, project: str) -> str:
    place: str = studio.send("POST", f"{project}/places", {"name": "Optingenstrasse, Bern"})["id"]
    task = {"kind": "area", "source": "swisstopo", "boundary": BOUNDARY}
    studio.send("POST", f"{project}/places/{place}/imports", {"task": task})
    end = time.monotonic() + PATIENCE_S
    while time.monotonic() < end:
        version = studio.send("GET", f"{project}/places/{place}")["versions"][-1]
        if version["state"] == "ready":
            return place
        if version["state"] != "working":
            sys.exit(f"The import was {version['state']}: {version['problems']}")
        time.sleep(2)
    sys.exit("The import takes too long. Is the worker running?")


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    studio = Studio(sys.argv[1])
    studio.send("GET", "/session")
    studio.send("POST", "/login", {"email": sys.argv[2], "password": getpass.getpass()})
    project = "/projects/" + studio.send("POST", "/projects", {"name": "Optingenstrasse (Test)"})["id"]
    place = import_street(studio, project)
    for key, file in SURVEYS.items():
        document = {**json.loads((HERE / file).read_text()), "place": place}
        draft = studio.send("POST", f"{project}/surveys", {"key": key, "document": document})
        studio.send("POST", f"{project}/surveys/{draft['id']}/publish", {"revision": draft["revision"]})
        sys.stdout.write(f"{studio.address}/s/{key}\n")


if __name__ == "__main__":
    main()
