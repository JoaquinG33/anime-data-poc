"""Contract every data provider implements. Adding a provider means adding one module."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from ..http_client import HttpClient
from ..models import SourceRecord


class Provider(Protocol):
    name: str
    license_id: str
    min_interval: float  # seconds between requests, from the provider's published limits

    def fetch(self, http: HttpClient, work_dir: Path) -> Iterator[SourceRecord]:
        """Yield normalised records. Must not read from, or refer to, any other provider."""
        ...


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
