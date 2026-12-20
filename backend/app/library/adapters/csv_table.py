"""Spreadsheet sources saved as CSV (UTF-8, first row = headers; header case, spaces and dashes do not matter):

who_aware  (WHO AWaRe antibiotic book list)  -> kind antibiotic
    code: atc_code | atc | code     display: antibiotic | name | medicine | display
    aware: category | aware | aware_category | group (Access / Watch / Reserve)     drug_class: class | drug_class | pharmacological_class
who_eml, nlem_india (essential medicines)    -> kind drug
    code: atc_code | atc | code     display: medicine | name | generic_name | display
    section: section | category     forms: formulations | dosage_form | forms | form (";" separated)     strengths: strength | strengths
    level: level | level_of_care (NLEM P / S / T)
A row without a code gets one from its name (UPPER_SNAKE). Any other column is kept in properties.
"""
import csv
import io
from typing import BinaryIO

from ..pipeline import Batch
from .base import Adapter, header_map, pick, slug_code, version_from

CODE = ("atc_code", "atc", "code")
SPEC = {
    "who_aware": {"kind": "antibiotic", "display": ("antibiotic", "name", "medicine", "display"),
                  "fields": {"aware": ("category", "aware", "aware_category", "group"), "drug_class": ("class", "drug_class", "pharmacological_class")}},
    "who_eml": {"kind": "drug", "display": ("medicine", "name", "generic_name", "display"),
                "fields": {"section": ("section", "category"), "forms": ("formulations", "dosage_form", "forms", "form"),
                           "strengths": ("strength", "strengths")}},
}
SPEC["nlem_india"] = {**SPEC["who_eml"], "fields": {**SPEC["who_eml"]["fields"], "level": ("level", "level_of_care")}}


def parse_table(text: str, source_key: str) -> list[dict]:
    spec = SPEC.get(source_key, SPEC["who_eml"])
    reader = csv.DictReader(io.StringIO(text, newline=""))
    headers = header_map(reader.fieldnames)
    used = set(CODE) | set(spec["display"]) | {n for names in spec["fields"].values() for n in names}
    items: dict[str, dict] = {}
    for row in reader:
        display = pick(row, headers, *spec["display"])
        if not display:
            continue
        code = pick(row, headers, *CODE) or slug_code(display)
        props = {k: pick(row, headers, *names) for k, names in spec["fields"].items()}
        props = {k: v for k, v in props.items() if v}
        if "aware" in props:
            props["aware"] = props["aware"].strip().lower()
        if "forms" in props:
            props["forms"] = [f.strip() for f in props["forms"].split(";") if f.strip()]
        props.update({k: row[h].strip() for k, h in headers.items() if k not in used and row.get(h)})
        if spec["kind"] == "drug":
            props["generic_name"] = display
            props[source_key] = True
        if code in items:  # the same medicine listed for several forms / sections: merge
            prev = items[code]["properties"]
            for k in ("forms",):
                if k in props:
                    prev[k] = sorted(set(prev.get(k, [])) | set(props[k]))
            continue
        items[code] = {"code": code, "display": display, "kind": spec["kind"], "properties": props,
                       "refs": [{"system": "atc", "code": code}] if pick(row, headers, *CODE) else []}
    return list(items.values())


class CsvAdapter(Adapter):
    can_upload = True

    def parse_upload(self, file: BinaryIO, filename: str = "", version: str | None = None) -> Batch:
        text = file.read().decode("utf-8-sig")
        items = parse_table(text, self.key)
        v = version or version_from(filename, r"(\d{4})")
        return Batch(version=v, items=items, notes=f"{self.source.get('name') or self.key} {v} from {filename or 'upload'}")
