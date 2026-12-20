"""Euphoria content packs. With EH_LIBRARY_FEED_URL set, pull the central server's feed manifest, download every pack
whose sha256 differs from what this server last published, and check each download's sha256 against the manifest.
With it empty, read this server's own packs directory (the server publishes its own packs)."""
import hashlib
from urllib.parse import urljoin

from ...config import settings
from .. import packs as packfiles
from ..pipeline import Batch, pack_batch
from .base import Adapter


class FeedError(RuntimeError):
    """The feed answered with something we cannot trust (bad manifest, sha256 mismatch)."""


class FeedAdapter(Adapter):
    can_check = True

    def __init__(self, source, client=None, current_version=None, feed_url: str | None = None, directory=None):
        super().__init__(source, client, current_version)
        self.feed_url = settings.library_feed_url.strip() if feed_url is None else feed_url
        self.directory = directory
        self._changed: list[dict] | None = None

    def manifest(self) -> dict:
        if not self.feed_url:
            return packfiles.manifest(self.directory)
        r = self.http.get(self.feed_url)
        r.raise_for_status()
        data = r.json()
        if not isinstance(data, dict) or not isinstance(data.get("packs"), list):
            raise FeedError("The feed manifest has no packs list")
        return data

    def changed(self) -> list[dict]:
        known = (self.source.get("state") or {}).get("packs") or {}
        self._changed = [p for p in self.manifest()["packs"]
                         if p.get("sha256") and not p.get("error") and known.get(p["pack"], {}).get("sha256") != p["sha256"]]
        return self._changed

    def check_latest(self) -> str | None:
        changed = self.changed()
        if not changed:
            return None
        return max((str(p.get("version") or "") for p in changed), default="") or "new"

    def download(self, entry: dict) -> bytes:
        name = entry["pack"]
        if not self.feed_url:
            path = packfiles.pack_files(self.directory).get(name)
            if not path:
                raise FeedError(f"Pack {name} is not on disk")
            data = path.read_bytes()
        else:
            url = urljoin(self.feed_url if self.feed_url.endswith("/") else self.feed_url + "/", entry.get("url") or f"{name}.json")
            r = self.http.get(url)
            r.raise_for_status()
            data = r.content
        digest = hashlib.sha256(data).hexdigest()
        if digest != entry["sha256"]:
            raise FeedError(f"Pack {name}: sha256 {digest[:12]} does not match the manifest ({entry['sha256'][:12]})")
        return data

    def fetch(self, version: str) -> Batch:
        entries = self._changed if self._changed is not None else self.changed()
        return pack_batch([(self.download(e), e["pack"]) for e in entries])
