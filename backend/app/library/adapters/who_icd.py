"""WHO ICD-11 (MMS) and ICD-10 through the WHO ICD API (id.who.int), with an OAuth2 client-credentials token from
icdaccessmanagement.who.int (EH_WHO_ICD_CLIENT_ID / EH_WHO_ICD_CLIENT_SECRET; free registration at icd.who.int/icdapi).

- check_latest: the latest release id (ICD-11 e.g. "2025-01"; ICD-10 "2019").
- fetch: walks the classification from the release root through `child` links and keeps every entity with a code.
  This is many requests (one per entity); it runs in the worker only when the release changes.
- parse_upload: WHO's tabulation file (ICD-11 SimpleTabulation .txt/.zip, or any CSV/TSV with Code and Title columns).
- verify_code: codeinfo lookup (ICD-11) or the code's entity (ICD-10).
"""
import csv
import io
import re
import time
import zipfile
from collections import deque
from typing import BinaryIO

from ...config import settings
from ..pipeline import Batch
from .base import Adapter, header_map, pick, version_from

MAX_ENTITIES = 200_000


class WhoIcdAdapter(Adapter):
    can_check = True
    can_upload = True
    online_verify = True

    def __init__(self, source, client=None, current_version=None):
        super().__init__(source, client, current_version)
        self.revision = "10" if self.key == "icd10" else "11"
        self._token: tuple[str, float] | None = None
        self._latest: str | None = None

    def configured(self) -> bool:
        return bool(settings.who_icd_client_id and settings.who_icd_client_secret)

    def not_configured_message(self) -> str:
        return "WHO ICD: set EH_WHO_ICD_CLIENT_ID and EH_WHO_ICD_CLIENT_SECRET (free at icd.who.int/icdapi), or upload the tabulation file"

    # ------------------------------------------------------------------ API plumbing

    def token(self) -> str:
        if self._token and self._token[1] > time.monotonic():
            return self._token[0]
        r = self.http.post(settings.who_icd_token_url, data={"client_id": settings.who_icd_client_id, "client_secret": settings.who_icd_client_secret,
                                                             "scope": "icdapi_access", "grant_type": "client_credentials"})
        r.raise_for_status()
        body = r.json()
        self._token = (body["access_token"], time.monotonic() + float(body.get("expires_in", 3600)) - 60)
        return self._token[0]

    def _url(self, uri: str) -> str:
        """Entity URIs come back as http://id.who.int/...; call them on the configured API base over https."""
        base = settings.who_icd_api_url.rstrip("/")
        return re.sub(r"^https?://id\.who\.int", base, uri) if uri.startswith("http") else f"{base}/{uri.lstrip('/')}"

    def get(self, uri: str):
        return self.http.get(self._url(uri), headers={"Authorization": f"Bearer {self.token()}", "Accept": "application/json",
                                                      "Accept-Language": "en", "API-Version": "v2"})

    def latest_version(self) -> str | None:
        if self._latest:
            return self._latest
        r = self.get(f"icd/release/{self.revision}/mms" if self.revision == "11" else "icd/release/10")
        r.raise_for_status()
        data = r.json()
        latest = data.get("releaseId") if self.revision == "11" and data.get("releaseId") else data.get("latestRelease") or ""
        m = re.search(r"/release/(?:11|10)/([^/]+)", latest) if "/" in latest else None
        self._latest = m.group(1) if m else (latest or None)
        return self._latest

    def check_latest(self) -> str | None:
        v = self.latest_version()
        return v if v and v != self.current_version else None

    @staticmethod
    def _value(v) -> str | None:
        return v.get("@value") if isinstance(v, dict) else v

    def fetch(self, version: str) -> Batch:
        root = f"icd/release/11/{version}/mms" if self.revision == "11" else f"icd/release/10/{version}"
        items: list[dict] = []
        seen: set[str] = set()
        queue: deque[str] = deque([root])
        while queue and len(seen) < MAX_ENTITIES:
            uri = queue.popleft()
            if uri in seen:
                continue
            seen.add(uri)
            r = self.get(uri)
            if r.status_code == 404:
                continue
            r.raise_for_status()
            e = r.json()
            code = e.get("code") or e.get("codeRange") if self.revision == "11" else e.get("code")
            title = self._value(e.get("title"))
            if e.get("code") and title:
                items.append({"code": e["code"], "display": title, "kind": "diagnosis", "definition": self._value(e.get("definition")),
                              "synonyms": [self._value(s.get("label")) for s in e.get("indexTerm", [])[:10] if self._value(s.get("label")) != title],
                              "properties": {k: v for k, v in {"class_kind": e.get("classKind"), "uri": e.get("@id"),
                                                               "code_range": None if code == e.get("code") else code}.items() if v}})
            queue.extend(e.get("child", []))
        return Batch(version=version, items=items, notes=f"ICD-{self.revision} {version} from the WHO ICD API ({len(items)} codes)")

    def parse_upload(self, file: BinaryIO, filename: str = "", version: str | None = None) -> Batch:
        raw = file.read()
        if raw[:2] == b"PK":
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                member = next((n for n in z.namelist() if n.lower().endswith((".txt", ".csv", ".tsv"))), None)
                if not member:
                    raise ValueError("The zip has no .txt / .csv tabulation file")
                raw = z.read(member)
                filename = filename or member
        text = raw.decode("utf-8-sig")
        dialect = "excel-tab" if text.split("\n", 1)[0].count("\t") > text.split("\n", 1)[0].count(",") else "excel"
        reader = csv.DictReader(io.StringIO(text, newline=""), dialect=dialect)
        headers = header_map(reader.fieldnames)
        items = []
        for row in reader:
            code = pick(row, headers, "code")
            title = pick(row, headers, "title", "display", "name")
            if not code or not title:
                continue
            items.append({"code": code, "display": re.sub(r"^(-\s*)+", "", title).strip(), "kind": "diagnosis",
                          "properties": {k: v for k, v in {"class_kind": pick(row, headers, "classkind", "class_kind"),
                                                           "chapter": pick(row, headers, "chapterno", "chapter")}.items() if v}})
        v = version or version_from(filename, r"(\d{4}(?:-\d{2})?)")
        return Batch(version=v, items=items, notes=f"ICD-{self.revision} {v} from {filename or 'upload'}")

    def verify_code(self, code: str) -> dict | None:
        if not self.configured():
            return None
        release = self._latest or self.current_version or self.latest_version()
        if self.revision == "11":
            r = self.get(f"icd/release/11/{release}/mms/codeinfo/{code}")
            if r.status_code == 404:
                return {"found": False, "active": False, "display": None}
            r.raise_for_status()
            stem = r.json().get("stemId")
            if not stem:
                return {"found": False, "active": False, "display": None}
            r = self.get(stem)
        else:
            r = self.get(f"icd/release/10/{release}/{code}")
        if r.status_code == 404:
            return {"found": False, "active": False, "display": None}
        r.raise_for_status()
        return {"found": True, "active": True, "display": self._value(r.json().get("title"))}
