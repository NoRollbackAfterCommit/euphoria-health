"""Document reader: pages and fields from a scan, photo or PDF, each field with its page, box and confidence.

EH_DOC_BACKEND=stub           one empty page, no fields, quality ok (screens keep their sample data)
EH_DOC_BACKEND=ollama_vision  an Ollama multimodal model (EH_DOC_MODEL, e.g. gemma3) reads images as JSON; PDFs fall back
EH_DOC_BACKEND=paddleocr      a PaddleX OCR server (EH_PADDLEOCR_URL, POST /ocr); lines are grouped into rows and parsed
Fields below EH_DOC_MIN_CONFIDENCE are marked needs_check ("check this").
"""
import base64
import json
import re
from typing import Literal

from pydantic import BaseModel
from pydantic import Field as F

from ..config import settings
from ..db import run, scalar
from .engine import Backend, Ctx, Engine, Result, http
from .gateway import ollama


class Page(BaseModel):
    page_no: int = 1
    text: str = ""


class Field(BaseModel):
    key: str
    value: str
    unit: str | None = None
    page: int = 1
    confidence: float = F(0.0, ge=0, le=1)
    box: list[float] | None = None  # x0, y0, x1, y1 in page pixels
    needs_check: bool = False

    @property
    def num(self) -> float | None:
        try:
            return float(self.value.replace(",", "").lstrip("<>"))
        except ValueError:
            return None


class Reading(BaseModel):
    pages: list[Page] = [Page()]
    fields: list[Field] = []
    quality: Literal["ok", "partial", "unreadable"] = "ok"  # core.document.quality


def _flag(r: Reading) -> Reading:
    for f in r.fields:
        f.needs_check = f.needs_check or f.confidence < settings.doc_min_confidence
    if not r.pages:
        r.pages = [Page()]
    return r


# ---------------------------------------------------------------- ollama_vision

def _vision(data: bytes, mime: str, doc_type: str) -> Reading:
    if not (mime or "").startswith("image/"):
        raise ValueError(f"ollama_vision reads images only, not {mime}")
    out = ollama(f"Read this {doc_type or 'document'} page. List every labelled value as a field (key, value, unit, page, "
                 "confidence 0-1, box [x0,y0,x1,y1] in pixels). Put the full text in pages. quality is ok, partial or unreadable.",
                 system="You transcribe documents exactly. Never guess a value you cannot read; give it low confidence.",
                 model=settings.doc_model, json_schema=Reading.model_json_schema(), images=[data], max_tokens=2048)
    return Reading.model_validate_json(out)


# ---------------------------------------------------------------- paddleocr

NUM = re.compile(r"^(?P<key>[A-Za-z][\w ().,/%+-]*?)\s*:?\s+(?P<value>[<>]?\d[\d,]*(?:\.\d+)?)\s*(?P<unit>[^\d\s]\S*)?")
KV = re.compile(r"^(?P<key>[^:]{2,40}?)\s*:\s*(?P<value>.+)$")


def rows(texts: list[str], scores: list[float], boxes: list[list[float]]) -> list[tuple[str, float, list[float]]]:
    """Group OCR boxes on the same line (overlapping y-centre) into one row, read left to right."""
    groups: list[list[tuple]] = []
    for item in sorted(zip(texts, scores, boxes), key=lambda x: (x[2][1] + x[2][3]) / 2):
        b, last = item[2], groups[-1][-1][2] if groups else None
        if last and abs((b[1] + b[3]) / 2 - (last[1] + last[3]) / 2) < max(b[3] - b[1], last[3] - last[1]) / 2:
            groups[-1].append(item)
        else:
            groups.append([item])
    out = []
    for g in groups:
        g.sort(key=lambda x: x[2][0])
        bs = [x[2] for x in g]
        out.append((" ".join(x[0] for x in g), min(x[1] for x in g),
                    [min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)]))
    return out


def parse_row(text: str) -> tuple[str, str, str | None] | None:
    m = NUM.match(text.strip()) or KV.match(text.strip())
    if not m:
        return None
    return m["key"].strip(" :-"), m["value"].strip(), (m.groupdict().get("unit") or None)


def _paddle(data: bytes, mime: str, doc_type: str) -> Reading:
    body = {"file": base64.b64encode(data).decode(), "fileType": 0 if mime == "application/pdf" else 1}
    res = http("POST", f"{settings.paddleocr_url}/ocr", json=body).json()["result"]["ocrResults"]
    pages, fields = [], []
    for n, page in enumerate(res, 1):
        p = page["prunedResult"]
        lines = rows(p["rec_texts"], p["rec_scores"], p["rec_boxes"])
        pages.append(Page(page_no=n, text="\n".join(t for t, _, _ in lines)))
        for text, score, box in lines:
            if kv := parse_row(text):
                fields.append(Field(key=kv[0], value=kv[1], unit=kv[2], page=n, confidence=round(float(score), 3), box=box))
    return Reading(pages=pages, fields=fields, quality="ok" if fields else "partial")


reader = Engine("document_reader", "doc_backend", {
    "ollama_vision": Backend(_vision, url=lambda: f"{settings.ollama_url}/api/tags", model=lambda: settings.doc_model),
    "paddleocr": Backend(_paddle, url=lambda: settings.paddleocr_url, model=lambda: "PaddleOCR")})


def read_document(data: bytes, mime: str | None, doc_type: str | None = None, *, ctx: Ctx | None = None) -> Result[Reading]:
    return reader.run(data, mime or "", doc_type or "", stub=Reading, then=_flag, ctx=ctx)


def save_reading(ctx: Ctx, document_id, res: Result[Reading]) -> list[tuple[Field, object]]:
    """Store a reading: pages, core.extraction and core.extracted_field. Returns (field, extracted_field id) pairs."""
    r = res.value
    page_ids = {p.page_no: scalar(ctx.db, """insert into core.document_page (document_id, page_no) values (:d, :n)
                                            on conflict (document_id, page_no) do update set page_no = excluded.page_no returning id""",
                                  d=str(document_id), n=p.page_no) for p in r.pages}
    run(ctx.db, "update core.document set page_count = :n, quality = :q, updated_at = now() where id = :d",
        n=len(page_ids), q=r.quality, d=str(document_id))
    model = "stub" if res.stub else reader.backends[res.backend].model()
    ext = scalar(ctx.db, """insert into core.extraction (org_id, document_id, ai_job_id, engine, model_version, status, started_at, finished_at, error)
                            values (:o, :d, :j, :e, :m, 'done', now(), now(), :err) returning id""",
                 o=ctx.org, d=str(document_id), j=res.job_id, e=res.backend, m=model, err=res.error)
    out = []
    for i, f in enumerate(r.fields, 1):
        bbox = {"box": f.box, "line": i, **({"reason": "Low confidence, check this"} if f.needs_check else {})}
        fid = scalar(ctx.db, """insert into core.extracted_field (extraction_id, page_id, field_key, value_text, value_num, unit, confidence, bbox, needs_check)
                                values (:x, :p, :k, :v, :n, :u, :c, cast(:b as jsonb), :nc) returning id""",
                     x=ext, p=page_ids.get(f.page), k=f.key, v=f.value, n=f.num, u=f.unit, c=f.confidence, b=json.dumps(bbox), nc=f.needs_check)
        out.append((f, fid))
    return out
