"""LOINC (Regenstrief). Releases are files: an administrator uploads the release zip (or LoincTableCore.csv / Loinc.csv).
With EH_LOINC_USER / EH_LOINC_PASSWORD set, the FHIR terminology server (fhir.loinc.org) tells us the latest version
(the check then asks for the upload) and verifies single codes with CodeSystem/$lookup.

Columns read: LOINC_NUM, LONG_COMMON_NAME, SHORTNAME, COMPONENT, PROPERTY, TIME_ASPCT, SYSTEM, SCALE_TYP, METHOD_TYP,
CLASS, CLASSTYPE, STATUS, EXAMPLE_UCUM_UNITS (Loinc.csv only). STATUS DEPRECATED becomes a retired concept.
"""
import csv
import io
import zipfile
from typing import BinaryIO

from ...config import settings
from ..pipeline import Batch
from .base import Adapter, NeedsUpload, version_from

PROPS = {"component": "COMPONENT", "property": "PROPERTY", "time": "TIME_ASPCT", "system": "SYSTEM", "scale": "SCALE_TYP",
         "method": "METHOD_TYP", "class": "CLASS", "classtype": "CLASSTYPE", "units": "EXAMPLE_UCUM_UNITS", "loinc_status": "STATUS"}
SYSTEM = "http://loinc.org"


def parse_loinc_csv(text: io.TextIOBase) -> list[dict]:
    items = []
    for row in csv.DictReader(text):
        code = (row.get("LOINC_NUM") or "").strip()
        if not code:
            continue
        display = (row.get("LONG_COMMON_NAME") or row.get("COMPONENT") or "").strip()
        short = (row.get("SHORTNAME") or "").strip()
        status = (row.get("STATUS") or "ACTIVE").strip().upper()
        items.append({"code": code, "display": display, "kind": "observation", "synonyms": [short] if short and short != display else [],
                      "properties": {k: row[v].strip() for k, v in PROPS.items() if row.get(v)},
                      "status": "retired" if status == "DEPRECATED" else "active"})
    return items


class LoincAdapter(Adapter):
    can_check = True
    can_upload = True
    online_verify = True

    def configured(self) -> bool:
        return bool(settings.loinc_user and settings.loinc_password)

    def not_configured_message(self) -> str:
        return "LOINC: set EH_LOINC_USER and EH_LOINC_PASSWORD (free loinc.org account) to check for releases, or upload the release zip"

    def _get(self, path: str, **params):
        return self.http.get(f"{settings.loinc_fhir_url.rstrip('/')}/{path}", params=params, auth=(settings.loinc_user, settings.loinc_password),
                             headers={"Accept": "application/fhir+json"})

    def latest_version(self) -> str | None:
        r = self._get("CodeSystem", url=SYSTEM)
        r.raise_for_status()
        versions = [e.get("resource", {}).get("version") for e in r.json().get("entry", [])]
        versions = [v for v in versions if v]
        return max(versions, key=lambda v: tuple(int(p) for p in v.split(".") if p.isdigit())) if versions else None

    def check_latest(self) -> str | None:
        v = self.latest_version()
        return v if v and v != self.current_version else None

    def fetch(self, version: str) -> Batch:
        raise NeedsUpload(f"LOINC {version} is available: download the release zip from loinc.org (Downloads) and upload it on the Library screen")

    def parse_upload(self, file: BinaryIO, filename: str = "", version: str | None = None) -> Batch:
        raw = file.read()
        if raw[:2] == b"PK":
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                names = z.namelist()
                member = next((n for n in names if n.endswith("/Loinc.csv") or n == "Loinc.csv"), None) or \
                    next((n for n in names if n.endswith("LoincTableCore.csv")), None)
                if not member:
                    raise ValueError("The zip has no LoincTable/Loinc.csv or LoincTableCore/LoincTableCore.csv")
                with z.open(member) as f:
                    items = parse_loinc_csv(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""))
                version = version or version_from(filename, default="") or version_from(" ".join(names))
        else:
            items = parse_loinc_csv(io.StringIO(raw.decode("utf-8-sig"), newline=""))
            version = version or version_from(filename)
        return Batch(version=version, items=items, notes=f"LOINC {version} from {filename or 'upload'}")

    def verify_code(self, code: str) -> dict | None:
        if not self.configured():
            return None
        r = self._get("CodeSystem/$lookup", system=SYSTEM, code=code)
        if r.status_code in (400, 404, 422):
            return {"found": False, "active": False, "display": None}
        r.raise_for_status()
        params = r.json().get("parameter", [])
        display = next((p.get("valueString") for p in params if p.get("name") == "display"), None)
        status = None
        for p in params:
            if p.get("name") == "property":
                parts = {x.get("name"): x for x in p.get("part", [])}
                if parts.get("code", {}).get("valueCode") == "STATUS":
                    v = parts.get("value", {})
                    status = v.get("valueString") or v.get("valueCode")
        return {"found": True, "active": (status or "ACTIVE").upper() != "DEPRECATED", "display": display}
