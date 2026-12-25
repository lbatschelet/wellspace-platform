"""A small browser for the checks: keeps cookies and speaks JSON. Needs only Python itself."""

import http.client
import json
import uuid
from typing import Any
from urllib.parse import urlsplit


class RefusedError(Exception):
    pass


class Browser:
    def __init__(self, address: str) -> None:
        self.host = urlsplit(address).netloc
        self.connection = http.client.HTTPConnection(self.host, timeout=30)
        self.cookies: dict[str, str] = {}

    def send(self, method: str, path: str, body: Any = None, form: dict[str, Any] | None = None) -> Any:
        headers = {"Cookie": "; ".join(f"{key}={value}" for key, value in self.cookies.items())}
        if "csrftoken" in self.cookies:
            headers["X-CSRFToken"] = self.cookies["csrftoken"]
        data = None
        if form is not None:
            data, headers["Content-Type"] = _multipart(form)
        elif body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
        self.connection.request(method, path, data, headers)
        reply = self.connection.getresponse()
        content = reply.read()
        for line in reply.headers.get_all("Set-Cookie") or []:
            key, _, value = line.partition(";")[0].partition("=")
            self.cookies[key] = value
        if reply.status >= 400:
            raise RefusedError(f"{method} {path}: {reply.status} {content[:500].decode(errors='replace')}")
        is_json = "json" in reply.headers.get("Content-Type", "")
        return json.loads(content) if is_json and content else content

    def sign_in(self, email: str, password: str) -> None:
        self.send("GET", "/api/studio/session")
        self.send("POST", "/api/studio/login", {"email": email, "password": password})


def _multipart(form: dict[str, Any]) -> tuple[bytes, str]:
    border = uuid.uuid4().hex
    parts = []
    for name, value in form.items():
        is_file = isinstance(value, bytes)
        file = f'; filename="{name}.glb"\r\nContent-Type: model/gltf-binary' if is_file else ""
        head = f'--{border}\r\nContent-Disposition: form-data; name="{name}"{file}\r\n\r\n'
        parts += [head.encode(), value if is_file else value.encode(), b"\r\n"]
    return b"".join([*parts, f"--{border}--\r\n".encode()]), f"multipart/form-data; boundary={border}"
