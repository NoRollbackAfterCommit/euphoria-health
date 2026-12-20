"""MeSH (US National Library of Medicine): the medical dictionary's official headings, scope notes and entry terms.

- check_latest: is a newer descriptor file (desc<year>.xml) published on nlmpubs.nlm.nih.gov? (HEAD request, no key)
- fetch: streams that file to a temporary file and parses it.
- parse_upload: desc<year>.xml (plain, .gz or inside a .zip), parsed with iterparse so memory stays flat (~300 MB file).
- verify_code: the public MeSH lookup API (id.nlm.nih.gov/mesh/lookup/label?resource=D000740).
Descriptors become kind `term` with properties.category from the first tree number (A anatomy, C condition, ...).
"""
import gzip
import tempfile
import zipfile
from datetime import date
from typing import BinaryIO
from xml.etree.ElementTree import iterparse

from ...config import settings
from ..pipeline import Batch
from .base import Adapter, version_from

# MeSH tree letter -> dictionary category
CATEGORY = {"A": "anatomy", "C": "condition", "D": "drug_class", "E": "procedure", "F": "general", "G": "general", "N": "general"}
SYMPTOM_TREES = ("C23.888",)  # Signs and Symptoms


def _text(el) -> str | None:
    return el.text.strip() if el is not None and el.text else None


def parse_mesh_xml(stream: BinaryIO) -> list[dict]:
    items = []
    context = iterparse(stream, events=("start", "end"))
    _, root = next(context)
    for event, el in context:
        if event != "end" or el.tag != "DescriptorRecord":
            continue
        ui = _text(el.find("DescriptorUI"))
        name = _text(el.find("DescriptorName/String"))
        if ui and name:
            trees = [t.text for t in el.findall("TreeNumberList/TreeNumber") if t.text]
            pref = next((c for c in el.findall("ConceptList/Concept") if c.get("PreferredConceptYN") == "Y"), None)
            terms: list[str] = []
            for t in el.findall("ConceptList/Concept/TermList/Term/String"):
                if t.text and t.text != name and t.text not in terms:
                    terms.append(t.text)
            category = "symptom" if any(t.startswith(SYMPTOM_TREES) for t in trees) else CATEGORY.get(trees[0][0], "general") if trees else "general"
            items.append({"code": ui, "display": name, "kind": "term", "definition": _text(pref.find("ScopeNote")) if pref is not None else None,
                          "synonyms": terms[:15], "properties": {"category": category, "tree_numbers": trees}})
        el.clear()
        root.clear()  # drop finished records so memory stays flat
    return items


class MeshAdapter(Adapter):
    can_check = True
    can_upload = True
    online_verify = True

    def check_latest(self) -> str | None:
        this = date.today().year
        for year in (this + 1, this):
            r = self.http.head(f"{settings.mesh_files_url.rstrip('/')}/desc{year}.xml")
            if r.status_code == 200:
                return str(year) if str(year) != self.current_version else None
        return None

    def fetch(self, version: str) -> Batch:
        with tempfile.TemporaryFile() as tmp:
            with self.http.stream("GET", f"{settings.mesh_files_url.rstrip('/')}/desc{version}.xml") as r:
                r.raise_for_status()
                for chunk in r.iter_bytes(1 << 20):
                    tmp.write(chunk)
            tmp.seek(0)
            items = parse_mesh_xml(tmp)
        return Batch(version=version, items=items, notes=f"MeSH {version} descriptors from NLM ({len(items)} headings)")

    def parse_upload(self, file: BinaryIO, filename: str = "", version: str | None = None) -> Batch:
        head = file.read(4)
        file.seek(0)
        if head[:2] == b"PK":
            z = zipfile.ZipFile(file)
            member = next((n for n in z.namelist() if n.lower().endswith(".xml")), None)
            if not member:
                raise ValueError("The zip has no desc<year>.xml")
            filename = filename or member
            with z.open(member) as f:
                items = parse_mesh_xml(f)
        elif head[:2] == b"\x1f\x8b":
            with gzip.GzipFile(fileobj=file) as f:
                items = parse_mesh_xml(f)
        else:
            items = parse_mesh_xml(file)
        v = version or version_from(filename, r"(\d{4})")
        return Batch(version=v, items=items, notes=f"MeSH {v} from {filename or 'upload'}")

    def verify_code(self, code: str) -> dict | None:
        r = self.http.get(f"{settings.mesh_api_url.rstrip('/')}/lookup/label", params={"resource": code})
        if r.status_code == 404:
            return {"found": False, "active": False, "display": None}
        r.raise_for_status()
        labels = r.json()
        if not labels:
            return {"found": False, "active": False, "display": None}
        return {"found": True, "active": True, "display": labels[0] if isinstance(labels, list) else str(labels)}

    def lookup(self, label: str) -> list[dict]:
        """Exact-label search: [{"code": "D000740", "display": "Anemia"}]."""
        r = self.http.get(f"{settings.mesh_api_url.rstrip('/')}/lookup/descriptor", params={"label": label, "match": "exact", "limit": 5})
        r.raise_for_status()
        return [{"code": d["resource"].rsplit("/", 1)[-1], "display": d.get("label")} for d in r.json()]

