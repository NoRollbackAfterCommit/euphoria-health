"""Adapter contract. One adapter per `library.source.adapter`:

    check_latest()          -> a newer version string, or None when the library is current (or the source cannot be checked)
    fetch(version)          -> Batch (iterable of items) for that version; NeedsUpload when the publisher only ships files
    parse_upload(file, name)-> Batch from a release file an administrator uploaded
    verify_code(code)       -> {"found", "active", "display"} from the publisher's online service, or None when unavailable

Every network call goes through `self.http` (an httpx.Client with a timeout); tests pass a client built on
httpx.MockTransport, so nothing here reaches the network in tests.
"""
import re
from datetime import date
from typing import Any, BinaryIO

import httpx

from ...config import settings
from ..pipeline import Batch


class NeedsUpload(RuntimeError):
    """The source has (or may have) a new release that an administrator must download and upload."""


def make_client() -> httpx.Client:
    return httpx.Client(timeout=settings.library_timeout_seconds, follow_redirects=True,
                        headers={"User-Agent": "EuphoriaHealth-Library/1.0"})


class Adapter:
    can_check = False  # has an online release check (the worker runs it when EH_LIBRARY_SYNC=on)
    can_upload = False
    online_verify = False

    def __init__(self, source: dict, client: httpx.Client | None = None, current_version: str | None = None):
        self.source = source
        self.key = source["key"]
        self.current_version = current_version
        self._client = client

    @property
    def http(self) -> httpx.Client:
        if self._client is None:
            self._client = make_client()
        return self._client

    def configured(self) -> bool:
        return True

    def not_configured_message(self) -> str:
        return f"{self.source.get('name') or self.key}: credentials are not set"

    def check_latest(self) -> str | None:
        return None

    def fetch(self, version: str) -> Batch:
        raise NeedsUpload(f"{self.source.get('name') or self.key} {version}: download the release file from the publisher and upload it here")

    def parse_upload(self, file: BinaryIO, filename: str = "", version: str | None = None) -> Batch:
        raise NeedsUpload(f"{self.source.get('name') or self.key} has no file upload")

    def verify_code(self, code: str) -> dict | None:
        return None


def version_from(name: str, pattern: str = r"(\d+\.\d+(?:\.\d+)?)", default: str | None = None) -> str:
    m = re.search(pattern, name or "")
    return m.group(1) if m else (default if default is not None else date.today().isoformat())


def header_map(fields: list[str] | None) -> dict[str, str]:
    """Normalised header -> original header (lower case, spaces and dashes to underscores)."""
    return {re.sub(r"[\s\-]+", "_", (f or "").strip().lower()): f for f in (fields or [])}


def pick(row: dict, headers: dict[str, str], *names: str) -> Any:
    for n in names:
        h = headers.get(n)
        if h is not None and row.get(h) not in (None, ""):
            return row[h].strip() if isinstance(row[h], str) else row[h]
    return None


def slug_code(text: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", text.upper()).strip("_")[:80]
