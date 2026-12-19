"""Scribe API: today, consent, recording, check the note, prescription, sign, signed notes, templates, formulary, quality, settings."""
from datetime import date, timedelta

from .conftest import login

DOCTOR = "9000000010"  # Dr. Arindam Bose
ADMIN = "9000000011"   # Piyali Sarkar, clinic administrator


def test_today_states(client):
    h = login(client, DOCTOR)
    d = client.get("/api/scribe/today", headers=h).json()
    states = {i["state"] for i in d["items"]}
    assert {"needs_check", "signed"} <= states
    assert d["counts"]["all"] == len(d["items"])


def test_declined_consent_records_nothing(client):
    h = login(client, DOCTOR)
    pid = client.get("/api/scribe/today", headers=h).json()["items"][0]["patient"]["id"]
    r = client.post("/api/scribe/consultations", headers=h, json={"patient_id": pid, "agreed": False, "language": "bn"}).json()
    assert r == {"status": "declined", "id": None}


def test_full_consultation_flow(client):
    h = login(client, DOCTOR)
    pid = client.get("/api/scribe/today", headers=h).json()["items"][-1]["patient"]["id"]
    c = client.post("/api/scribe/consultations", headers=h, json={"patient_id": pid, "agreed": True, "language": "bn"}).json()
    cid = c["id"]
    segs = [{"seq": 1, "speaker": "patient", "language": "bn", "start_ms": 1000, "text": "তিন দিন ধরে জ্বর।"},
            {"seq": 2, "speaker": "doctor", "language": "en", "start_ms": 9000, "text": "Paracetamol [DOSE] for three days."},
            {"seq": 3, "speaker": "doctor", "language": "en", "start_ms": 15000, "text": "Ecosprin and Brufen [[together]] as well."}]
    assert client.post(f"/api/scribe/consultations/{cid}/segments", headers=h, json={"segments": segs}).json()["added"] == 3
    # idempotent replay (offline queue)
    assert client.post(f"/api/scribe/consultations/{cid}/upload", headers=h, json={"segments": segs, "stop": False}).json()["added"] == 0
    live = client.get(f"/api/scribe/consultations/{cid}", headers=h).json()
    assert len(live["transcript"]) == 3
    stop = client.post(f"/api/scribe/consultations/{cid}/recording", headers=h, json={"action": "stop", "duration_s": 120}).json()
    assert stop["status"] == "needs_check"  # unclear words
    nid = stop["note_id"]
    note = client.get(f"/api/scribe/notes/{nid}", headers=h).json()
    lines = [l for s in note["sections"] for l in s["lines"]]
    assert lines and all(l["sources"] for l in lines) and note["counts"]["to_check"] == 1
    flagged = next(l for l in lines if l["check"])
    client.patch(f"/api/scribe/notes/{nid}/lines/{flagged['id']}", headers=h, json={"text": "Aspirin and ibuprofen together"})
    assert client.get(f"/api/scribe/notes/{nid}", headers=h).json()["counts"]["to_check"] == 0
    client.post(f"/api/scribe/notes/{nid}/lines", headers=h, json={"section_key": "plan", "text": "Plenty of fluids"})
    rx = client.get(f"/api/scribe/notes/{nid}/prescription", headers=h).json()
    names = {i["formulary"]["generic_name"] for i in rx["items"] if i["formulary"]}
    assert {"Paracetamol", "Aspirin", "Ibuprofen"} <= names
    assert any(w["severity"] == "critical" for w in rx["interactions"])
    client.patch(f"/api/scribe/prescriptions/{rx['id']}", headers=h, json={"follow_up_on": str(date.today() + timedelta(days=3)), "advice": ["Drink water"]})
    t = client.post(f"/api/scribe/prescriptions/{rx['id']}/investigations", headers=h, json={"test_name": "CBC"}).json()
    assert t["id"]
    assert client.post(f"/api/scribe/notes/{nid}/confirm-prescription", headers=h).json()["next"] == "sign"
    prev = client.get(f"/api/scribe/notes/{nid}/sign-preview", headers=h).json()
    assert prev["summaries"]["bn"]["body"] and prev["recording_deleted_on_sign"] is True
    s = client.post(f"/api/scribe/notes/{nid}/sign", headers=h, json={"send_to_patient": True, "print": True}).json()
    assert s["signed_by"] == "Dr. Arindam Bose" and s["recording_deleted"] is True
    assert client.post(f"/api/scribe/notes/{nid}/sign", headers=h, json={}).status_code == 409
    assert client.patch(f"/api/scribe/notes/{nid}/lines/{flagged['id']}", headers=h, json={"text": "x"}).status_code == 409


def test_unmatched_medicine_pick(client):
    h = login(client, DOCTOR)
    item = next((i for i in client.get("/api/scribe/today?state=needs_check", headers=h).json()["items"] if i["unmatched"]), None)
    if not item:
        return
    rx = client.get(f"/api/scribe/notes/{item['note_id']}/prescription", headers=h).json()
    um = next(i for i in rx["items"] if i["match_state"] == "unmatched")
    assert um["suggestions"][0]["generic_name"] == "Ambroxol"
    r = client.patch(f"/api/scribe/prescription-items/{um['id']}", headers=h, json={"formulary_item_id": um["suggestions"][0]["id"]})
    assert r.status_code == 200


def test_signed_notes_and_resend(client):
    h = login(client, DOCTOR)
    d = client.get("/api/scribe/signed?export=failed&period=all", headers=h).json()
    if d["items"]:
        assert d["items"][0]["attempts"]
        r = client.post(f"/api/scribe/notes/{d['items'][0]['id']}/resend", headers=h).json()
        assert r["export_status"] == "sent"
    allnotes = client.get("/api/scribe/signed?period=all&search=Das", headers=h).json()
    assert all("das" in i["patient"]["name"].lower() for i in allnotes["items"])
    dl = client.get(f"/api/scribe/notes/{allnotes['items'][0]['id']}/download", headers=h) if allnotes["items"] else None
    assert dl is None or "Signed by" in dl.text


def test_templates_formulary_quality_settings(client):
    h = login(client, ADMIN)
    ts = client.get("/api/scribe/templates", headers=h).json()
    gm = next(t for t in ts if t["is_default"])
    t = client.get(f"/api/scribe/templates/{gm['id']}", headers=h).json()
    secs = [{"key": s["key"], "title": s["title"], "guidance": s["guidance"], "required": s["required"]} for s in t["sections"]]
    r = client.put(f"/api/scribe/templates/{gm['id']}", headers=h, json={"name": t["name"], "sections": secs[::-1]})
    assert r.json()["sections"][0]["key"] == secs[-1]["key"]
    client.put(f"/api/scribe/templates/{gm['id']}", headers=h, json={"name": t["name"], "sections": secs})
    f = client.get("/api/scribe/formulary?search=Dolo", headers=h).json()
    assert f["items"][0]["generic_name"] == "Paracetamol"
    um = client.get("/api/scribe/formulary/unmatched", headers=h).json()
    if um:
        r = client.post("/api/scribe/formulary/unmatched/resolve", headers=h, json={"spoken": um[-1]["spoken"], "action": "not_medicine"})
        assert r.json()["ok"]
    imp = client.post("/api/scribe/formulary/import", headers=h, json={"csv": "generic_name,form,aliases\nRabeprazole,tablet,Razo;Rablet"}).json()
    assert imp["added"] == 1
    q = client.get("/api/scribe/quality", headers=h).json()
    assert len(q["weeks"]) >= 6 and any(s["flag"] for s in q["sections"])
    s = client.get("/api/scribe/settings", headers=h).json()
    assert {d["state"] for d in s["doctors"]} >= {"paired", "update", "invited"}
    assert client.put("/api/scribe/settings", headers=h, json={"audio_keep_days": 5, "consent_wording": s["consent_wording"]}).status_code == 422
    assert client.post("/api/scribe/settings/test-note", headers=h).json()["ok"] is True


def _start(client, h):
    pid = client.get("/api/scribe/today", headers=h).json()["items"][-1]["patient"]["id"]
    return client.post("/api/scribe/consultations", headers=h, json={"patient_id": pid, "agreed": True, "language": "en"}).json()["id"]


def _speakers(client, h, cid, segs):
    client.post(f"/api/scribe/consultations/{cid}/segments", headers=h, json={"segments": segs})
    client.post(f"/api/scribe/consultations/{cid}/recording", headers=h, json={"action": "stop"})
    return {t["seq"]: t["speaker"] for t in client.get(f"/api/scribe/consultations/{cid}", headers=h).json()["transcript"]}


def test_unknown_speakers_labelled_on_draft(client):
    """Stub: questions and examination phrases are the doctor's, the rest the patient's; phone labels are kept."""
    h = login(client, DOCTOR)
    segs = [{"seq": 1, "speaker": "other", "text": "Any fever at night?"},
            {"seq": 2, "speaker": "other", "text": "Yes, for three days, and my head hurts."},
            {"seq": 3, "speaker": "other", "text": "Blood pressure is 150 over 96."},
            {"seq": 4, "speaker": "patient", "text": "Is it serious?"}]
    assert _speakers(client, h, _start(client, h), segs) == {1: "doctor", 2: "patient", 3: "doctor", 4: "patient"}


def test_unknown_speakers_from_model(client, monkeypatch):
    from app.modules import scribe

    real = scribe.generate_json

    def fake(prompt, schema, fallback, **kw):
        if schema is scribe.SpeakerLabels:  # the model's answer; seq 2 left out falls back to the rule
            return type("R", (), {"value": schema(labels=[{"seq": 1, "speaker": "patient"}, {"seq": 9, "speaker": "doctor"}])})()
        return real(prompt, schema, fallback, **kw)

    monkeypatch.setattr(scribe, "generate_json", fake)
    h = login(client, DOCTOR)
    segs = [{"seq": 1, "speaker": "other", "text": "Any fever at night?"}, {"seq": 2, "speaker": "other", "text": "How long?"}]
    assert _speakers(client, h, _start(client, h), segs) == {1: "patient", 2: "doctor"}
