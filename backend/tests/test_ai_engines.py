"""Local AI engines: each real backend against a mocked HTTP server, the stub fallback, job tracking and the wired endpoints."""
import base64
import json

import httpx
import pytest
from pydantic import BaseModel

from app.ai import Ctx, engine, gateway
from app.ai.documents import read_document, rows
from app.ai.speech import synthesize, transcribe
from app.config import settings
from app.db import engine as db_engine
from app.db import q, q1, run, scalar

from .conftest import login


@pytest.fixture
def server(monkeypatch):
    """Route model-server calls to handlers: server["/api/generate"] = lambda request: httpx.Response(...)."""
    routes: dict = {}
    calls: list = []

    def handle(req: httpx.Request):
        calls.append(req)
        fn = routes.get(req.url.path)
        return fn(req) if fn else httpx.Response(404)
    monkeypatch.setattr(engine, "TRANSPORT", httpx.MockTransport(handle))
    monkeypatch.setattr(settings, "ai_retries", 1)
    routes["calls"] = calls
    with db_engine.connect() as c:  # real backends set core.ai_engine status; restore the seeded states afterwards
        before = q(c, "select id, status from core.ai_engine")
    yield routes
    with db_engine.begin() as c:
        for e in before:
            run(c, "update core.ai_engine set status = :s where id = :id", s=e["status"], id=e["id"])


class Probe(BaseModel):
    ok: bool


def ollama_says(obj):
    return lambda req: httpx.Response(200, json={"response": obj if isinstance(obj, str) else json.dumps(obj)})


@pytest.fixture
def tx():
    with db_engine.connect() as conn:
        t = conn.begin()
        yield conn
        t.rollback()


# ------------------------------------------------------------------ shared helper + note model

def test_http_retries_5xx_then_succeeds(server):
    n = iter([503, 200])
    server["/x"] = lambda req: httpx.Response(next(n), json={"ok": True})
    assert engine.http("GET", "http://model/x").json() == {"ok": True}
    assert len(server["calls"]) == 2


def test_stub_defaults_need_no_server(server):
    assert gateway.generate("Explain HbA1c").startswith("[Local AI draft]")
    assert gateway.draft("p", "filled template") == "filled template"
    assert read_document(b"img", "image/jpeg").value.fields == []
    assert transcribe(b"wav").value.segments == []
    assert synthesize("hello", "bn").value.startswith(b"RIFF")
    assert not server["calls"]


def test_ollama_json_valid_and_invalid(server, monkeypatch):
    monkeypatch.setattr(settings, "ai_backend", "ollama")
    fallback = lambda: Probe(ok=False)  # noqa: E731
    server["/api/generate"] = ollama_says({"ok": True})
    r = gateway.generate_json("say ok", Probe, fallback)
    assert r.value.ok is True and r.backend == "ollama"
    body = json.loads(server["calls"][-1].content)
    assert body["format"]["type"] == "object"  # schema sent as Ollama structured output
    server["/api/generate"] = ollama_says("not json")
    r = gateway.generate_json("say ok", Probe, fallback)
    assert r.value.ok is False and r.stub and r.error
    server["/api/generate"] = ollama_says("  The filled reply.  ")
    assert gateway.draft("p", "template") == "The filled reply."


# ------------------------------------------------------------------ document reader

PADDLE = {"result": {"ocrResults": [{"prunedResult": {
    "rec_texts": ["Haemoglobin", "10.2 g/dL", "Patient Name: Mitali Das", "Platelets", "95,000 /uL"],
    "rec_scores": [0.99, 0.97, 0.98, 0.95, 0.62],
    "rec_boxes": [[10, 100, 120, 120], [200, 101, 300, 121], [10, 40, 300, 60], [10, 150, 120, 170], [200, 151, 300, 171]]}}]}}


def test_rows_group_boxes_on_one_line():
    out = rows(["10.2", "Hb"], [0.9, 0.99], [[200, 100, 260, 120], [10, 102, 60, 122]])
    assert out == [("Hb 10.2", 0.9, [10, 100, 260, 122])]


def test_paddleocr_fields_with_source_and_check_flag(server, monkeypatch):
    monkeypatch.setattr(settings, "doc_backend", "paddleocr")
    server["/ocr"] = lambda req: httpx.Response(200, json=PADDLE)
    r = read_document(b"\x89PNG", "image/png", "Lab report")
    f = {x.key: x for x in r.value.fields}
    assert r.backend == "paddleocr" and f["Patient Name"].value == "Mitali Das"
    assert (f["Haemoglobin"].value, f["Haemoglobin"].unit, f["Haemoglobin"].needs_check) == ("10.2", "g/dL", False)
    assert f["Platelets"].needs_check and f["Platelets"].box == [10, 150, 300, 171]
    assert json.loads(server["calls"][0].content)["fileType"] == 1


def test_ollama_vision_reads_images_and_falls_back_on_pdf(server, monkeypatch):
    monkeypatch.setattr(settings, "doc_backend", "ollama_vision")
    server["/api/generate"] = ollama_says({"pages": [{"page_no": 1, "text": "Hb 9"}], "quality": "ok",
                                           "fields": [{"key": "Hb", "value": "9", "page": 1, "confidence": 0.5, "box": [1, 2, 3, 4]}]})
    r = read_document(b"jpg", "image/jpeg", "Lab report")
    assert r.value.fields[0].needs_check and json.loads(server["calls"][0].content)["images"]
    pdf = read_document(b"%PDF", "application/pdf", "Lab report")
    assert pdf.stub and "images only" in pdf.error


def test_unreachable_engine_falls_back_and_is_tracked(tx, monkeypatch):
    monkeypatch.setattr(settings, "doc_backend", "paddleocr")
    monkeypatch.setattr(settings, "paddleocr_url", "http://127.0.0.1:9")
    org = scalar(tx, "select id from core.organisation limit 1")
    r = read_document(b"x", "image/png", ctx=Ctx(tx, org, "reports"))
    assert r.stub and r.error and r.job_id
    job = q1(tx, "select j.status, j.error, e.status as engine from core.ai_job j join core.ai_engine e on e.id = j.engine_id where j.id = :j", j=r.job_id)
    assert job["status"] == "failed" and job["engine"] == "down"
    assert engine.REGISTRY["document_reader"].status()["degraded"] is True


# ------------------------------------------------------------------ voice stack

def test_whisper_segments(server, monkeypatch):
    monkeypatch.setattr(settings, "stt_backend", "whisper")
    server["/v1/audio/transcriptions"] = lambda req: httpx.Response(200, json={
        "language": "bengali", "text": "x", "segments": [{"start": 0.0, "end": 2.5, "text": " তিন দিন ধরে জ্বর। "}, {"start": 2.5, "end": 3, "text": " "}]})
    r = transcribe(b"RIFF", "bn")
    assert r.value.language == "bn" and [(s.start_ms, s.end_ms, s.text) for s in r.value.segments] == [(0, 2500, "তিন দিন ধরে জ্বর।")]
    assert b"verbose_json" in server["calls"][0].content


def test_tts_audio_or_json_and_fallback(server, monkeypatch):
    monkeypatch.setattr(settings, "tts_backend", "http")
    server["/tts"] = lambda req: httpx.Response(200, content=b"WAVDATA", headers={"content-type": "audio/wav"})
    assert synthesize("নমস্কার", "bn").value == b"WAVDATA"
    assert json.loads(server["calls"][0].content)["config"]["language"]["sourceLanguage"] == "bn"
    server["/tts"] = lambda req: httpx.Response(200, json={"audio": [{"audioContent": base64.b64encode(b"B64").decode()}]})
    assert synthesize("hi", "en").value == b"B64"
    server["/tts"] = lambda req: httpx.Response(500)
    r = synthesize("hi", "en")
    assert r.stub and r.value.startswith(b"RIFF")


# ------------------------------------------------------------------ wired endpoints

def test_health_reports_each_engine(client):
    e = client.get("/api/health").json()["engines"]
    assert set(e) >= {"note_model", "document_reader", "speech_to_text", "text_to_speech"}
    assert all(x["backend"] == "stub" and x["running"] for x in e.values())


def test_report_upload_extracts_values(client, admin, server, monkeypatch):
    monkeypatch.setattr(settings, "doc_backend", "paddleocr")
    server["/ocr"] = lambda req: httpx.Response(200, json=PADDLE)
    pid = client.get("/api/reports/patients", headers=admin).json()[0]["id"]
    up = client.post("/api/reports/upload", data={"patient_id": pid, "panel": "CBC"},
                     files={"file": ("cbc.png", b"\x89PNG", "image/png")}, headers=admin).json()
    assert up["status"] == "needs_check" and up["values"] == 3
    d = client.get(f"/api/reports/{up['id']}", headers=admin).json()
    hb = next(x for x in d["results"] if x["test"] == "Haemoglobin")
    assert hb["value"] == "10.2" and hb["page_no"] == 1 and hb["confidence"] == 0.97
    assert next(x for x in d["results"] if x["test"] == "Platelets")["needs_check"]


def test_report_upload_stub_unchanged(client, admin):
    pid = client.get("/api/reports/patients", headers=admin).json()[0]["id"]
    up = client.post("/api/reports/upload", data={"patient_id": pid}, files={"file": ("r.pdf", b"%PDF", "application/pdf")}, headers=admin).json()
    assert up["status"] == "reading"
    with db_engine.connect() as c:
        assert q(c, """select x.engine from core.extraction x join reports.report r on r.document_id = x.document_id where r.id = :r""",
                 r=up["id"]) == [{"engine": "stub"}]


def test_payer_reply_drafted_by_model(client, admin, server, monkeypatch):
    monkeypatch.setattr(settings, "ai_backend", "ollama")
    server["/api/generate"] = ollama_says("Dear payer, the stay was longer because [REASON].")
    qid = [x for x in client.get("/api/claims/queries/list", headers=admin).json() if x["status"] == "open"][-1]["id"]
    dr = client.post(f"/api/claims/queries/{qid}/draft", json={"template_key": "query.longer_stay"}, headers=admin).json()
    assert dr["reply"]["body"].startswith("Dear payer")


def test_scribe_audio_and_json_note(client, server, monkeypatch):
    monkeypatch.setattr(settings, "stt_backend", "whisper")
    monkeypatch.setattr(settings, "ai_backend", "ollama")
    server["/v1/audio/transcriptions"] = lambda req: httpx.Response(200, json={
        "language": "english", "segments": [{"start": 0, "end": 2, "text": "Fever for three days."}, {"start": 2, "end": 4, "text": "Cough at night."}]})
    server["/api/generate"] = ollama_says({"lines": [
        {"seq": s, "section": "complaints", "text": t} for s, t in ((1, "Fever, 3 days."), (2, "Nocturnal cough."), (99, "Invented."))]})
    h = login(client, "9000000010")
    pid = client.get("/api/scribe/today", headers=h).json()["items"][-1]["patient"]["id"]
    cid = client.post("/api/scribe/consultations", headers=h, json={"patient_id": pid, "agreed": True, "language": "en"}).json()["id"]
    a = client.post(f"/api/scribe/consultations/{cid}/audio", data={"speaker": "patient"}, files={"file": ("a.wav", b"RIFF", "audio/wav")}, headers=h).json()
    assert a == {"added": 2, "language": "en", "engine": "whisper"}
    nid = client.post(f"/api/scribe/consultations/{cid}/recording", headers=h, json={"action": "stop"}).json()["note_id"]
    lines = [l["text"] for s in client.get(f"/api/scribe/notes/{nid}", headers=h).json()["sections"] for l in s["lines"]]
    assert lines == ["Fever, 3 days.", "Nocturnal cough."]  # a line with no source segment is dropped
