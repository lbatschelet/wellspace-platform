"""Loads files from the official address of a source and from nowhere else."""

from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from types import TracebackType
from typing import Self
from urllib.parse import urlsplit

import httpx

from wellspace_worker.problems import Failed

AT_ONCE = 6
"""swisstopo asks for moderate use."""
ATTEMPTS = 3
NOT_FOUND = {403, 404, 204}
"""Object stores answer 403 for a file that does not exist."""


class Fetcher:
    def __init__(self, hosts: Iterable[str], transport: httpx.BaseTransport | None = None) -> None:
        self.hosts = frozenset(hosts)
        self.client = httpx.Client(
            timeout=30,
            transport=transport,
            headers={"User-Agent": "wellspace-worker"},
            follow_redirects=False,
        )
        self.pool = ThreadPoolExecutor(AT_ONCE)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None
    ) -> None:
        self.pool.shutdown()
        self.client.close()

    def get(self, url: str, **headers: str) -> bytes:
        data = self.get_if_there(url, **headers)
        if data is None:
            raise self._gone(url)
        return data

    def get_all(self, urls: Iterable[str]) -> list[bytes]:
        return list(self.pool.map(self.get, urls))

    def get_all_there(self, urls: Iterable[str], **headers: str) -> list[bytes | None]:
        return list(self.pool.map(lambda url: self.get_if_there(url, **headers), urls))

    def size(self, url: str) -> int:
        """How many bytes a file has, without fetching it."""
        answer = self._ask("HEAD", url)
        if answer is None or "Content-Length" not in answer.headers:
            raise self._gone(url)
        return int(answer.headers["Content-Length"])

    def get_if_there(self, url: str, **headers: str) -> bytes | None:
        """None if the server says that this file does not exist."""
        answer = self._ask("GET", url, **headers)
        return None if answer is None else answer.content

    def _ask(self, method: str, url: str, **headers: str) -> httpx.Response | None:
        self._check(url)
        for _ in range(ATTEMPTS):
            try:
                response = self.client.request(method, url, headers=headers)
            except httpx.TransportError:
                continue
            if response.status_code in NOT_FOUND:
                return None
            if response.is_success:
                return response
        raise Failed(
            "source_unreachable",
            f"{self._host(url)} does not answer at the moment. Please try again later. "
            "Places that are already imported keep working.",
        )

    def _gone(self, url: str) -> Failed:
        return Failed(
            "source_changed",
            f"{self._host(url)} no longer has a file we need. The source has probably changed. "
            "We have to adapt Wellspace; places that are already imported keep working.",
        )

    def _host(self, url: str) -> str:
        return urlsplit(url).hostname or ""

    def _check(self, url: str) -> None:
        if urlsplit(url).scheme != "https" or self._host(url) not in self.hosts:
            raise Failed(
                "address_not_official", f"The source points to {self._host(url)}, which is not on its sheet."
            )
