"""Small HTTP client with disk cache, per-provider pacing and polite retries."""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable, Mapping
from pathlib import Path

import httpx

from .config import USER_AGENT

RETRYABLE = {429, 500, 502, 503, 504}


class FetchError(RuntimeError):
    """The request failed after all retries."""


class NotFound(FetchError):
    """The resource does not exist (HTTP 404)."""


class HttpClient:
    def __init__(
        self,
        cache_dir: Path,
        *,
        min_interval: float = 0.5,
        max_retries: int = 4,
        max_wait: float = 120.0,
        timeout: float = 70.0,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.cache_dir = cache_dir
        self.min_interval = min_interval
        self.max_retries = max_retries
        self.max_wait = max_wait
        self._sleep = sleep
        self._clock = clock
        self._last_request: float | None = None
        self.network_requests = 0
        self._client = httpx.Client(
            headers={"User-Agent": USER_AGENT},
            timeout=timeout,
            follow_redirects=True,
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> HttpClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _pace(self) -> None:
        if self._last_request is not None:
            wait = self.min_interval - (self._clock() - self._last_request)
            if wait > 0:
                self._sleep(wait)
        self._last_request = self._clock()

    def _retry_delay(self, response: httpx.Response | None, attempt: int) -> float:
        header = response.headers.get("Retry-After", "") if response is not None else ""
        delay = float(header) if header.isdigit() else 2.0 * 2**attempt
        return min(delay, self.max_wait)

    def _with_retries(self, send: Callable[[], httpx.Response], label: str,
                      retries: int | None = None) -> httpx.Response:
        reason = "unknown"
        retries = self.max_retries if retries is None else retries
        for attempt in range(retries + 1):
            self._pace()
            self.network_requests += 1
            response: httpx.Response | None = None
            try:
                response = send()
            except httpx.TransportError as exc:
                reason = f"{type(exc).__name__}: {exc}"
            else:
                if response.status_code == 404:
                    raise NotFound(f"404 for {label}")
                if response.status_code < 400:
                    return response
                reason = f"HTTP {response.status_code}"
                if response.status_code not in RETRYABLE:
                    raise FetchError(f"{reason} for {label}")
            if attempt < retries:
                self._sleep(self._retry_delay(response, attempt))
        raise FetchError(f"{reason} for {label} after {retries + 1} attempts")

    def fetch(
        self,
        url: str,
        *,
        params: Mapping[str, str] | None = None,
        form: Mapping[str, str] | None = None,
        accept: str = "application/json",
        ttl: float = 7 * 86400,
        retries: int | None = None,
        timeout: float | None = None,
    ) -> bytes:
        """GET (or POST when ``form`` is given) with a disk cache valid for ``ttl`` seconds."""
        key = hashlib.sha256(
            json.dumps([url, dict(params or {}), dict(form or {}), accept], sort_keys=True).encode()
        ).hexdigest()
        path = self.cache_dir / key[:2] / key
        if path.exists() and time.time() - path.stat().st_mtime < ttl:
            return path.read_bytes()

        def send() -> httpx.Response:
            headers = {"Accept": accept}
            limit = self._client.timeout if timeout is None else timeout
            if form is not None:
                return self._client.post(url, params=params, data=dict(form), headers=headers, timeout=limit)
            return self._client.get(url, params=params, headers=headers, timeout=limit)

        body = self._with_retries(send, url, retries).content
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(body)
        tmp.replace(path)
        return body

    def fetch_json(self, url: str, **kwargs):
        return json.loads(self.fetch(url, **kwargs))

    def download(self, url: str, target: Path) -> Path:
        """Download an immutable, versioned file once."""
        if target.exists():
            return target
        target.parent.mkdir(parents=True, exist_ok=True)
        response = self._with_retries(lambda: self._client.get(url), url)
        tmp = target.with_suffix(target.suffix + ".part")
        tmp.write_bytes(response.content)
        tmp.replace(target)
        return target
