"""Euphoria content packs on disk (`backend/library/packs/*.json`) and the feed manifest that publishes them."""
import hashlib
import json
import pathlib
import re
from typing import Any

from ..config import settings

PACK_NAME = re.compile(r"^[a-z0-9][a-z0-9_]*$")


class PackError(ValueError):
    """A pack file that cannot be read (bad JSON or missing header fields)."""


def packs_dir() -> pathlib.Path:
    if settings.library_packs_dir:
        return pathlib.Path(settings.library_packs_dir)
    return pathlib.Path(__file__).resolve().parents[2] / "library" / "packs"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def pack_files(directory: pathlib.Path | None = None) -> dict[str, pathlib.Path]:
    """Pack name -> file, for every <name>.json in the packs directory (name order)."""
    d = directory or packs_dir()
    if not d.is_dir():
        return {}
    return {p.stem: p for p in sorted(d.glob("*.json")) if PACK_NAME.match(p.stem)}


def read_pack(data: bytes, name: str | None = None) -> tuple[dict, list[dict]]:
    """Parse pack bytes into (meta, items). Items get the pack's kind unless they carry their own, and the pack name."""
    try:
        doc = json.loads(data)
    except (ValueError, UnicodeDecodeError) as e:
        raise PackError(f"{name or 'pack'}: not valid JSON ({e})") from None
    if not isinstance(doc, dict):
        raise PackError(f"{name or 'pack'}: a pack is a JSON object")
    pack = doc.get("pack") or name
    missing = [k for k in ("kind", "version", "items") if not doc.get(k) and doc.get(k) != []]
    if not pack or missing:
        raise PackError(f"{pack or name or 'pack'}: missing {', '.join(missing or ['pack'])}")
    if not isinstance(doc["items"], list):
        raise PackError(f"{pack}: items must be a list")
    meta = {k: doc.get(k) for k in ("pack", "kind", "version", "title", "publisher", "sources", "review")}
    meta["pack"] = pack
    meta["version"] = str(doc["version"])
    meta["items"] = len(doc["items"])
    items = []
    for raw in doc["items"]:
        if not isinstance(raw, dict):
            raw = {"code": None, "display": str(raw)}
        items.append({**raw, "kind": raw.get("kind") or doc["kind"], "pack": pack})
    return meta, items


def manifest(directory: pathlib.Path | None = None, base_url: str = "/api/library/feed") -> dict[str, Any]:
    """The public feed: every pack on disk with version, sha256 of its exact bytes and where to download it."""
    out = []
    for name, path in pack_files(directory).items():
        data = path.read_bytes()
        entry: dict[str, Any] = {"pack": name, "sha256": sha256(data), "bytes": len(data), "url": f"{base_url}/{name}.json"}
        try:
            meta, _ = read_pack(data, name)
            entry.update({k: meta[k] for k in ("kind", "version", "title", "items", "review")})
        except PackError as e:
            entry["error"] = str(e)
        out.append(entry)
    return {"publisher": "Euphoria Health clinical content", "format": 1, "packs": out}
