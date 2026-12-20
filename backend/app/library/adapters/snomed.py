"""SNOMED CT from an RF2 release zip (International, or the India edition from NRCeS) uploaded by an administrator.

Reads Snapshot/Terminology/sct2_Concept_Snapshot_*.txt (id, active) and sct2_Description_Snapshot*-en_*.txt (active
English fully specified names and synonyms). The display is the FSN without its semantic tag, which goes to
properties.semantic_tag. Inactive concepts are kept as retired so verification can say "retired" rather than "unknown".
There is no public download API (the licence requires a signed-in download), so there is no online check.
"""
import csv
import io
import re
import zipfile
from typing import BinaryIO

from ..pipeline import Batch
from .base import Adapter, version_from

FSN = "900000000000003001"
SYNONYM = "900000000000013009"
MAX_SYNONYMS = 8
TAG = re.compile(r"^(.*?)\s*\(([^()]+)\)$")


def _rows(z: zipfile.ZipFile, member: str):
    with z.open(member) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE)


def parse_rf2(z: zipfile.ZipFile) -> tuple[list[dict], str | None]:
    names = z.namelist()
    concept_file = next((n for n in names if re.search(r"sct2_Concept_Snapshot[^/]*\.txt$", n)), None)
    desc_file = next((n for n in names if re.search(r"sct2_Description_Snapshot[^/]*\.txt$", n)), None)
    if not concept_file or not desc_file:
        raise ValueError("The zip needs Snapshot/Terminology/sct2_Concept_Snapshot and sct2_Description_Snapshot files (RF2)")
    active = {r["id"]: r["active"] == "1" for r in _rows(z, concept_file)}
    fsn: dict[str, str] = {}
    syn: dict[str, list[str]] = {}
    for r in _rows(z, desc_file):
        if r["active"] != "1" or r.get("languageCode", "en") != "en" or r["conceptId"] not in active:
            continue
        if r["typeId"] == FSN:
            fsn[r["conceptId"]] = r["term"]
        elif r["typeId"] == SYNONYM:
            lst = syn.setdefault(r["conceptId"], [])
            if len(lst) < MAX_SYNONYMS:
                lst.append(r["term"])
    items = []
    for cid, is_active in active.items():
        name = fsn.get(cid)
        if not name:
            continue
        m = TAG.match(name)
        display, tag = (m.group(1), m.group(2)) if m else (name, None)
        items.append({"code": cid, "display": display, "kind": "clinical_term", "status": "active" if is_active else "retired",
                      "synonyms": [s for s in syn.get(cid, []) if s != display], "properties": {"semantic_tag": tag} if tag else {}})
    m = re.search(r"_(\d{8})\.txt$", concept_file)
    return items, m.group(1) if m else None


class SnomedAdapter(Adapter):
    can_upload = True

    def parse_upload(self, file: BinaryIO, filename: str = "", version: str | None = None) -> Batch:
        with zipfile.ZipFile(file) as z:
            items, effective = parse_rf2(z)
        v = version or effective or version_from(filename, r"(\d{8})")
        return Batch(version=v, items=items, notes=f"SNOMED CT {v} RF2 snapshot from {filename or 'upload'}")
