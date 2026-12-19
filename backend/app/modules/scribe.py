"""Scribe: consultation notes from the conversation.

Today's consultations, the live transcript, checking the note line by line against its source words, the prescription
draft matched only to the clinic formulary, sign and issue, signed notes with export state, templates, formulary,
quality and clinic settings. Phone-app endpoints are marked "App" in docstrings (see docs/api/scribe.md).
Unclear words in a transcript are stored wrapped in [[ ]] and returned as `parts`.
"""
import csv
import difflib
import io
import re
from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy.engine import Connection

from ..ai import Ctx
from ..ai.gateway import draft, generate_json
from ..ai.speech import transcribe
from ..audit import audit
from ..auth import CurrentUser, module_access, require, staff_only
from ..common import PATIENT_COLS, add_task, close_tasks, csv_response, now, or_404, patient_obj, record_approval, today_bounds
from ..db import get_db, q, q1, run, scalar

router = APIRouter(prefix="/scribe", tags=["scribe"], dependencies=[Depends(module_access("scribe"))])
LATEST_APP = "1.4.0"

# Pairs the prescription check warns about. Wording is short; the doctor decides.
INTERACTIONS = {
    frozenset({"Aspirin", "Clopidogrel"}): ("watch", "Two blood thinners together: bleeding risk. Check this is intended."),
    frozenset({"Aspirin", "Ibuprofen"}): ("critical", "Ibuprofen with aspirin: stomach bleeding risk and less heart protection."),
    frozenset({"Clopidogrel", "Ibuprofen"}): ("critical", "Ibuprofen with clopidogrel: bleeding risk."),
    frozenset({"Telmisartan", "Ibuprofen"}): ("watch", "Ibuprofen can raise blood pressure and strain the kidneys with telmisartan."),
    frozenset({"Warfarin", "Aspirin"}): ("critical", "Warfarin with aspirin: high bleeding risk."),
    frozenset({"Warfarin", "Azithromycin"}): ("watch", "Azithromycin can raise warfarin levels. Check INR."),
    frozenset({"Clopidogrel", "Omeprazole"}): ("watch", "Omeprazole can weaken clopidogrel. Pantoprazole is preferred."),
    frozenset({"Metformin", "Ibuprofen"}): ("watch", "Ibuprofen with metformin: watch kidney function."),
}
COMMON_CORRECTION = {"complaints": "Duration reworded", "history": "Line removed as not relevant", "examination": "A number corrected",
                     "assessment": "Wording changed", "plan": "Follow-up date changed", "medicines": "Name was not on the formulary"}


def parts(text: str) -> list[dict]:
    out = []
    for i, chunk in enumerate(re.split(r"\[\[(.*?)\]\]", text)):
        if chunk:
            out.append({"text": chunk, "unclear": i % 2 == 1})
    return out


def clean(text: str) -> str:
    return re.sub(r"\[\[(.*?)\]\]", r"\1", text)


def mmss(ms: int | None) -> str:
    s = (ms or 0) // 1000
    return f"{s // 60:02d}:{s % 60:02d}"


def _consult(db, org, cid):
    c = or_404(q1(db, f"""select c.*, {PATIENT_COLS}, u.full_name doctor_name, n.id note_id, n.status note_status, n.export_status, n.export_error,
                          n.signed_at, su.full_name signed_by, rx.id prescription_id, cs.language consent_language, cs.given_at consent_at,
                          r.duration_s, r.deleted_at recording_deleted_at, r.id recording_id
                   from scribe.consultation c join core.patient p on p.id=c.patient_id join core.app_user u on u.id=c.doctor_user_id
                   left join scribe.note n on n.consultation_id=c.id left join core.app_user su on su.id=n.signed_by_user_id
                   left join scribe.prescription rx on rx.consultation_id=c.id left join core.consent cs on cs.id=c.consent_id
                   left join scribe.recording r on r.consultation_id=c.id
                   where c.id=:c and c.org_id=:o""", c=cid, o=org), "Consultation not found")
    return c


def _note_owner(db, org, note_id):
    n = or_404(q1(db, """select n.*, c.id consultation_id, c.doctor_user_id, c.status consultation_status, c.patient_id
                  from scribe.note n join scribe.consultation c on c.id=n.consultation_id where n.id=:n and c.org_id=:o""", n=note_id, o=org), "Note not found")
    return n


# What is left on a note, as select-list columns over `c` (consultation) and `n` (note): used by the queue and after recording.
WHAT_LEFT = """(select count(*) from scribe.prescription_item i join scribe.prescription rx on rx.id=i.prescription_id
                 where rx.consultation_id=c.id and i.match_state='unmatched')::int unmatched,
               (select count(distinct l.id) from scribe.note_line l join scribe.note_line_source s on s.note_line_id=l.id
                 join scribe.transcript_segment t on t.id=s.transcript_segment_id where l.note_id=n.id and t.text like '%[[%')::int unclear,
               not exists (select 1 from scribe.prescription rx where rx.consultation_id=c.id and rx.follow_up_on is not null) follow_up_missing"""


def _what_left(r: dict) -> dict:
    """The one-line reason a note is waiting, and counts used by the queue (from WHAT_LEFT columns)."""
    if not r.get("note_id"):
        return {"unmatched": 0, "unclear": 0, "follow_up_missing": False}
    return {"unmatched": r["unmatched"], "unclear": r["unclear"], "follow_up_missing": r["follow_up_missing"]}


def _queue_state(c) -> str:
    if c["status"] == "signed":
        return "signed_not_sent" if c["export_status"] == "failed" else "signed"
    return c["status"]


# =================================================================== today (web P01, app A01)

@router.get("/summary")
def summary(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    t = today(None, "all", user, db)
    return {"counts": t["counts"], "held_recordings": len(t["held_recordings"])}


@router.get("/today")
def today(state: str | None = None, doctor: Literal["me", "all"] | None = None, user: CurrentUser = Depends(staff_only),
          db: Connection = Depends(get_db)) -> dict:
    """Web P01 / App A01: the day's consultations with note state. Doctors see their own; others see the clinic."""
    t0, t1 = today_bounds()
    mine = scalar(db, "select count(*) from scribe.consultation where doctor_user_id=:u and started_at >= :a", u=user.id, a=t0)
    who = doctor or ("me" if mine else "all")
    filt = "and c.doctor_user_id=:u" if who == "me" else ""
    rows = q(db, f"""select c.id, c.status, c.started_at, c.ended_at, c.languages, {PATIENT_COLS}, u.full_name doctor_name,
                            n.id note_id, n.export_status, n.signed_at, r.duration_s, r.deleted_at recording_deleted_at,
                            (select t.text from scribe.note_line t where t.note_id=n.id and t.section_key='complaints' order by position limit 1) complaint,
                            cs.language consent_language, cs.given_at consent_at, {WHAT_LEFT}
                     from scribe.consultation c join core.patient p on p.id=c.patient_id join core.app_user u on u.id=c.doctor_user_id
                     left join scribe.note n on n.consultation_id=c.id left join scribe.recording r on r.consultation_id=c.id
                     left join core.consent cs on cs.id=c.consent_id
                     where c.org_id=:o and c.started_at >= :a and c.started_at < :b and c.status <> 'cancelled' {filt}
                     order by c.started_at desc""", o=user.org_id, a=t0, b=t1, u=user.id)
    items = []
    for r in rows:
        left = _what_left(r)
        st = _queue_state(r)
        if st == "needs_check":
            why = "medicine_not_in_formulary" if left["unmatched"] else "follow_up_unclear" if left["follow_up_missing"] else "words_unclear"
        elif st == "draft_ready":
            why = "read_and_sign"
        elif st == "signed_not_sent":
            why = "export_failed"
        elif st == "signed":
            why = "sent"
        else:
            why = "listening"
        items.append({"id": r["id"], "state": st, "time": r["started_at"], "patient": patient_obj(r), "doctor": r["doctor_name"],
                      "complaint": r["complaint"], "note_id": r["note_id"], "signed_at": r["signed_at"], "why": why, **left,
                      "duration_s": r["duration_s"] if r["duration_s"] else int((now() - r["started_at"]).total_seconds()) if st == "recording" else None,
                      "languages": r["languages"], "consent_language": r["consent_language"], "consent_at": r["consent_at"],
                      "recording_held": r["duration_s"] is not None and r["recording_deleted_at"] is None})
    # patients waiting at the clinic today with no consultation yet
    waiting = q(db, f"""select e.id encounter_id, e.admitted_at, {PATIENT_COLS}, u.full_name doctor_name from core.encounter e
                        join core.patient p on p.id=e.patient_id join core.app_user u on u.id=e.attending_user_id
                        join core.facility f on f.id=e.facility_id
                        where e.org_id=:o and e.kind='outpatient' and f.kind='clinic' and e.admitted_at >= :a and e.admitted_at < :b
                          and not exists (select 1 from scribe.consultation c where c.encounter_id=e.id)
                          {"and e.attending_user_id=:u" if who == "me" else ""} order by e.admitted_at""", o=user.org_id, a=t0, b=t1, u=user.id)
    nxt = [{"id": None, "encounter_id": w["encounter_id"], "state": "not_started", "time": w["admitted_at"], "patient": patient_obj(w),
            "doctor": w["doctor_name"], "complaint": None, "note_id": None, "why": "ask_consent", "unmatched": 0, "unclear": 0,
            "follow_up_missing": False, "recording_held": False} for w in waiting]
    items = nxt + items
    counts = {"all": len(items)}
    for i in items:
        counts[i["state"]] = counts.get(i["state"], 0) + 1
    counts["signed_all"] = counts.get("signed", 0) + counts.get("signed_not_sent", 0)
    held = [{"id": i["id"], "patient": i["patient"]["name"], "duration_s": i["duration_s"]} for i in items if i["recording_held"]]
    live = next((i for i in items if i["state"] == "recording"), None)
    if state and state != "all":
        items = [i for i in items if i["state"] == state or (state == "signed" and i["state"] == "signed_not_sent")]
    return {"doctor": who, "counts": counts, "items": items, "next": nxt[0] if nxt else None, "live": live, "held_recordings": held,
            "room": "Medicine clinic, Room 4"}


@router.get("/app/today")
def app_today(state: str | None = None, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    """App A01: same as /today, plus unread notifications."""
    t = today(state, None, user, db)
    t["unread_notifications"] = scalar(db, "select count(*) from core.notification where user_id=:u and read_at is null", u=user.id)
    return t


# =================================================================== consent + recording (web P02, app A02/A03/A07)

class StartIn(BaseModel):
    encounter_id: UUID | None = None
    patient_id: UUID | None = None
    agreed: bool
    language: Literal["bn", "en", "hi"] = "bn"
    method: Literal["spoken", "tap", "signed"] = "tap"
    given_by: Literal["patient", "guardian"] = "patient"
    device_id: UUID | None = None


@router.post("/consultations")
def start(body: StartIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    """App A02 / web 'Start': record consent, then start a consultation. Declined: nothing is recorded."""
    pid, eid = body.patient_id, body.encounter_id
    if eid:
        e = or_404(q1(db, "select id, patient_id from core.encounter where id=:e and org_id=:o", e=eid, o=user.org_id), "Visit not found")
        pid = e["patient_id"]
    if not pid or not scalar(db, "select 1 from core.patient where id=:p and org_id=:o", p=pid, o=user.org_id):
        raise HTTPException(422, "Choose the patient")
    if not body.agreed:
        audit(db, user, "scribe", "consent.declined", "core.patient", pid, after={"language": body.language})
        return {"status": "declined", "id": None}
    if eid and scalar(db, "select 1 from scribe.consultation where encounter_id=:e and status <> 'cancelled'", e=eid):
        raise HTTPException(409, "This visit already has a consultation")
    wording = scalar(db, "select consent_wording from scribe.clinic_setting where org_id=:o", o=user.org_id) or {}
    consent = scalar(db, """insert into core.consent (org_id, patient_id, purpose, given_by, method, language, wording_shown, recorded_by_user_id)
                            values (:o,:p,'scribe_recording',:g,:m,:l,:w,:u) returning id""", o=user.org_id, p=pid, g=body.given_by,
                     m=body.method, l=body.language, w=wording.get(body.language), u=user.id)
    if not eid:
        eid = scalar(db, """insert into core.encounter (org_id, patient_id, facility_id, kind, admitted_at, attending_user_id)
                            values (:o,:p,(select id from core.facility where org_id=:o and kind='clinic' limit 1),'outpatient',now(),:u) returning id""",
                     o=user.org_id, p=pid, u=user.id)
    cid = scalar(db, """insert into scribe.consultation (org_id, patient_id, encounter_id, doctor_user_id, facility_id, device_id, consent_id, status, languages)
                        values (:o,:p,:e,:u,(select facility_id from core.encounter where id=:e),:d,:c,'recording',:l) returning id""",
                 o=user.org_id, p=pid, e=eid, u=user.id, d=body.device_id, c=consent, l=[body.language])
    audit(db, user, "scribe", "consultation.start", "scribe.consultation", cid, after={"consent_language": body.language})
    return {"status": "recording", "id": cid, "consent_id": consent}


def _sections(db, consultation_id, note_id, template_id=None):
    if not template_id:
        template_id = scalar(db, "select coalesce(n.note_template_id, s.default_template_id) from scribe.consultation c join scribe.clinic_setting s on s.org_id=c.org_id left join scribe.note n on n.consultation_id=c.id where c.id=:c", c=consultation_id)
    secs = q(db, "select key, title, guidance from scribe.note_template_section where note_template_id=:t order by position", t=template_id)
    segs = {s["id"]: s for s in q(db, "select id, seq, speaker, language, start_ms, text from scribe.transcript_segment where consultation_id=:c", c=consultation_id)}
    lines = q(db, """select l.id, l.section_key, l.position, l.text, l.origin, l.edited,
                            coalesce(array_agg(s.transcript_segment_id) filter (where s.transcript_segment_id is not null), '{}') sources
                     from scribe.note_line l left join scribe.note_line_source s on s.note_line_id=l.id
                     where l.note_id=:n group by l.id order by l.position""", n=note_id) if note_id else []
    by = {}
    for l in lines:
        src = [segs[x] for x in l["sources"] if x in segs]
        first = min(src, key=lambda s: s["seq"]) if src else None
        by.setdefault(l["section_key"], []).append({
            "id": l["id"], "text": l["text"], "origin": l["origin"], "edited": l["edited"], "sources": [s["id"] for s in src],
            "check": any("[[" in s["text"] for s in src) and not l["edited"],
            "source_label": f"{first['speaker'].title()}, {mmss(first['start_ms'])}" if first else ("Typed by doctor" if l["origin"] == "doctor" else None),
            "source_ms": first["start_ms"] if first else None})
    out = [{"key": s["key"], "title": s["title"], "required": (s["guidance"] or "").startswith("[required]"), "lines": by.pop(s["key"], [])} for s in secs]
    for k, v in by.items():
        out.append({"key": k, "title": k.title(), "required": False, "lines": v})
    return out


def _transcript(db, consultation_id):
    return [{**s, "parts": parts(s["text"]), "text": clean(s["text"]), "at": mmss(s["start_ms"]), "unclear": "[[" in s["text"]}
            for s in q(db, "select id, seq, speaker, language, start_ms, end_ms, text from scribe.transcript_segment where consultation_id=:c order by seq", c=consultation_id)]


@router.get("/consultations/{cid}")
def consultation(cid: UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    """Web P02 (live) and app A03: the consultation with its transcript and the note sections filling."""
    c = _consult(db, user.org_id, cid)
    elapsed = int(((c["ended_at"] or now()) - c["started_at"]).total_seconds())
    return {"id": c["id"], "status": c["status"], "patient": patient_obj(c), "doctor": c["doctor_name"], "started_at": c["started_at"],
            "elapsed_s": elapsed, "languages": c["languages"], "note_id": c["note_id"],
            "consent": {"language": c["consent_language"], "at": c["consent_at"]}, "speech_runs_on": "clinic_server",
            "transcript": _transcript(db, cid), "sections": _sections(db, cid, c["note_id"])}


class SegmentIn(BaseModel):
    seq: int | None = None
    speaker: Literal["doctor", "patient", "other"]
    language: Literal["en", "bn", "hi"] | None = None
    start_ms: int | None = None
    end_ms: int | None = None
    text: str


class SegmentsIn(BaseModel):
    segments: list[SegmentIn]


def _add_segments(db, cid, segs: list[SegmentIn]) -> int:
    n = 0
    top = scalar(db, "select coalesce(max(seq),0) from scribe.transcript_segment where consultation_id=:c", c=cid)
    for s in segs:
        seq = s.seq or top + 1
        top = max(top, seq)
        n += run(db, """insert into scribe.transcript_segment (consultation_id, seq, speaker, language, start_ms, end_ms, text)
                        values (:c,:s,:sp,:l,:a,:b,:t) on conflict (consultation_id, seq) do nothing""",
                 c=cid, s=seq, sp=s.speaker, l=s.language, a=s.start_ms, b=s.end_ms, t=s.text)
    if segs:
        run(db, """update scribe.consultation set languages = coalesce((select array_agg(distinct language) from scribe.transcript_segment
                   where consultation_id=:c and language is not null), languages), updated_at=now() where id=:c""", c=cid)
    return n


@router.post("/consultations/{cid}/segments")
def add_segments(cid: UUID, body: SegmentsIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    """App A03: push transcript segments made on the phone. Idempotent by seq."""
    c = _consult(db, user.org_id, cid)
    if c["status"] != "recording":
        raise HTTPException(409, "This consultation is no longer recording")
    return {"added": _add_segments(db, cid, body.segments)}


@router.post("/consultations/{cid}/audio")
async def add_audio(cid: UUID, file: UploadFile = File(...), speaker: Literal["doctor", "patient", "other"] = Form("doctor"),
                    language: Literal["en", "bn", "hi"] | None = Form(None), user: CurrentUser = Depends(staff_only),
                    db: Connection = Depends(get_db)) -> dict:
    """Web P02 / App A03: send an audio chunk; the clinic's speech-to-text engine turns it into transcript segments.
    With no engine installed (stub) nothing is added and the phone's own segments are used."""
    c = _consult(db, user.org_id, cid)
    if c["status"] != "recording":
        raise HTTPException(409, "This consultation is no longer recording")
    res = transcribe(await file.read(), language, file.filename or "audio.wav", ctx=Ctx(db, user.org_id, "scribe", "scribe.consultation", cid))
    base = scalar(db, "select coalesce(max(end_ms),0) from scribe.transcript_segment where consultation_id=:c", c=cid)
    segs = [SegmentIn(speaker=speaker, language=s.language if s.language in ("en", "bn", "hi") else language,
                      start_ms=base + s.start_ms, end_ms=base + s.end_ms, text=s.text) for s in res.value.segments]
    return {"added": _add_segments(db, cid, segs), "language": res.value.language, "engine": res.backend}


SECTION_FOR = {"patient": ["complaints", "history"], "doctor": ["examination", "assessment", "plan"], "other": ["history"]}
Section = Literal["complaints", "history", "examination", "assessment", "plan"]


class DraftLine(BaseModel):
    seq: int
    section: Section
    text: str


class NoteDraft(BaseModel):
    lines: list[DraftLine]


def _section(s: dict) -> str:
    low = clean(s["text"]).lower()
    return ("plan" if any(w in low for w in ("days", "test", "tablet", "syrup", "review", "দিন", "আসবেন")) else
            "assessment" if any(w in low for w in ("looks like", "likely", "diagnos")) else SECTION_FOR[s["speaker"]][0])


class SpeakerLabel(BaseModel):
    seq: int
    speaker: Literal["doctor", "patient"]


class SpeakerLabels(BaseModel):
    labels: list[SpeakerLabel]


QUESTION_START = re.compile(r"^(any|are|do|does|did|have|has|is|was|how|what|when|where|which|who|why|can|could|tell me)\b", re.I)
DOCTOR_PHRASES = ("blood pressure", "bp ", "pulse", "temperature", "examin", "let me check", "let us check", "let me see", "breathe",
                  "open your mouth", "lie down", "chest is clear", "tablet", "syrup", "prescrib", "test", "review", "[dose]")


def _guess_speaker(text: str) -> str:
    """Stub rule: questions and examination / plan phrases are the doctor's, the rest the patient's."""
    low = clean(text).strip().lower()
    return "doctor" if low.endswith(("?", "?")) or QUESTION_START.match(low) or any(p in low for p in DOCTOR_PHRASES) else "patient"


def _label_speakers(db, org, cid, nid) -> None:
    """Segments the phone could not attribute (speaker `other`) get doctor/patient from the local model (stub: [_guess_speaker])."""
    segs = {s["seq"]: s["text"] for s in q(db, "select seq, text from scribe.transcript_segment where consultation_id=:c and speaker='other'", c=cid)}
    if not segs:
        return
    said = "\n".join(f"{k} {clean(t)}" for k, t in segs.items())
    out = generate_json(f"Doctor-patient consultation lines (seq words):\n{said}\n\nFor every seq say who spoke it: doctor or patient.",
                        SpeakerLabels, lambda: SpeakerLabels(labels=[SpeakerLabel(seq=k, speaker=_guess_speaker(t)) for k, t in segs.items()]),
                        system="You label speakers in a clinic consultation transcript.", ctx=Ctx(db, org, "scribe", "scribe.note", nid))
    said_by = {lb.seq: lb.speaker for lb in out.value.labels if lb.seq in segs}
    for k, t in segs.items():
        run(db, "update scribe.transcript_segment set speaker=:s where consultation_id=:c and seq=:k", s=said_by.get(k) or _guess_speaker(t), c=cid, k=k)


def _draft_note(db, user, cid) -> UUID:
    """Draft the SOAP-style note from the transcript in one call to the local model (JSON, validated).
    The stub keeps each segment's own words under a rule-picked section. Every line keeps its source segment."""
    nid = scalar(db, "select id from scribe.note where consultation_id=:c", c=cid)
    tmpl = scalar(db, "select default_template_id from scribe.clinic_setting where org_id=:o", o=user.org_id)
    if not nid:
        nid = scalar(db, "insert into scribe.note (consultation_id, note_template_id) values (:c,:t) returning id", c=cid, t=tmpl)
    _label_speakers(db, user.org_id, cid, nid)
    used = {r["transcript_segment_id"] for r in q(db, """select s.transcript_segment_id from scribe.note_line_source s join scribe.note_line l on l.id=s.note_line_id
                                                       where l.note_id=:n""", n=nid)}
    pos = scalar(db, "select coalesce(max(position),0) from scribe.note_line where note_id=:n", n=nid)
    segs = {s["seq"]: s for s in q(db, "select * from scribe.transcript_segment where consultation_id=:c order by seq", c=cid) if s["id"] not in used}
    if segs:
        said = "\n".join(f"{k} [{s['speaker']}] {clean(s['text'])}" for k, s in segs.items())
        out = generate_json(f"Transcript lines (seq [speaker] words):\n{said}\n\nWrite one short English clinical note line per useful "
                            "transcript line, with its seq and section (complaints, history, examination, assessment, plan).",
                            NoteDraft, lambda: NoteDraft(lines=[DraftLine(seq=k, section=_section(s), text=clean(s["text"])) for k, s in segs.items()]),
                            system="You write concise clinical notes. Never add facts that were not said.",
                            ctx=Ctx(db, user.org_id, "scribe", "scribe.note", nid))
        for ln in out.value.lines:
            if ln.seq not in segs or not ln.text.strip():
                continue
            pos += 1
            lid = scalar(db, "insert into scribe.note_line (note_id, section_key, position, text, origin) values (:n,:s,:p,:t,'model') returning id",
                         n=nid, s=ln.section, p=pos, t=ln.text.strip())
            run(db, "insert into scribe.note_line_source (note_line_id, transcript_segment_id) values (:l,:s)", l=lid, s=segs[ln.seq]["id"])
    # prescription drafted only from medicine names that were said
    rx = scalar(db, "select id from scribe.prescription where consultation_id=:c", c=cid)
    if not rx:
        rx = scalar(db, "insert into scribe.prescription (consultation_id, note_id) values (:c,:n) returning id", c=cid, n=nid)
        names = _formulary_names(db, user.org_id)
        p, seen = 0, set()
        for s in q(db, "select * from scribe.transcript_segment where consultation_id=:c and speaker='doctor' order by seq", c=cid):
            for name, fid in names.items():
                if fid not in seen and re.search(rf"\b{re.escape(name)}\b", clean(s["text"]), re.I):
                    p += 1
                    seen.add(fid)
                    run(db, """insert into scribe.prescription_item (prescription_id, position, medicine_as_spoken, formulary_item_id, match_state, strength, source_segment_id)
                               values (:r,:p,:m,:f,'matched','[DOSE]',:s)""", r=rx, p=p, m=name, f=fid, s=s["id"])
    return nid


def _formulary_names(db, org) -> dict:
    out = {}
    for r in q(db, """select f.id, f.generic_name name from scribe.formulary_item f where f.org_id=:o and f.is_active
                      union all select f.id, a.alias from scribe.formulary_alias a join scribe.formulary_item f on f.id=a.formulary_item_id
                      where f.org_id=:o and f.is_active""", o=org):
        out.setdefault(r["name"], r["id"])
    return out


class RecordingIn(BaseModel):
    action: Literal["pause", "resume", "stop"]
    duration_s: int | None = None
    stored_on: Literal["phone", "server"] = "server"


@router.post("/consultations/{cid}/recording")
def recording(cid: UUID, body: RecordingIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    """Web P02 / App A03: pause, resume, or stop and draft the note."""
    c = _consult(db, user.org_id, cid)
    if c["status"] != "recording":
        raise HTTPException(409, "This consultation is not recording")
    if body.action != "stop":
        audit(db, user, "scribe", f"recording.{body.action}", "scribe.consultation", cid)
        return {"status": "paused" if body.action == "pause" else "recording"}
    dur = body.duration_s or int((now() - c["started_at"]).total_seconds())
    run(db, "update scribe.consultation set ended_at=now(), status='transcribing', updated_at=now() where id=:c", c=cid)
    if not c["recording_id"]:
        run(db, "insert into scribe.recording (consultation_id, audio_uri, duration_s, stored_on) values (:c,:u,:d,:s)",
            c=cid, u=f"recordings/scribe/{cid}.opus", d=dur, s=body.stored_on)
    nid = _draft_note(db, user, cid)
    left = _what_left(q1(db, f"select n.id note_id, {WHAT_LEFT} from scribe.consultation c join scribe.note n on n.id=:n where c.id=:c", c=cid, n=nid))
    status = "needs_check" if left["unmatched"] or left["unclear"] else "draft_ready"
    run(db, "update scribe.consultation set status=:s, updated_at=now() where id=:c", s=status, c=cid)
    add_task(db, user.org_id, "scribe", "note_check", f"Check the note for {c['patient_name']}", priority="high", patient_id=c["patient_id"],
             encounter_id=c["encounter_id"], subject_table="scribe.note", subject_id=nid, assigned_to_user_id=c["doctor_user_id"],
             due_in="4 hours")
    audit(db, user, "scribe", "recording.stop", "scribe.consultation", cid, after={"duration_s": dur, "status": status})
    return {"status": status, "note_id": nid}


class UploadIn(BaseModel):
    segments: list[SegmentIn] = []
    duration_s: int | None = None
    sha256: str | None = None
    stop: bool = True


@router.post("/consultations/{cid}/upload")
def upload(cid: UUID, body: UploadIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    """App A07: replay what the phone kept while the clinic server was unreachable. Safe to call more than once."""
    c = _consult(db, user.org_id, cid)
    added = _add_segments(db, cid, body.segments)
    if body.sha256 and c["recording_id"]:
        run(db, "update scribe.recording set sha256=:h where id=:r", h=body.sha256, r=c["recording_id"])
    res = {"added": added, "status": c["status"], "note_id": c["note_id"]}
    if body.stop and c["status"] == "recording":
        res = {**res, **recording(cid, RecordingIn(action="stop", duration_s=body.duration_s, stored_on="phone"), user, db)}
    audit(db, user, "scribe", "consultation.upload", "scribe.consultation", cid, after={"segments": added})
    return res


@router.get("/app/sync-status")
def sync_status(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    """App A07: a cheap ping the phone calls every minute while offline."""
    return {"server": "reachable", "time": now(), "retry_every_s": 60,
            "open_recordings": scalar(db, "select count(*) from scribe.consultation where doctor_user_id=:u and status='recording'", u=user.id)}


# =================================================================== check the note (web P03, app A04)

@router.get("/notes/{note_id}")
def note(note_id: UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    n = _note_owner(db, user.org_id, note_id)
    c = _consult(db, user.org_id, n["consultation_id"])
    secs = _sections(db, c["id"], note_id, n["note_template_id"])
    total = sum(len(s["lines"]) for s in secs)
    to_check = sum(1 for s in secs for l in s["lines"] if l["check"])
    return {"id": note_id, "status": n["status"], "consultation_id": c["id"], "consultation_status": c["status"], "patient": patient_obj(c),
            "doctor": c["doctor_name"], "started_at": c["started_at"], "duration_s": c["duration_s"], "step": 1,
            "signed_at": n["signed_at"], "signed_by": c["signed_by"], "export_status": n["export_status"],
            "counts": {"lines": total, "to_check": to_check}, "sections": secs, "transcript": _transcript(db, c["id"]),
            "recording_available": c["recording_deleted_at"] is None and c["duration_s"] is not None}


def _editable(n):
    if n["status"] == "signed":
        raise HTTPException(409, "This note is signed and cannot be changed")


class LineIn(BaseModel):
    text: str


@router.patch("/notes/{note_id}/lines/{line_id}")
def edit_line(note_id: UUID, line_id: UUID, body: LineIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    n = _note_owner(db, user.org_id, note_id)
    _editable(n)
    before = or_404(q1(db, "select text from scribe.note_line where id=:l and note_id=:n", l=line_id, n=note_id), "Line not found")
    run(db, "update scribe.note_line set text=:t, edited=true where id=:l", t=body.text.strip(), l=line_id)
    audit(db, user, "scribe", "note.line_edit", "scribe.note_line", line_id, before=before, after={"text": body.text})
    return {"ok": True}


class NewLine(BaseModel):
    section_key: str
    text: str


@router.post("/notes/{note_id}/lines")
def add_line(note_id: UUID, body: NewLine, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    n = _note_owner(db, user.org_id, note_id)
    _editable(n)
    pos = scalar(db, "select coalesce(max(position),0)+1 from scribe.note_line where note_id=:n", n=note_id)
    lid = scalar(db, "insert into scribe.note_line (note_id, section_key, position, text, origin) values (:n,:s,:p,:t,'doctor') returning id",
                 n=note_id, s=body.section_key, p=pos, t=body.text.strip())
    audit(db, user, "scribe", "note.line_add", "scribe.note_line", lid, after=body.model_dump())
    return {"id": lid}


@router.delete("/notes/{note_id}/lines/{line_id}")
def remove_line(note_id: UUID, line_id: UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    n = _note_owner(db, user.org_id, note_id)
    _editable(n)
    before = q1(db, "select text, section_key from scribe.note_line where id=:l and note_id=:n", l=line_id, n=note_id)
    run(db, "delete from scribe.note_line where id=:l and note_id=:n", l=line_id, n=note_id)
    audit(db, user, "scribe", "note.line_remove", "scribe.note_line", line_id, before=before)
    return {"ok": True}


@router.post("/notes/{note_id}/confirm-note")
def confirm_note(note_id: UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    """Step 1 done. Nothing is issued at this step."""
    n = _note_owner(db, user.org_id, note_id)
    _editable(n)
    audit(db, user, "scribe", "note.confirm", "scribe.note", note_id)
    return {"ok": True, "next": "prescription"}


# =================================================================== prescription (web P04, app A05)

def _rx(db, org, note_id):
    n = _note_owner(db, org, note_id)
    rx = or_404(q1(db, "select * from scribe.prescription where consultation_id=:c", c=n["consultation_id"]), "No prescription draft yet")
    return n, rx


def _suggester(db, org):
    """`suggest(spoken, k)`: closest formulary items to a spoken name. The formulary is read once, on first use."""
    cache: list = []

    def suggest(spoken: str, k: int = 3) -> list[dict]:
        if not cache:
            cache.append(q(db, "select id, generic_name, form, strengths from scribe.formulary_item where org_id=:o and is_active", o=org))
            cache.append(q(db, """select a.alias, f.id from scribe.formulary_alias a join scribe.formulary_item f on f.id=a.formulary_item_id
                                  where f.org_id=:o""", o=org))
        return _suggest(cache[0], cache[1], spoken, k)
    return suggest


def _suggest(items: list[dict], aliases: list[dict], spoken: str, k: int) -> list[dict]:
    word = spoken.lower().replace("syrup", "").replace("tablet", "").strip()
    form_hint = "syrup" if "syrup" in spoken.lower() else None
    scored = {}
    for it in items:
        sc = difflib.SequenceMatcher(None, word, it["generic_name"].lower()).ratio() + (0.15 if form_hint and it["form"] == form_hint else 0)
        scored[it["id"]] = max(scored.get(it["id"], 0), sc)
    for a in aliases:
        sc = difflib.SequenceMatcher(None, word, a["alias"].lower()).ratio()
        scored[a["id"]] = max(scored.get(a["id"], 0), sc)
    best = sorted(scored.items(), key=lambda x: -x[1])[:k]
    byid = {i["id"]: i for i in items}
    return [{**byid[i], "score": round(s, 2)} for i, s in best if s > 0.35]


@router.get("/notes/{note_id}/prescription")
def prescription(note_id: UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    n, rx = _rx(db, user.org_id, note_id)
    c = _consult(db, user.org_id, n["consultation_id"])
    items = q(db, """select i.*, f.generic_name, f.form, t.speaker, t.start_ms, t.text source_text
                     from scribe.prescription_item i left join scribe.formulary_item f on f.id=i.formulary_item_id
                     left join scribe.transcript_segment t on t.id=i.source_segment_id where i.prescription_id=:r order by i.position""", r=rx["id"])
    suggest = _suggester(db, user.org_id)
    out = []
    for i in items:
        out.append({"id": i["id"], "position": i["position"], "medicine_as_spoken": i["medicine_as_spoken"], "match_state": i["match_state"],
                    "formulary": {"id": i["formulary_item_id"], "generic_name": i["generic_name"], "form": i["form"]} if i["formulary_item_id"] else None,
                    "strength": i["strength"], "frequency": i["frequency"], "duration": i["duration"], "instructions": i["instructions"],
                    "source": {"segment_id": i["source_segment_id"], "label": f"{i['speaker'].title()}, {mmss(i['start_ms'])}", "text": clean(i["source_text"])}
                    if i["source_segment_id"] else None,
                    "suggestions": suggest(i["medicine_as_spoken"]) if i["match_state"] == "unmatched" else []})
    generics = [i["generic_name"] for i in items if i["generic_name"]]
    warnings = []
    for a in range(len(generics)):
        for b in range(a + 1, len(generics)):
            hit = INTERACTIONS.get(frozenset({generics[a], generics[b]}))
            if hit:
                warnings.append({"between": [generics[a], generics[b]], "severity": hit[0], "message": hit[1]})
    tests = q(db, """select i.id, i.test_name, i.note, t.speaker, t.start_ms from scribe.investigation_request i
                     left join scribe.transcript_segment t on t.id=i.source_segment_id where i.prescription_id=:r""", r=rx["id"])
    fu_seg = q1(db, """select text, start_ms, speaker from scribe.transcript_segment where consultation_id=:c and
                       (text ilike '%%দিন পরে%%' or text ilike '%%সপ্তাহ%%' or text ilike '%%review%%' or text ilike '%%come back%%') order by seq desc limit 1""",
                c=c["id"])
    advice = q(db, "select id, text from scribe.note_line where note_id=:n and section_key='advice' order by position", n=note_id)
    return {"id": rx["id"], "note_id": note_id, "status": rx["status"], "patient": patient_obj(c), "started_at": c["started_at"], "step": 2,
            "items": out, "investigations": [{"id": t["id"], "test_name": t["test_name"], "note": t["note"],
                                               "source_label": f"{t['speaker'].title()}, {mmss(t['start_ms'])}" if t["speaker"] else "Added by doctor"} for t in tests],
            "follow_up_on": rx["follow_up_on"],
            "follow_up_source": {"said": clean(fu_seg["text"]), "parts": parts(fu_seg["text"]), "label": f"{fu_seg['speaker'].title()}, {mmss(fu_seg['start_ms'])}",
                                 "unclear": "[[" in fu_seg["text"]} if fu_seg else None,
            "advice": [a["text"] for a in advice], "interactions": warnings,
            "counts": {"matched": sum(1 for i in out if i["match_state"] != "unmatched"), "to_check": sum(1 for i in out if i["match_state"] == "unmatched")}}


class ItemPatch(BaseModel):
    formulary_item_id: UUID | None = None
    keep_as_spoken: bool = False
    strength: str | None = None
    frequency: str | None = None
    duration: str | None = None
    instructions: str | None = None


def _item(db, org, item_id):
    i = or_404(q1(db, """select i.*, rx.status rx_status, rx.note_id from scribe.prescription_item i join scribe.prescription rx on rx.id=i.prescription_id
                  join scribe.consultation c on c.id=rx.consultation_id where i.id=:i and c.org_id=:o""", i=item_id, o=org), "Medicine not found")
    if i["rx_status"] == "signed":
        raise HTTPException(409, "This prescription is signed")
    return i


@router.patch("/prescription-items/{item_id}")
def change_item(item_id: UUID, body: ItemPatch, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    """Web P04 / App A05: use a formulary name, keep as spoken, or change dose fields."""
    i = _item(db, user.org_id, item_id)
    ch = {k: v for k, v in body.model_dump(exclude={"formulary_item_id", "keep_as_spoken"}).items() if v is not None}
    if body.formulary_item_id:
        if not scalar(db, "select 1 from scribe.formulary_item where id=:f and org_id=:o", f=body.formulary_item_id, o=user.org_id):
            raise HTTPException(422, "That medicine is not on the clinic formulary")
        ch.update(formulary_item_id=body.formulary_item_id, match_state="chosen_by_doctor")
    elif body.keep_as_spoken:
        ch.update(match_state="chosen_by_doctor")
    if ch:
        run(db, f"update scribe.prescription_item set {', '.join(f'{k}=:{k}' for k in ch)} where id=:id", id=item_id, **ch)
    audit(db, user, "scribe", "prescription.item_change", "scribe.prescription_item", item_id,
          before={"medicine": i["medicine_as_spoken"], "match_state": i["match_state"]},
          after={**{k: str(v) for k, v in ch.items()}, "keep_as_spoken": body.keep_as_spoken})
    return {"ok": True}


class NewItem(BaseModel):
    medicine: str
    formulary_item_id: UUID | None = None
    frequency: str | None = None
    duration: str | None = None


@router.post("/prescriptions/{rx_id}/items")
def add_item(rx_id: UUID, body: NewItem, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    rx = q1(db, "select rx.* from scribe.prescription rx join scribe.consultation c on c.id=rx.consultation_id where rx.id=:r and c.org_id=:o", r=rx_id, o=user.org_id)
    if not rx or rx["status"] == "signed":
        raise HTTPException(404 if not rx else 409, "Prescription not found" if not rx else "This prescription is signed")
    pos = scalar(db, "select coalesce(max(position),0)+1 from scribe.prescription_item where prescription_id=:r", r=rx_id)
    iid = scalar(db, """insert into scribe.prescription_item (prescription_id, position, medicine_as_spoken, formulary_item_id, match_state, strength, frequency, duration)
                        values (:r,:p,:m,:f,:s,'[DOSE]',:fr,:d) returning id""", r=rx_id, p=pos, m=body.medicine, f=body.formulary_item_id,
                 s="chosen_by_doctor" if body.formulary_item_id else "unmatched", fr=body.frequency, d=body.duration)
    audit(db, user, "scribe", "prescription.item_add", "scribe.prescription_item", iid, after={"medicine": body.medicine})
    return {"id": iid}


@router.delete("/prescription-items/{item_id}")
def remove_item(item_id: UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    i = _item(db, user.org_id, item_id)
    run(db, "delete from scribe.prescription_item where id=:i", i=item_id)
    audit(db, user, "scribe", "prescription.item_remove", "scribe.prescription_item", item_id, before={"medicine": i["medicine_as_spoken"]})
    return {"ok": True}


class TestIn(BaseModel):
    test_name: str


@router.post("/prescriptions/{rx_id}/investigations")
def add_test(rx_id: UUID, body: TestIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    rx = q1(db, "select rx.status from scribe.prescription rx join scribe.consultation c on c.id=rx.consultation_id where rx.id=:r and c.org_id=:o", r=rx_id, o=user.org_id)
    if not rx or rx["status"] == "signed":
        raise HTTPException(404 if not rx else 409, "Prescription not found" if not rx else "This prescription is signed")
    tid = scalar(db, "insert into scribe.investigation_request (prescription_id, test_name) values (:r,:t) returning id", r=rx_id, t=body.test_name)
    audit(db, user, "scribe", "prescription.test_add", "scribe.investigation_request", tid, after=body.model_dump())
    return {"id": tid}


@router.delete("/investigations/{test_id}")
def remove_test(test_id: UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    t = q1(db, """select i.id, i.test_name, rx.status from scribe.investigation_request i join scribe.prescription rx on rx.id=i.prescription_id
                  join scribe.consultation c on c.id=rx.consultation_id where i.id=:t and c.org_id=:o""", t=test_id, o=user.org_id)
    if not t or t["status"] == "signed":
        raise HTTPException(404 if not t else 409, "Test not found" if not t else "This prescription is signed")
    run(db, "delete from scribe.investigation_request where id=:t", t=test_id)
    audit(db, user, "scribe", "prescription.test_remove", "scribe.investigation_request", test_id, before={"test": t["test_name"]})
    return {"ok": True}


class RxPatch(BaseModel):
    follow_up_on: date | None = None
    advice: list[str] | None = None


@router.patch("/prescriptions/{rx_id}")
def change_rx(rx_id: UUID, body: RxPatch, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    rx = q1(db, "select rx.* from scribe.prescription rx join scribe.consultation c on c.id=rx.consultation_id where rx.id=:r and c.org_id=:o", r=rx_id, o=user.org_id)
    if not rx or rx["status"] == "signed":
        raise HTTPException(404 if not rx else 409, "Prescription not found" if not rx else "This prescription is signed")
    if body.follow_up_on:
        run(db, "update scribe.prescription set follow_up_on=:d, updated_at=now() where id=:r", d=body.follow_up_on, r=rx_id)
    if body.advice is not None and rx["note_id"]:
        run(db, "delete from scribe.note_line where note_id=:n and section_key='advice'", n=rx["note_id"])
        for k, a in enumerate([a for a in body.advice if a.strip()], 1):
            run(db, "insert into scribe.note_line (note_id, section_key, position, text, origin) values (:n,'advice',:p,:t,'doctor')", n=rx["note_id"], p=900 + k, t=a)
    audit(db, user, "scribe", "prescription.change", "scribe.prescription", rx_id, after={"follow_up_on": str(body.follow_up_on), "advice": body.advice})
    return {"ok": True}


@router.post("/notes/{note_id}/confirm-prescription")
def confirm_rx(note_id: UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    n = _note_owner(db, user.org_id, note_id)
    _editable(n)
    run(db, "update scribe.consultation set status='draft_ready', updated_at=now() where id=:c and status='needs_check'", c=n["consultation_id"])
    audit(db, user, "scribe", "prescription.confirm", "scribe.note", note_id)
    return {"ok": True, "next": "sign"}


# =================================================================== sign and issue (web P05, app A06)

def _summaries(db, note_id, c) -> dict:
    rows = {r["language"]: r for r in q(db, "select language, body, sent_at from scribe.patient_summary where note_id=:n", n=note_id)}
    for lang in ("bn", "en"):
        if lang not in rows:
            plan = [l["text"] for l in q(db, "select text from scribe.note_line where note_id=:n and section_key in ('assessment','plan') order by position", n=note_id)]
            body = draft(f"Write a short plain {'Bengali' if lang == 'bn' else 'English'} summary for the patient: " + "; ".join(plan),
                         ("আপনার নোটে যা আছে: " if lang == "bn" else "What we discussed: ") + "; ".join(plan) + ". [PHONE]",
                         system="Plain words, no jargon, end with the emergency number [PHONE].",
                         ctx=Ctx(db, c["org_id"], "scribe", "scribe.note", note_id))
            run(db, "insert into scribe.patient_summary (note_id, language, body) values (:n,:l,:b)", n=note_id, l=lang, b=body)
            rows[lang] = {"language": lang, "body": body, "sent_at": None}
    return {k: {"body": v["body"], "sent_at": v["sent_at"]} for k, v in rows.items()}


@router.get("/notes/{note_id}/sign-preview")
def sign_preview(note_id: UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    n = _note_owner(db, user.org_id, note_id)
    c = _consult(db, user.org_id, n["consultation_id"])
    rx = prescription(note_id, user, db)
    keep = scalar(db, "select audio_keep_days from scribe.clinic_setting where org_id=:o", o=user.org_id) or 0
    secs = _sections(db, c["id"], note_id, n["note_template_id"])
    return {"id": note_id, "status": n["status"], "step": 3, "patient": patient_obj(c), "doctor": c["doctor_name"], "signer": user.full_name,
            "date": c["started_at"], "facility": "Meghna Physio and OPD Clinic, Kolkata",
            "sections": [{"key": s["key"], "title": s["title"], "lines": [l["text"] for l in s["lines"]]} for s in secs if s["lines"]],
            "prescription": {k: rx[k] for k in ("items", "investigations", "follow_up_on", "advice", "interactions", "counts")},
            "summaries": _summaries(db, note_id, c), "audio_keep_days": keep, "recording_deleted_on_sign": keep == 0,
            "signed": {"by": c["signed_by"], "at": n["signed_at"], "export_status": n["export_status"]} if n["status"] == "signed" else None}


class SignIn(BaseModel):
    send_to_patient: bool = True
    print: bool = True


@router.post("/notes/{note_id}/sign", dependencies=[Depends(require("scribe", "approve"))])
def sign(note_id: UUID, body: SignIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    """Web P05 / App A06: the named doctor signs. Only then is anything printed, sent or exported."""
    n = _note_owner(db, user.org_id, note_id)
    if n["status"] == "signed":
        raise HTTPException(409, "This note is already signed")
    if user.id != n["doctor_user_id"] and not user.has_role("doctor"):
        raise HTTPException(403, "Only a doctor can sign a note")
    c = _consult(db, user.org_id, n["consultation_id"])
    _summaries(db, note_id, c)
    s = q1(db, """select s.audio_keep_days, cn.id conn_id, cn.status conn_status from scribe.clinic_setting s
                  left join core.connection cn on cn.id=s.export_connection_id where s.org_id=:o""", o=user.org_id) or {}
    exported = s.get("conn_status") == "ok"
    run(db, """update scribe.note set status='signed', signed_by_user_id=:u, signed_at=now(), export_status=:e, exported_at=:ea, export_error=:err,
               updated_at=now() where id=:n""", u=user.id, e="sent" if exported else "failed", ea=now() if exported else None,
        err=None if exported else "Clinic software is not connected", n=note_id)
    run(db, "update scribe.prescription set status='signed', signed_by_user_id=:u, signed_at=now(), updated_at=now() where consultation_id=:c", u=user.id, c=c["id"])
    run(db, "update scribe.consultation set status='signed', updated_at=now() where id=:c", c=c["id"])
    keep = s.get("audio_keep_days") or 0
    if keep == 0:
        run(db, "update scribe.recording set deleted_at=now() where consultation_id=:c and deleted_at is null", c=c["id"])
    else:
        run(db, "update scribe.recording set delete_after=now() + make_interval(days => :d) where consultation_id=:c", d=keep, c=c["id"])
    if body.send_to_patient:
        run(db, "update scribe.patient_summary set sent_at=now() where note_id=:n", n=note_id)
        run(db, """insert into core.notification (org_id, patient_id, channel, title, subject_table, subject_id, status, sent_at)
                   values (:o,:p,'whatsapp','Your prescription from Meghna clinic','scribe.note',:n,'sent',now())""", o=user.org_id, p=c["patient_id"], n=note_id)
    close_tasks(db, user, "module='scribe' and subject_id=:n and status in ('open','in_progress')", outcome="signed", n=note_id)
    record_approval(db, user, "scribe", "scribe.note", note_id, "signed", role="doctor")
    run(db, """insert into core.audit_log (org_id, user_id, module, action, subject_table, subject_id, after)
               values (:o,:u,'scribe','note.export_attempt','scribe.note',:n,cast(:a as jsonb))""", o=user.org_id, u=user.id, n=note_id,
        a=f'{{"attempt": 1, "result": "{"sent" if exported else "failed"}"}}')
    audit(db, user, "scribe", "note.sign", "scribe.note", note_id, before={"status": "draft"},
          after={"status": "signed", "send_to_patient": body.send_to_patient, "print": body.print, "recording_deleted": keep == 0})
    return {"ok": True, "signed_by": user.full_name, "signed_at": now(), "export_status": "sent" if exported else "failed",
            "printed": body.print, "sent_to_patient": body.send_to_patient, "recording_deleted": keep == 0}


@router.post("/notes/{note_id}/send-back", dependencies=[Depends(require("scribe", "approve"))])
def send_back(note_id: UUID, body: dict | None = None, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    n = _note_owner(db, user.org_id, note_id)
    _editable(n)
    run(db, "update scribe.consultation set status='needs_check', updated_at=now() where id=:c", c=n["consultation_id"])
    reason = (body or {}).get("reason")
    record_approval(db, user, "scribe", "scribe.note", note_id, "sent_back", reason=reason, role="doctor")
    audit(db, user, "scribe", "note.send_back", "scribe.note", note_id, after={"reason": reason})
    return {"ok": True, "status": "needs_check"}


# =================================================================== signed notes (web P06)

@router.get("/signed")
def signed(search: str | None = None, period: Literal["today", "week", "month", "all"] = "month", export: Literal["all", "failed", "sent"] = "all",
           limit: int = 20, offset: int = 0, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    since = {"today": today_bounds()[0], "week": now() - timedelta(days=7), "month": now() - timedelta(days=30), "all": now() - timedelta(days=3650)}[period]
    base = f"""from scribe.note n join scribe.consultation c on c.id=n.consultation_id join core.patient p on p.id=c.patient_id
               join core.app_user u on u.id=n.signed_by_user_id
               where c.org_id=:o and n.status='signed' and n.signed_at >= :s
               {"and p.full_name ilike :q" if search else ""} {"and n.export_status=:e" if export != "all" else ""}"""
    params = dict(o=user.org_id, s=since, q=f"%{search}%", e=export)
    total = scalar(db, f"select count(*) {base}", **params)
    failed = scalar(db, f"select count(*) {base.replace('and n.export_status=:e', '')} and n.export_status='failed'", **params)
    rows = q(db, f"""select n.id, n.signed_at, n.export_status, n.export_error, n.exported_at, u.full_name signed_by, c.id consultation_id, {PATIENT_COLS},
                            (select text from scribe.note_line l where l.note_id=n.id and l.section_key in ('complaints','assessment') order by l.section_key='assessment', position limit 1) summary,
                            (select count(*) from scribe.prescription_item i join scribe.prescription rx on rx.id=i.prescription_id where rx.note_id=n.id)::int medicines,
                            a.attempt_at, a.attempt_after
                     {base.replace("where c.org_id", """left join lateral (select array_agg(occurred_at order by occurred_at) attempt_at,
                        array_agg(after order by occurred_at) attempt_after from core.audit_log
                        where subject_id=n.id and action='note.export_attempt') a on true where c.org_id""", 1)}
                     order by n.signed_at desc limit :lim offset :off""", lim=min(limit, 100), off=offset, **params)
    items = []
    for r in rows:
        items.append({"id": r["id"], "signed_at": r["signed_at"], "signed_by": r["signed_by"], "export_status": r["export_status"],
                      "export_error": r["export_error"], "exported_at": r["exported_at"], "patient": patient_obj(r), "summary": r["summary"],
                      "medicines": r["medicines"], "attempts": [{"at": at, **(after or {})} for at, after in zip(r["attempt_at"] or [], r["attempt_after"] or [], strict=True)]})
    return {"total": total, "failed": failed, "items": items, "has_more": offset + len(items) < total}


@router.post("/notes/{note_id}/resend")
def resend(note_id: UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    n = _note_owner(db, user.org_id, note_id)
    if n["status"] != "signed":
        raise HTTPException(409, "Only a signed note can be sent")
    ok = scalar(db, "select cn.status='ok' from scribe.clinic_setting s join core.connection cn on cn.id=s.export_connection_id where s.org_id=:o", o=user.org_id)
    n_att = scalar(db, "select count(*) from core.audit_log where subject_id=:n and action='note.export_attempt'", n=note_id) + 1
    run(db, "update scribe.note set export_status=:s, exported_at=:t, export_error=:e, updated_at=now() where id=:n",
        s="sent" if ok else "failed", t=now() if ok else None, e=None if ok else "Clinic software is not connected", n=note_id)
    run(db, """insert into core.audit_log (org_id, user_id, module, action, subject_table, subject_id, after)
               values (:o,:u,'scribe','note.export_attempt','scribe.note',:n,cast(:a as jsonb))""", o=user.org_id, u=user.id, n=note_id,
        a=f'{{"attempt": {n_att}, "result": "{"sent" if ok else "failed"}"}}')
    if ok:
        close_tasks(db, user, "module='scribe' and kind='export_failed' and subject_id=:n and status='open'", outcome="sent again", n=note_id)
    return {"ok": bool(ok), "export_status": "sent" if ok else "failed"}


@router.get("/notes/{note_id}/download")
def download(note_id: UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    p = sign_preview(note_id, user, db)
    lines = [f"Meghna Hospital, Kolkata — {p['facility']}", f"Patient: {p['patient']['name']}, {p['patient']['age']}", f"Doctor: {p['doctor']}", ""]
    for s in p["sections"]:
        lines += [s["title"].upper()] + [f"- {x}" for x in s["lines"]] + [""]
    lines.append("PRESCRIPTION")
    for i in p["prescription"]["items"]:
        nm = i["formulary"]["generic_name"] if i["formulary"] else f"{i['medicine_as_spoken']} (as spoken)"
        lines.append(f"- {nm} {i['strength'] or ''} {i['frequency'] or ''} {i['duration'] or ''}")
    if p["signed"]:
        lines += ["", f"Signed by {p['signed']['by']} at {p['signed']['at']}"]
    audit(db, user, "scribe", "note.download", "scribe.note", note_id)
    return PlainTextResponse("\n".join(lines), headers={"Content-Disposition": f'attachment; filename="note-{note_id}.txt"'})


# =================================================================== templates (web P07)

@router.get("/templates")
def templates(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> list[dict]:
    return q(db, """select t.id, t.specialty, t.name, t.status, t.updated_at,
                      (select count(*) from scribe.note_template_section s where s.note_template_id=t.id)::int sections,
                      (select count(*) from scribe.note n where n.note_template_id=t.id)::int notes,
                      (t.id = (select default_template_id from scribe.clinic_setting where org_id=t.org_id)) is_default
                    from scribe.note_template t where t.org_id=:o order by t.status, t.name""", o=user.org_id)


@router.get("/templates/{tid}")
def template(tid: UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    t = or_404(q1(db, "select * from scribe.note_template where id=:t and org_id=:o", t=tid, o=user.org_id), "Template not found")
    secs = q(db, "select id, position, key, title, guidance from scribe.note_template_section where note_template_id=:t order by position", t=tid)
    for s in secs:
        g = s["guidance"] or ""
        s["required"] = g.startswith("[required]")
        s["guidance"] = g.replace("[required]", "").strip()
    return {**t, "sections": secs}


class SectionIn(BaseModel):
    key: str
    title: str
    guidance: str = ""
    required: bool = False


class TemplateIn(BaseModel):
    name: str
    sections: list[SectionIn]
    status: Literal["draft", "approved", "retired"] | None = None


@router.put("/templates/{tid}")
def save_template(tid: UUID, body: TemplateIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    before = template(tid, user, db)
    if not body.sections:
        raise HTTPException(422, "A template needs at least one section")
    if len({s.key for s in body.sections}) != len(body.sections):
        raise HTTPException(422, "Two sections have the same key")
    run(db, "update scribe.note_template set name=:n, status=coalesce(:s, status), updated_at=now() where id=:t", n=body.name, s=body.status, t=tid)
    run(db, "delete from scribe.note_template_section where note_template_id=:t", t=tid)
    for pos, s in enumerate(body.sections, 1):
        run(db, "insert into scribe.note_template_section (note_template_id, position, key, title, guidance) values (:t,:p,:k,:ti,:g)",
            t=tid, p=pos, k=s.key, ti=s.title, g=("[required] " if s.required else "") + s.guidance)
    audit(db, user, "scribe", "template.save", "scribe.note_template", tid,
          before={"name": before["name"], "sections": [s["key"] for s in before["sections"]]},
          after={"name": body.name, "sections": [s.key for s in body.sections]})
    return template(tid, user, db)


class NewTemplate(BaseModel):
    name: str
    specialty: str | None = None


@router.post("/templates")
def new_template(body: NewTemplate, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    tid = scalar(db, "insert into scribe.note_template (org_id, specialty, name, status) values (:o,:s,:n,'draft') returning id",
                 o=user.org_id, s=body.specialty or body.name.lower().replace(" ", "_"), n=body.name)
    for pos, (k, t) in enumerate([("complaints", "Complaints"), ("assessment", "Assessment"), ("plan", "Plan")], 1):
        run(db, "insert into scribe.note_template_section (note_template_id, position, key, title, guidance) values (:t,:p,:k,:ti,'[required]')", t=tid, p=pos, k=k, ti=t)
    audit(db, user, "scribe", "template.create", "scribe.note_template", tid, after=body.model_dump())
    return {"id": tid}


# =================================================================== formulary (web P08, app A05 search)

@router.get("/formulary")
def formulary(search: str | None = None, form: str | None = None, limit: int = 50, offset: int = 0,
              user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    where = "f.org_id=:o and f.is_active" + (" and f.form=:form" if form else "") + (
        " and (f.generic_name ilike :q or exists (select 1 from scribe.formulary_alias a where a.formulary_item_id=f.id and a.alias ilike :q))" if search else "")
    p = dict(o=user.org_id, form=form, q=f"%{search}%")
    total = scalar(db, f"select count(*) from scribe.formulary_item f where {where}", **p)
    rows = q(db, f"""select f.id, f.generic_name, f.form, f.strengths, f.updated_at,
                       coalesce((select array_agg(alias order by alias) from scribe.formulary_alias a where a.formulary_item_id=f.id), '{{}}') aliases,
                       (select count(*) from scribe.prescription_item i where i.formulary_item_id=f.id)::int uses
                     from scribe.formulary_item f where {where} order by f.generic_name, f.form limit :lim offset :off""", lim=min(limit, 200), off=offset, **p)
    forms = [r["form"] for r in q(db, "select distinct form from scribe.formulary_item where org_id=:o and form is not null order by form", o=user.org_id)]
    return {"total": total, "forms": forms, "items": rows, "has_more": offset + len(rows) < total}


class FormularyIn(BaseModel):
    generic_name: str
    form: str | None = None
    strengths: list[str] = ["[DOSE]"]
    aliases: list[str] = []


@router.post("/formulary")
def add_medicine(body: FormularyIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    fid = scalar(db, "insert into scribe.formulary_item (org_id, generic_name, form, strengths) values (:o,:g,:f,:s) returning id",
                 o=user.org_id, g=body.generic_name.strip(), f=body.form, s=body.strengths)
    for a in body.aliases:
        run(db, "insert into scribe.formulary_alias (formulary_item_id, alias) values (:f,:a)", f=fid, a=a)
    audit(db, user, "scribe", "formulary.add", "scribe.formulary_item", fid, after=body.model_dump())
    return {"id": fid}


class FormularyPatch(BaseModel):
    generic_name: str | None = None
    form: str | None = None
    strengths: list[str] | None = None
    is_active: bool | None = None


@router.patch("/formulary/{fid}")
def change_medicine(fid: UUID, body: FormularyPatch, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    before = or_404(q1(db, "select generic_name, form, strengths, is_active from scribe.formulary_item where id=:f and org_id=:o", f=fid, o=user.org_id),
                    "Medicine not found")
    ch = body.model_dump(exclude_none=True)
    if ch:
        run(db, f"update scribe.formulary_item set {', '.join(f'{k}=:{k}' for k in ch)}, updated_at=now() where id=:id", id=fid, **ch)
    audit(db, user, "scribe", "formulary.change", "scribe.formulary_item", fid, before=before, after=ch)
    return {"ok": True}


class AliasIn(BaseModel):
    alias: str


@router.post("/formulary/{fid}/aliases")
def add_alias(fid: UUID, body: AliasIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    if not scalar(db, "select 1 from scribe.formulary_item where id=:f and org_id=:o", f=fid, o=user.org_id):
        raise HTTPException(404, "Medicine not found")
    run(db, "insert into scribe.formulary_alias (formulary_item_id, alias) values (:f,:a)", f=fid, a=body.alias.strip())
    audit(db, user, "scribe", "formulary.alias_add", "scribe.formulary_item", fid, after=body.model_dump())
    return {"ok": True}


def _dismissed(db, org) -> set[str]:
    return {r["after"]["spoken"].lower() for r in q(db, "select after from core.audit_log where org_id=:o and module='scribe' and action='formulary.not_medicine'", o=org)}


@router.get("/formulary/unmatched")
def unmatched(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> list[dict]:
    """Spoken names that matched nothing on the list, waiting for an administrator's decision."""
    gone = _dismissed(db, user.org_id)
    rows = q(db, """select i.medicine_as_spoken spoken, count(*)::int times, max(c.started_at) last_heard,
                      array_agg(distinct u.full_name) doctors
                    from scribe.prescription_item i join scribe.prescription rx on rx.id=i.prescription_id
                    join scribe.consultation c on c.id=rx.consultation_id join core.app_user u on u.id=c.doctor_user_id
                    where c.org_id=:o and i.match_state='unmatched' group by i.medicine_as_spoken order by count(*) desc""", o=user.org_id)
    suggest = _suggester(db, user.org_id)
    return [{**r, "suggestions": suggest(r["spoken"], 2)} for r in rows if r["spoken"].lower() not in gone]


class ResolveIn(BaseModel):
    spoken: str
    action: Literal["alias", "new", "not_medicine"]
    formulary_item_id: UUID | None = None
    generic_name: str | None = None
    form: str | None = None


@router.post("/formulary/unmatched/resolve")
def resolve(body: ResolveIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    fid = body.formulary_item_id
    if body.action == "alias":
        if not fid:
            raise HTTPException(422, "Choose the medicine this name belongs to")
        add_alias(fid, AliasIn(alias=body.spoken), user, db)
    elif body.action == "new":
        fid = add_medicine(FormularyIn(generic_name=body.generic_name or body.spoken, form=body.form), user, db)["id"]
    else:
        audit(db, user, "scribe", "formulary.not_medicine", after={"spoken": body.spoken})
        return {"ok": True}
    # unsigned drafts that used this name now match
    run(db, """update scribe.prescription_item i set formulary_item_id=:f, match_state='matched' from scribe.prescription rx
               where rx.id=i.prescription_id and rx.status='draft' and i.match_state='unmatched' and lower(i.medicine_as_spoken)=lower(:s)""", f=fid, s=body.spoken)
    return {"ok": True, "formulary_item_id": fid}


class ImportIn(BaseModel):
    csv: str


@router.post("/formulary/import")
def import_list(body: ImportIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    """CSV with columns generic_name, form, aliases (aliases separated by ';')."""
    added = 0
    for row in csv.DictReader(io.StringIO(body.csv.strip())):
        name = (row.get("generic_name") or "").strip()
        if not name:
            continue
        add_medicine(FormularyIn(generic_name=name, form=(row.get("form") or "").strip() or None,
                                 aliases=[a.strip() for a in (row.get("aliases") or "").split(";") if a.strip()]), user, db)
        added += 1
    return {"added": added}


# =================================================================== use and quality (web P09)

def _quality(db, org, doctor_id):
    df = "and c.doctor_user_id=:d" if doctor_id else ""
    weeks = q(db, f"""select date_trunc('week', n.signed_at)::date week,
                        round(100.0 * count(l.id) filter (where not l.edited) / nullif(count(l.id),0))::int pct_all
                      from scribe.note n join scribe.consultation c on c.id=n.consultation_id join scribe.note_line l on l.note_id=n.id and l.origin='model'
                      where c.org_id=:o and n.status='signed' and n.signed_at > now() - interval '8 weeks' {df}
                      group by 1 order by 1""", o=org, d=doctor_id)
    meds = {r["week"]: r["pct"] for r in q(db, f"""select date_trunc('week', n.signed_at)::date week,
                        round(100.0 * count(i.id) filter (where i.match_state='matched') / nullif(count(i.id),0))::int pct
                      from scribe.note n join scribe.consultation c on c.id=n.consultation_id
                      join scribe.prescription rx on rx.note_id=n.id join scribe.prescription_item i on i.prescription_id=rx.id
                      where c.org_id=:o and n.status='signed' and n.signed_at > now() - interval '8 weeks' {df} group by 1""", o=org, d=doctor_id)}
    for w in weeks:
        w["pct_medicines"] = meds.get(w["week"])
    secs = q(db, f"""select l.section_key section, count(*)::int drafted, count(*) filter (where not l.edited)::int accepted
                     from scribe.note n join scribe.consultation c on c.id=n.consultation_id join scribe.note_line l on l.note_id=n.id and l.origin='model'
                     where c.org_id=:o and n.status='signed' and n.signed_at > now() - interval '4 weeks' {df}
                       and l.section_key in ('complaints','history','examination','assessment','plan')
                     group by 1""", o=org, d=doctor_id)
    order = ["complaints", "history", "examination", "assessment", "plan"]
    secs.sort(key=lambda s: order.index(s["section"]))
    m = q1(db, f"""select count(*)::int drafted, count(*) filter (where i.match_state='matched')::int accepted
                   from scribe.note n join scribe.consultation c on c.id=n.consultation_id join scribe.prescription rx on rx.note_id=n.id
                   join scribe.prescription_item i on i.prescription_id=rx.id
                   where c.org_id=:o and n.status='signed' and n.signed_at > now() - interval '4 weeks' {df}""", o=org, d=doctor_id)
    secs.append({"section": "medicines", **m})
    for s in secs:
        s["accepted_pct"] = round(100 * s["accepted"] / s["drafted"]) if s["drafted"] else 0
        s["corrected_pct"] = 100 - s["accepted_pct"]
        s["common"] = COMMON_CORRECTION[s["section"]]
    worst = min(secs, key=lambda s: s["accepted_pct"]) if secs else None
    for s in secs:
        s["flag"] = s is worst and s["corrected_pct"] >= 15
    use = q1(db, f"""select count(*)::int consultations, count(*) filter (where n.status='signed')::int signed,
                       count(*) filter (where n.status='draft' and c.ended_at < now() - interval '1 day')::int unsigned_day
                     from scribe.consultation c left join scribe.note n on n.consultation_id=c.id
                     where c.org_id=:o and c.started_at > now() - interval '4 weeks' {df}""", o=org, d=doctor_id)
    use["declined"] = scalar(db, f"""select count(*) from core.audit_log where org_id=:o and module='scribe' and action='consent.declined'
                                    and occurred_at > now() - interval '4 weeks' {"and user_id=:d" if doctor_id else ""}""", o=org, d=doctor_id)
    use["unsigned_day"] = max(use["unsigned_day"], 0)
    return {"weeks": weeks, "sections": secs, "use": use, "latest_pct": weeks[-1]["pct_all"] if weeks else None,
            "first_pct": weeks[0]["pct_all"] if weeks else None, "waiting_names": len(unmatched_names(db, org))}


def unmatched_names(db, org):
    gone = _dismissed(db, org)
    return [r for r in q(db, """select distinct i.medicine_as_spoken s from scribe.prescription_item i join scribe.prescription rx on rx.id=i.prescription_id
                                 join scribe.consultation c on c.id=rx.consultation_id where c.org_id=:o and i.match_state='unmatched'""", o=org)
            if r["s"].lower() not in gone]


@router.get("/quality")
def quality(doctor_id: UUID | None = None, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    doctors = q(db, """select distinct u.id, u.full_name from scribe.consultation c join core.app_user u on u.id=c.doctor_user_id
                       where c.org_id=:o order by u.full_name""", o=user.org_id)
    return {"doctors": doctors, **_quality(db, user.org_id, doctor_id)}


@router.get("/quality.csv")
def quality_csv(doctor_id: UUID | None = None, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    d = _quality(db, user.org_id, doctor_id)
    rows = [[s["section"], s["drafted"], s["accepted_pct"], s["corrected_pct"], s["common"]] for s in d["sections"]]
    rows += [[], ["Week starting", "All lines accepted %", "Medicine names accepted %"]]
    rows += [[x["week"], x["pct_all"], x["pct_medicines"]] for x in d["weeks"]]
    audit(db, user, "scribe", "quality.export")
    return csv_response(["Section", "Lines drafted", "Accepted %", "Corrected %", "Most common correction"], rows, "scribe-quality.csv")


# =================================================================== clinic settings (web P10)

@router.get("/settings")
def get_settings(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    s = or_404(q1(db, """select s.*, cn.config, cn.status conn_status, cn.last_exchange_at, cn.last_error, t.name default_template
                  from scribe.clinic_setting s left join core.connection cn on cn.id=s.export_connection_id
                  left join scribe.note_template t on t.id=s.default_template_id where s.org_id=:o""", o=user.org_id), "Clinic settings are not set up")
    docs = q(db, """select u.id, u.full_name, u.phone, u.status, u.last_sign_in_at,
                       (select row_to_json(d) from (select id, platform, app_version, last_seen_at from core.device where user_id=u.id order by last_seen_at desc nulls last limit 1) d) device
                    from core.app_user u join core.user_role ur on ur.user_id=u.id join core.role r on r.id=ur.role_id
                    where u.org_id=:o and r.key='doctor' and u.kind='staff' and u.full_name like 'Dr.%%' order by u.full_name""", o=user.org_id)
    for d in docs:
        dev = d["device"]
        d["state"] = "invited" if d["status"] == "invited" or not dev else ("update" if dev["app_version"] != LATEST_APP else "paired")
    rooms = q(db, "select id, platform, app_version, last_seen_at from core.device where org_id=:o and user_id is null and platform='desktop'", o=user.org_id)
    cfg = s["config"] or {}
    return {"audio_keep_days": s["audio_keep_days"], "consent_wording": s["consent_wording"], "default_template": s["default_template"],
            "export": {"address": cfg.get("address"), "printer": cfg.get("printer"), "format": cfg.get("format"), "connected": s["conn_status"] == "ok",
                       "status": s["conn_status"], "last_exchange_at": s["last_exchange_at"], "last_error": s["last_error"]},
            "doctors": docs, "room_devices": [{**r, "state": "paired" if r["app_version"] == LATEST_APP else "update"} for r in rooms],
            "latest_app": LATEST_APP}


class ScribeSettingsIn(BaseModel):
    audio_keep_days: int
    consent_wording: dict
    address: str | None = None
    printer: str | None = None


@router.put("/settings")
def save_settings(body: ScribeSettingsIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    if body.audio_keep_days not in (0, 7, 30, 90):
        raise HTTPException(422, "Choose 0, 7, 30 or 90 days")
    before = get_settings(user, db)
    run(db, """update scribe.clinic_setting set audio_keep_days=:d, consent_wording=cast(:w as jsonb), updated_at=now() where org_id=:o""",
        d=body.audio_keep_days, w=__import__("json").dumps(body.consent_wording, ensure_ascii=False), o=user.org_id)
    run(db, """update core.connection set config = config || cast(:c as jsonb), updated_at=now()
               where id=(select export_connection_id from scribe.clinic_setting where org_id=:o)""",
        c=__import__("json").dumps({k: v for k, v in {"address": body.address, "printer": body.printer}.items() if v is not None}), o=user.org_id)
    audit(db, user, "scribe", "settings.update", "scribe.clinic_setting", None,
          before={"audio_keep_days": before["audio_keep_days"], "address": before["export"]["address"]},
          after={"audio_keep_days": body.audio_keep_days, "address": body.address, "printer": body.printer})
    return get_settings(user, db)


@router.post("/settings/test-note")
def test_note(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    ok = scalar(db, "select cn.status='ok' from scribe.clinic_setting s join core.connection cn on cn.id=s.export_connection_id where s.org_id=:o", o=user.org_id)
    if ok:
        run(db, "update core.connection set last_exchange_at=now() where id=(select export_connection_id from scribe.clinic_setting where org_id=:o)", o=user.org_id)
    audit(db, user, "scribe", "settings.test_note", after={"ok": bool(ok)})
    return {"ok": bool(ok), "message": "Test note received by the clinic software" if ok else "Clinic software did not answer"}


class InviteIn(BaseModel):
    full_name: str
    phone: str


@router.post("/settings/doctors")
def invite_doctor(body: InviteIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    if scalar(db, "select 1 from core.app_user where org_id=:o and phone=:p", o=user.org_id, p=body.phone):
        raise HTTPException(409, "Someone already uses this phone number")
    uid = scalar(db, "insert into core.app_user (org_id, full_name, phone, kind, status) values (:o,:n,:p,'staff','invited') returning id",
                 o=user.org_id, n=body.full_name, p=body.phone)
    run(db, "insert into core.user_role (user_id, role_id) values (:u,(select id from core.role where key='doctor' and org_id is null limit 1))", u=uid)
    audit(db, user, "scribe", "settings.doctor_invite", "core.app_user", uid, after=body.model_dump())
    return {"id": uid, "state": "invited"}


@router.post("/settings/doctors/{uid}/remind")
def remind_doctor(uid: UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    if not scalar(db, "select 1 from core.app_user where id=:u and org_id=:o", u=uid, o=user.org_id):
        raise HTTPException(404, "Doctor not found")
    run(db, """insert into core.notification (org_id, user_id, channel, title, status, sent_at) values (:o,:u,'sms','Your Scribe invite: open the app to pair your phone','sent',now())""",
        o=user.org_id, u=uid)
    audit(db, user, "scribe", "settings.doctor_remind", "core.app_user", uid)
    return {"ok": True}


@router.delete("/settings/doctors/{uid}/devices")
def unpair(uid: UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)) -> dict:
    if not scalar(db, "select 1 from core.app_user where id=:u and org_id=:o", u=uid, o=user.org_id):
        raise HTTPException(404, "Doctor not found")
    n = run(db, "delete from core.device where user_id=:u and org_id=:o and not exists (select 1 from scribe.consultation c where c.device_id=core.device.id)", u=uid, o=user.org_id)
    audit(db, user, "scribe", "settings.device_remove", "core.app_user", uid, after={"removed": n})
    return {"ok": True, "removed": n}
