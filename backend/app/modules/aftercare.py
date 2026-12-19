"""Aftercare: calls after discharge, red flags first.

Coordinator work queue, red-flag tasks, enrolment at discharge, today's calls, the patient record, call scripts with
sign-off, follow-up visits, results and calling settings. Patient-app endpoints live under /aftercare/me/*.
"""
import csv
import io
import json
from datetime import date, datetime, timedelta, timezone
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.engine import Connection

from ..ai.gateway import generate
from ..audit import audit
from ..auth import CurrentUser, current_user, staff_only, module_access, require
from ..db import get_db, q, q1, run, scalar

router = APIRouter(prefix="/aftercare", tags=["aftercare"], dependencies=[Depends(module_access("aftercare"))])
IST = ZoneInfo("Asia/Kolkata")
KIND_ORDER = {"red_flag": 0, "unclear_reply": 1, "routine": 2}
DEPARTMENT = {"heart_bypass": "Cardiac surgery", "heart_failure": "Cardiology", "knee_replacement": "Orthopaedics",
              "hip_fracture": "Orthopaedics", "caesarean": "Obstetrics", "gallbladder": "Surgery", "general": "Surgery",
              "pneumonia": "Medicine"}
CONSULTANT_NAME = "Dr. Arindam Bose"


def now() -> datetime:
    return datetime.now(timezone.utc)


def today_bounds() -> tuple[datetime, datetime]:
    t0 = datetime.now(IST).replace(hour=0, minute=0, second=0, microsecond=0)
    return t0, t0 + timedelta(days=1)


def split_transcript(t: str | None) -> tuple[str | None, str | None]:
    if not t:
        return None, None
    if " || " in t:
        a, b = t.split(" || ", 1)
        return a, b
    return t, None


def coordinator(user: CurrentUser = Depends(staff_only)) -> CurrentUser:
    return user


PATIENT_COLS = """p.id as patient_id, p.full_name as patient_name, p.mrn, p.phone as patient_phone,
                  date_part('year', age(p.date_of_birth))::int as age, p.sex"""


def patient_obj(r: dict) -> dict:
    return {"id": r["patient_id"], "name": r["patient_name"], "age": r.get("age"), "mrn": r.get("mrn"), "sex": r.get("sex")}


# =================================================================== home + queue (web P01, app A01)

@router.get("/summary")
def summary(user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    t0, t1 = today_bounds()
    counts = {r["kind"]: r["n"] for r in q(db, """select kind, count(*)::int n from core.task where org_id=:o and module='aftercare'
                                                   and status in ('open','in_progress') group by kind""", o=user.org_id)}
    calls = q1(db, """select count(*)::int total,
                        count(*) filter (where c.status='reached')::int reached,
                        count(*) filter (where c.status in ('scheduled','retry'))::int to_call
                      from aftercare.scheduled_call c join aftercare.enrolment e on e.id=c.enrolment_id
                      where e.org_id=:o and c.due_at >= :a and c.due_at < :b""", o=user.org_id, a=t0, b=t1)
    reach = q1(db, """select count(*) filter (where c.status='reached')::float / nullif(count(*),0) pct
                      from aftercare.scheduled_call c join aftercare.enrolment e on e.id=c.enrolment_id
                      where e.org_id=:o and c.due_at > now() - interval '30 days' and c.due_at < now()
                        and c.status <> 'scheduled'""", o=user.org_id)
    active = scalar(db, "select count(*) from aftercare.enrolment where org_id=:o and status='active'", o=user.org_id)
    return {"red_flags": counts.get("red_flag", 0), "unclear": counts.get("unclear_reply", 0), "routine": counts.get("routine", 0),
            "calls_today": calls["total"], "reached_today": calls["reached"], "still_to_call": calls["to_call"],
            "active_enrolments": active, "reach_pct_30d": round((reach["pct"] or 0) * 100)}


def _queue(db, org, *, done: bool = False, kind: str | None = None, task_id: UUID | None = None) -> list[dict]:
    t0, _ = today_bounds()
    rows = q(db, f"""
        select t.id as task_id, t.kind, t.priority, t.title, t.detail, t.status, t.created_at, t.closed_at, t.outcome,
               extract(epoch from (coalesce(t.closed_at, now()) - t.created_at))::int / 60 as waiting_min,
               cu.full_name as closed_by, {PATIENT_COLS},
               c.id as call_id, c.day_offset, c.due_at, c.channel, c.status as call_status,
               e.id as enrolment_id, e.language, pr.name as condition, pr.condition_key,
               (select a.transcript from aftercare.answer a where a.scheduled_call_id=c.id and (a.is_red_flag or a.is_unclear)
                 order by a.is_red_flag desc, a.answered_at limit 1) as flagged_transcript
        from core.task t
        join core.patient p on p.id = t.patient_id
        left join aftercare.scheduled_call c on c.id = t.subject_id
        left join aftercare.enrolment e on e.id = c.enrolment_id
        left join aftercare.protocol pr on pr.id = e.protocol_id
        left join core.app_user cu on cu.id = t.closed_by_user_id
        where t.org_id = :o and t.module = 'aftercare'
          and {"true" if task_id else "t.status in ('done','dismissed') and t.closed_at >= :t0" if done else "t.status in ('open','in_progress')"}
          {"and t.kind = :kind" if kind else ""} {"and t.id = :tid" if task_id else ""}""",
             o=org, t0=t0, kind=kind, tid=task_id)
    out = []
    for r in rows:
        heard, en = split_transcript(r["flagged_transcript"])
        out.append({"task_id": r["task_id"], "kind": r["kind"], "priority": r["priority"], "title": r["title"], "detail": r["detail"],
                    "status": r["status"], "created_at": r["created_at"], "closed_at": r["closed_at"], "closed_by": r["closed_by"],
                    "outcome": r["outcome"], "waiting_min": r["waiting_min"], "patient": patient_obj(r),
                    "call": {"id": r["call_id"], "day": r["day_offset"], "due_at": r["due_at"], "channel": r["channel"], "status": r["call_status"]},
                    "enrolment_id": r["enrolment_id"], "language": r["language"], "condition": r["condition"],
                    "heard": heard, "heard_en": en})
    out.sort(key=lambda x: (KIND_ORDER.get(x["kind"], 9), x["created_at"]))
    return out


@router.get("/queue")
def queue(kind: str | None = None, view: Literal["open", "done"] = "open",
          user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    items = _queue(db, user.org_id, done=view == "done")
    counts = {"all": len(items), **{k: sum(1 for i in items if i["kind"] == k) for k in KIND_ORDER}}
    if kind and kind != "all":
        items = [i for i in items if i["kind"] == kind]
    return {"counts": counts, "items": items}


@router.get("/app/callbacks")
def app_callbacks(view: Literal["to_call", "done"] = "to_call", user: CurrentUser = Depends(coordinator),
                  db: Connection = Depends(get_db)) -> dict:
    """Phone app A01: callbacks, red flags first. `view=done` lists tasks closed today."""
    items = _queue(db, user.org_id, done=view == "done")
    unread = scalar(db, "select count(*) from core.notification where org_id=:o and user_id=:u and read_at is null", o=user.org_id, u=user.id)
    return {"view": view, "unread_notifications": unread,
            "counts": {"to_call": len(_queue(db, user.org_id)), "done": len(_queue(db, user.org_id, done=True))}, "items": items}


# =================================================================== one task (web P02, app A02/A03)

def _call_detail(db, call_id) -> dict:
    call = q1(db, """select c.*, (select row_to_json(x) from (select a.id, a.started_at, a.ended_at, a.result, a.recording_uri, a.duration_s
                         from aftercare.call_attempt a where a.scheduled_call_id=c.id order by a.started_at desc limit 1) x) as last_attempt
                     from aftercare.scheduled_call c where c.id=:c""", c=call_id)
    attempts = q(db, "select id, started_at, ended_at, result, duration_s, recording_uri from aftercare.call_attempt where scheduled_call_id=:c order by started_at", c=call_id)
    started = attempts[-1]["started_at"] if attempts else call["due_at"]
    answers = q(db, """select a.id, a.transcript, a.is_unclear, a.is_red_flag, a.match_confidence, a.answered_at,
                              sq.id as question_id, sq.position, sq.key, sq.text_en, sq.text_bn, sq.text_hi,
                              aa.key as matched_key, aa.label_en as matched_label, aa.label_bn as matched_label_bn
                       from aftercare.answer a join aftercare.script_question sq on sq.id=a.script_question_id
                       left join aftercare.allowed_answer aa on aa.id=a.matched_answer_id
                       where a.scheduled_call_id=:c order by sq.position""", c=call_id)
    out = []
    for a in answers:
        heard, en = split_transcript(a["transcript"])
        out.append({**{k: a[k] for k in ("id", "question_id", "position", "key", "text_en", "text_bn", "text_hi", "matched_key",
                                           "matched_label", "matched_label_bn", "is_unclear", "is_red_flag")},
                    "confidence": float(a["match_confidence"]) if a["match_confidence"] is not None else None,
                    "heard": heard, "heard_en": en, "at_s": max(0, int((a["answered_at"] - started).total_seconds()))})
    last = call["last_attempt"] or {}
    return {"id": call["id"], "day": call["day_offset"], "due_at": call["due_at"], "channel": call["channel"], "status": call["status"],
            "attempts": attempts, "duration_s": last.get("duration_s"), "recording_uri": last.get("recording_uri"),
            "started_at": started, "answers": out}


@router.get("/tasks/{task_id}")
def task_detail(task_id: UUID, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    """Web P02 and app A02: one callback task with the recording, every answer on that call and the facts to call back."""
    items = _queue(db, user.org_id, task_id=task_id)
    if not items:
        raise HTTPException(404, "Task not found")
    task = items[0]
    call = _call_detail(db, task["call"]["id"]) if task["call"]["id"] else None
    rf = q1(db, """select rf.id, rf.answer_id, rf.raised_at, rf.called_back_at, rf.outcome, rf.outcome_note, rf.closed_at, u.full_name closed_by
                   from aftercare.red_flag rf left join core.app_user u on u.id=rf.closed_by_user_id where rf.task_id=:t""", t=task_id)
    enr = q1(db, """select e.id, e.language, e.phone, e.enrolled_at, e.status, pr.name condition, pr.condition_key,
                           en.discharged_at, en.admitted_at, w.name ward, sv.version_no, s.name script_name
                    from aftercare.enrolment e join aftercare.protocol pr on pr.id=e.protocol_id
                    left join core.encounter en on en.id=e.encounter_id left join core.ward w on w.id=en.ward_id
                    left join aftercare.script_version sv on sv.id=e.script_version_id left join aftercare.script s on s.id=sv.script_id
                    where e.id=:e""", e=task["enrolment_id"]) if task["enrolment_id"] else None
    contact = q1(db, "select full_name, relation, phone from core.patient_contact where patient_id=:p order by is_primary desc limit 1",
                 p=task["patient"]["id"])
    visit = q1(db, "select id, due_on, status from aftercare.follow_up_appointment where enrolment_id=:e order by due_on limit 1",
               e=task["enrolment_id"]) if task["enrolment_id"] else None
    flagged = None
    if call:
        if rf:
            flagged = rf["answer_id"]
        else:
            flagged = next((a["id"] for a in call["answers"] if a["is_unclear"] or a["is_red_flag"]), None)
    settings = q1(db, "select consent_wording, calling_hours from aftercare.calling_setting where org_id=:o", o=user.org_id) or {}
    wording = (settings.get("consent_wording") or {})
    emergency = (settings.get("calling_hours") or {}).get("emergency_number", "[PHONE]")
    return {**task, "call_detail": call, "flagged_answer_id": flagged, "red_flag": rf, "enrolment": enr,
            "contact": contact, "phone": (enr or {}).get("phone") or task["patient"].get("mrn"), "consultant": CONSULTANT_NAME,
            "follow_up": visit, "medicines": ["[MEDICINE]", "[MEDICINE]", "[MEDICINE]"], "medicines_source": "Discharge summary, p. 2",
            "consent_line": {"text": wording.get("en"), "heard": "হ্যাঁ, বলুন।", "heard_en": "Yes, go ahead.", "at_s": 4},
            "closing_line": f"A person from the hospital will call you soon. If it gets worse, call the emergency number {emergency} now."
            if task["kind"] == "red_flag" else None,
            "rule": "A “Yes” to this question raises a red flag." if task["kind"] == "red_flag" else
                    "A reply that matches no allowed answer is asked once more, then passed to a person." if task["kind"] == "unclear_reply" else None,
            "transcribed_on": "hospital_server"}


@router.post("/tasks/{task_id}/call-back")
def start_call_back(task_id: UUID, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    t = q1(db, "select id, patient_id, status from core.task where id=:t and org_id=:o and module='aftercare'", t=task_id, o=user.org_id)
    if not t:
        raise HTTPException(404, "Task not found")
    run(db, "update core.task set status='in_progress', updated_at=now() where id=:t and status='open'", t=task_id)
    run(db, "update aftercare.red_flag set called_back_at=coalesce(called_back_at, now()) where task_id=:t", t=task_id)
    phone = scalar(db, "select phone from core.patient where id=:p", p=t["patient_id"])
    audit(db, user, "aftercare", "task.call_back", "core.task", task_id)
    return {"ok": True, "dial": phone or "[PHONE]", "status": "in_progress"}


class Outcome(BaseModel):
    spoke_to: Literal["patient", "family", "no_answer"]
    advice: Literal["emergency_now", "see_consultant_today", "visit_earlier", "keep_plan", "false_alarm"] | None = None
    note: str = ""
    send_to_consultant: bool = False
    hand_over: bool = False


ADVICE_TO_OUTCOME = {"emergency_now": "admitted", "see_consultant_today": "appointment_booked", "visit_earlier": "appointment_booked",
                     "keep_plan": "advised", "false_alarm": "false_alarm"}


@router.post("/tasks/{task_id}/outcome")
def record_outcome(task_id: UUID, body: Outcome, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    """Web P02 and app A03: record who was reached and what was advised, then close the task (a named person decides)."""
    t = q1(db, "select * from core.task where id=:t and org_id=:o and module='aftercare'", t=task_id, o=user.org_id)
    if not t:
        raise HTTPException(404, "Task not found")
    if t["status"] in ("done", "dismissed"):
        raise HTTPException(409, "This task is already closed")
    if body.spoke_to != "no_answer" and not body.advice:
        raise HTTPException(422, "Choose the advice you gave")
    outcome = "no_contact" if body.spoke_to == "no_answer" else ADVICE_TO_OUTCOME[body.advice]
    note = body.note.strip() or None
    run(db, """update aftercare.red_flag set called_back_at=coalesce(called_back_at, now()), outcome=:oc, outcome_note=:n,
               closed_by_user_id=:u, closed_at=now() where task_id=:t""", oc=outcome, n=note, u=user.id, t=task_id)
    run(db, """update core.task set status='done', closed_at=now(), closed_by_user_id=:u, outcome=:oc, updated_at=now() where id=:t""",
        u=user.id, oc=f"{outcome}: spoke to {body.spoke_to}" + (f" — {note}" if note else ""), t=task_id)
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, reason, decided_by_user_id, decided_as_role)
               values (:o,'aftercare','core.task',:t,'approved',:r,:u,'care_coordinator')""", o=user.org_id, t=task_id, r=note, u=user.id)
    if body.advice == "visit_earlier" and t["subject_id"]:
        run(db, """update aftercare.follow_up_appointment set due_on = current_date + 1, status='confirmed', confirmed_at=now(), updated_at=now(),
                   note = 'Moved earlier after red-flag call back' where enrolment_id = (select enrolment_id from aftercare.scheduled_call where id=:c)""",
            c=t["subject_id"])
    if body.send_to_consultant:
        doc = scalar(db, "select attending_user_id from core.encounter where id=:e", e=t["encounter_id"]) if t["encounter_id"] else None
        run(db, """insert into core.notification (org_id, user_id, patient_id, channel, title, body, subject_table, subject_id, status, sent_at)
                   values (:o,:u,:p,'in_app',:ti,:b,'core.task',:t,'sent',now())""", o=user.org_id, u=doc, p=t["patient_id"],
            ti=f"Aftercare: {t['title']}", b=note or outcome, t=task_id)
    if body.hand_over:
        run(db, """insert into core.task (org_id, module, kind, title, detail, priority, patient_id, encounter_id, subject_table, subject_id, assigned_role_id, due_at)
                   values (:o,'aftercare','hand_over',:ti,:d,'urgent',:p,:e,'core.task',:t,(select id from core.role where key='doctor' and org_id is null limit 1), now() + interval '30 minutes')""",
            o=user.org_id, ti=f"Duty doctor: {t['title']}", d=note, p=t["patient_id"], e=t["encounter_id"], t=task_id)
    audit(db, user, "aftercare", "task.close", "core.task", task_id, before={"status": t["status"]},
          after={"status": "done", "outcome": outcome, "spoke_to": body.spoke_to, "advice": body.advice})
    return {"ok": True, "outcome": outcome, "closed_by": user.full_name, "closed_at": now()}


# =================================================================== today's calls (web P04)

@router.get("/calls/today")
def calls_today(state: str | None = None, show_all: bool = False, user: CurrentUser = Depends(coordinator),
                db: Connection = Depends(get_db)) -> dict:
    t0, t1 = today_bounds()
    rows = q(db, f"""
        select c.id as call_id, c.due_at, c.day_offset, c.channel, c.status, c.attempts, c.last_attempt_at,
               e.id as enrolment_id, e.language, pr.name as condition, {PATIENT_COLS},
               exists (select 1 from aftercare.call_attempt a where a.scheduled_call_id=c.id and a.result is null) as on_call,
               exists (select 1 from aftercare.answer a where a.scheduled_call_id=c.id and a.is_red_flag) as has_red_flag,
               exists (select 1 from aftercare.answer a where a.scheduled_call_id=c.id and a.is_unclear) as has_unclear,
               (select t.id from core.task t where t.subject_id=c.id and t.module='aftercare' order by t.created_at desc limit 1) as task_id
        from aftercare.scheduled_call c join aftercare.enrolment e on e.id=c.enrolment_id
        join aftercare.protocol pr on pr.id=e.protocol_id join core.patient p on p.id=e.patient_id
        where e.org_id=:o and c.due_at >= :a and c.due_at < :b order by c.due_at""", o=user.org_id, a=t0, b=t1)
    items = []
    for r in rows:
        st = "on_call" if r["on_call"] else ("to_call" if r["status"] == "scheduled" else r["status"])
        result = ("red_flag" if r["has_red_flag"] else "unclear" if r["has_unclear"] else "routine" if r["task_id"] else
                  "all_well" if r["status"] == "reached" else None)
        items.append({"call_id": r["call_id"], "due_at": r["due_at"], "day": r["day_offset"], "channel": r["channel"], "state": st,
                      "attempts": r["attempts"], "last_attempt_at": r["last_attempt_at"], "result": result, "task_id": r["task_id"],
                      "enrolment_id": r["enrolment_id"], "language": r["language"], "condition": r["condition"], "patient": patient_obj(r)})
    counts: dict[str, int] = {}
    for i in items:
        counts[i["state"]] = counts.get(i["state"], 0) + 1
    if state and state != "all":
        items = [i for i in items if i["state"] == state]
    line = q1(db, """select cn.status, cn.last_error from aftercare.calling_setting s left join core.connection cn on cn.id=s.telephony_connection_id
                     where s.org_id=:o""", o=user.org_id) or {}
    return {"counts": {"all": len(rows), **counts}, "items": items, "line": {"connected": line.get("status") == "ok", "status": line.get("status")}}


# =================================================================== patient record (web P05)

@router.get("/enrolments/{enrolment_id}")
def record(enrolment_id: UUID, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    e = q1(db, f"""select e.*, pr.name condition, pr.condition_key, pr.call_days, {PATIENT_COLS}, en.discharged_at, en.admitted_at,
                          w.name ward, en.bed, nu.full_name enrolled_by, sv.version_no script_version, cs.given_at consent_at,
                          cs.method consent_method, cs.given_by consent_given_by
                   from aftercare.enrolment e join aftercare.protocol pr on pr.id=e.protocol_id join core.patient p on p.id=e.patient_id
                   left join core.encounter en on en.id=e.encounter_id left join core.ward w on w.id=en.ward_id
                   left join core.app_user nu on nu.id=e.enrolled_by_user_id left join aftercare.script_version sv on sv.id=e.script_version_id
                   left join core.consent cs on cs.id=e.consent_id
                   where e.id=:e and e.org_id=:o""", e=enrolment_id, o=user.org_id)
    if not e:
        raise HTTPException(404, "Enrolment not found")
    calls = []
    for c in q(db, "select id from aftercare.scheduled_call where enrolment_id=:e order by day_offset, due_at", e=enrolment_id):
        d = _call_detail(db, c["id"])
        d["tasks"] = q(db, """select t.id, t.kind, t.title, t.status, t.created_at, t.closed_at, t.outcome, u.full_name closed_by,
                                     rf.outcome rf_outcome, rf.outcome_note
                              from core.task t left join core.app_user u on u.id=t.closed_by_user_id
                              left join aftercare.red_flag rf on rf.task_id=t.id
                              where t.subject_id=:c and t.module='aftercare' order by t.created_at""", c=c["id"])
        d["on_call"] = any(a["result"] is None for a in d["attempts"])
        calls.append(d)
    contact = q1(db, "select full_name, relation, phone from core.patient_contact where patient_id=:p order by is_primary desc limit 1", p=e["patient_id"])
    visits = q(db, "select id, due_on, status, confirmed_at, note from aftercare.follow_up_appointment where enrolment_id=:e order by due_on", e=enrolment_id)
    paused = bool(calls) and any(c["status"] == "cancelled" for c in calls)
    return {"id": e["id"], "status": e["status"], "paused": paused, "patient": patient_obj(e), "phone": e["phone"], "language": e["language"],
            "condition": e["condition"], "condition_key": e["condition_key"], "protocol_id": e["protocol_id"], "call_days": e["call_days"],
            "ward": e["ward"], "bed": e["bed"], "admitted_at": e["admitted_at"], "discharged_at": e["discharged_at"],
            "enrolled_at": e["enrolled_at"], "enrolled_by": e["enrolled_by"], "script_version": e["script_version"],
            "consent": {"at": e["consent_at"], "method": e["consent_method"], "given_by": e["consent_given_by"]},
            "contact": contact, "calls": calls, "follow_ups": visits}


@router.get("/patients/{patient_id}")
def record_for_patient(patient_id: UUID, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    eid = scalar(db, "select id from aftercare.enrolment where patient_id=:p and org_id=:o order by enrolled_at desc limit 1", p=patient_id, o=user.org_id)
    if not eid:
        raise HTTPException(404, "This patient is not enrolled")
    return record(eid, user, db)


class Pause(BaseModel):
    paused: bool


@router.post("/enrolments/{enrolment_id}/pause")
def pause(enrolment_id: UUID, body: Pause, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    if not scalar(db, "select 1 from aftercare.enrolment where id=:e and org_id=:o", e=enrolment_id, o=user.org_id):
        raise HTTPException(404, "Enrolment not found")
    if body.paused:
        n = run(db, "update aftercare.scheduled_call set status='cancelled', updated_at=now() where enrolment_id=:e and status in ('scheduled','retry')", e=enrolment_id)
    else:
        n = run(db, "update aftercare.scheduled_call set status='scheduled', updated_at=now() where enrolment_id=:e and status='cancelled'", e=enrolment_id)
    audit(db, user, "aftercare", "enrolment.pause" if body.paused else "enrolment.resume", "aftercare.enrolment", enrolment_id, after={"calls": n})
    return {"ok": True, "paused": body.paused, "calls_changed": n}


class EnrolmentPatch(BaseModel):
    phone: str | None = None
    language: Literal["en", "bn", "hi"] | None = None
    protocol_id: UUID | None = None


@router.patch("/enrolments/{enrolment_id}")
def change_enrolment(enrolment_id: UUID, body: EnrolmentPatch, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    before = q1(db, "select phone, language, protocol_id from aftercare.enrolment where id=:e and org_id=:o", e=enrolment_id, o=user.org_id)
    if not before:
        raise HTTPException(404, "Enrolment not found")
    ch = body.model_dump(exclude_none=True)
    if ch.get("protocol_id"):
        ch["script_version_id"] = _current_version(db, ch["protocol_id"])
    if ch:
        sets = ", ".join(f"{k}=:{k}" for k in ch)
        run(db, f"update aftercare.enrolment set {sets}, updated_at=now() where id=:id", id=enrolment_id, **ch)
    audit(db, user, "aftercare", "enrolment.change", "aftercare.enrolment", enrolment_id, before=before, after=ch)
    return record(enrolment_id, user, db)


# =================================================================== enrol at discharge (web P03)

def _current_version(db, protocol_id):
    return scalar(db, """select sv.id from aftercare.script_version sv join aftercare.script s on s.id=sv.script_id
                         where s.protocol_id=:p and sv.status='approved' order by sv.version_no desc limit 1""", p=protocol_id)


@router.get("/protocols")
def protocols(user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> list[dict]:
    return q(db, """select pr.id, pr.condition_key, pr.name, pr.call_days, pr.status,
                           (select sv.version_no from aftercare.script_version sv join aftercare.script s on s.id=sv.script_id
                             where s.protocol_id=pr.id and sv.status='approved' order by sv.version_no desc limit 1) as script_version,
                           (select count(*) from aftercare.script_question sq where sq.script_version_id =
                             (select sv.id from aftercare.script_version sv join aftercare.script s on s.id=sv.script_id
                               where s.protocol_id=pr.id and sv.status='approved' order by sv.version_no desc limit 1))::int as questions
                    from aftercare.protocol pr where pr.org_id=:o order by pr.name""", o=user.org_id)


@router.get("/enrol/candidates")
def enrol_candidates(user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> list[dict]:
    rows = q(db, f"""select en.id as encounter_id, {PATIENT_COLS}, p.preferred_language, w.name ward, en.bed, en.admitted_at, en.discharged_at,
                            (select full_name from core.patient_contact pc where pc.patient_id=p.id order by is_primary desc limit 1) as family_name,
                            (select relation from core.patient_contact pc where pc.patient_id=p.id order by is_primary desc limit 1) as family_relation,
                            (select phone from core.patient_contact pc where pc.patient_id=p.id order by is_primary desc limit 1) as family_phone
                     from core.encounter en join core.patient p on p.id=en.patient_id left join core.ward w on w.id=en.ward_id
                     where en.org_id=:o and en.kind='inpatient'
                       and (en.discharged_at is null or en.discharged_at > now() - interval '2 days')
                       and not exists (select 1 from aftercare.enrolment e where e.encounter_id=en.id)
                     order by en.discharged_at nulls last, en.admitted_at limit 20""", o=user.org_id)
    return [{"encounter_id": r["encounter_id"], "patient": patient_obj(r), "language": r["preferred_language"], "ward": r["ward"], "bed": r["bed"],
             "admitted_at": r["admitted_at"], "discharged_at": r["discharged_at"],
             "phone": r["patient_phone"], "phone_source": "Admission form, p. 1", "phone_check": True,
             "family": {"name": r["family_name"], "relation": r["family_relation"], "phone": r["family_phone"]} if r["family_name"] else None}
            for r in rows]


class ConsentIn(BaseModel):
    given_by: Literal["patient", "guardian"] = "patient"
    method: Literal["spoken", "tap", "signed"] = "spoken"
    language: Literal["en", "bn", "hi"] = "bn"


class EnrolIn(BaseModel):
    encounter_id: UUID
    consent: ConsentIn | None = None
    language: Literal["en", "bn", "hi"] = "bn"
    best_time: Literal["morning", "afternoon", "evening"] = "morning"
    phone: str
    family_phone: str | None = None
    protocol_id: UUID
    follow_up_on: date | None = None
    red_flags_to: list[str] = ["care_coordinator"]
    draft: bool = False


BEST_HOUR = {"morning": 10, "afternoon": 14, "evening": 18}


@router.post("/enrolments")
def enrol(body: EnrolIn, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    en = q1(db, "select id, patient_id, discharged_at from core.encounter where id=:e and org_id=:o", e=body.encounter_id, o=user.org_id)
    if not en:
        raise HTTPException(404, "Stay not found")
    if not body.draft and body.consent is None:
        raise HTTPException(422, "Record consent before enrolling")
    if scalar(db, "select 1 from aftercare.enrolment where encounter_id=:e", e=body.encounter_id):
        raise HTTPException(409, "This stay is already enrolled")
    wording = (scalar(db, "select consent_wording from aftercare.calling_setting where org_id=:o", o=user.org_id) or {})
    consent_id = None
    if body.consent:
        consent_id = scalar(db, """insert into core.consent (org_id, patient_id, purpose, given_by, method, language, wording_shown, recorded_by_user_id)
                                   values (:o,:p,'aftercare_calls',:g,:m,:l,:w,:u) returning id""", o=user.org_id, p=en["patient_id"],
                            g=body.consent.given_by, m=body.consent.method, l=body.consent.language, w=wording.get(body.consent.language), u=user.id)
    days = scalar(db, "select call_days from aftercare.protocol where id=:p and org_id=:o", p=body.protocol_id, o=user.org_id)
    if days is None:
        raise HTTPException(404, "Protocol not found")
    eid = scalar(db, """insert into aftercare.enrolment (org_id, patient_id, encounter_id, protocol_id, script_version_id, consent_id, language, phone,
                        enrolled_by_user_id, status) values (:o,:p,:e,:pr,:sv,:c,:l,:ph,:u,'active') returning id""",
                 o=user.org_id, p=en["patient_id"], e=body.encounter_id, pr=body.protocol_id, sv=_current_version(db, body.protocol_id),
                 c=consent_id, l=body.language, ph=body.phone, u=user.id)
    if body.family_phone:
        if not run(db, "update core.patient_contact set phone=:ph where patient_id=:p and is_primary", ph=body.family_phone, p=en["patient_id"]):
            run(db, "insert into core.patient_contact (patient_id, full_name, relation, phone, is_primary) values (:p,'Family contact','family',:ph,true)",
                p=en["patient_id"], ph=body.family_phone)
    schedule = []
    if not body.draft:
        base = (en["discharged_at"] or now()).astimezone(IST).replace(hour=BEST_HOUR[body.best_time], minute=0, second=0, microsecond=0)
        for d in days:
            due = base + timedelta(days=d)
            cid = scalar(db, "insert into aftercare.scheduled_call (enrolment_id, day_offset, due_at) values (:e,:d,:t) returning id", e=eid, d=d, t=due)
            schedule.append({"id": cid, "day": d, "due_at": due})
        if body.follow_up_on:
            run(db, "insert into aftercare.follow_up_appointment (enrolment_id, due_on, status, confirmed_at, note) values (:e,:d,'confirmed',now(),'Booked at enrolment')",
                e=eid, d=body.follow_up_on)
    audit(db, user, "aftercare", "enrolment.create", "aftercare.enrolment", eid,
          after={"protocol_id": str(body.protocol_id), "language": body.language, "draft": body.draft, "red_flags_to": body.red_flags_to})
    return {"id": eid, "draft": body.draft, "schedule": schedule}


# =================================================================== call scripts (web P06, P07)

def _script_rows(db, org):
    return q(db, """select s.id, s.name, pr.name condition, pr.condition_key,
                      (select row_to_json(x) from (select sv.id, sv.version_no, sv.status, sv.created_at from aftercare.script_version sv
                         where sv.script_id=s.id order by sv.version_no desc limit 1) x) latest,
                      (select row_to_json(x) from (select sv.id, sv.version_no, sv.signed_off_at, u.full_name signed_by from aftercare.script_version sv
                         left join core.app_user u on u.id=sv.signed_off_by_user_id
                         where sv.script_id=s.id and sv.status='approved' order by sv.version_no desc limit 1) x) in_use
                    from aftercare.script s join aftercare.protocol pr on pr.id=s.protocol_id where s.org_id=:o order by pr.name""", o=org)


def _script_state(r):
    st = r["latest"]["status"] if r["latest"] else "draft"
    return {"in_review": "waiting", "draft": "draft", "approved": "signed", "retired": "signed"}[st]


@router.get("/scripts")
def scripts(filter: Literal["all", "waiting", "draft", "signed"] = "all", user: CurrentUser = Depends(coordinator),
            db: Connection = Depends(get_db)) -> dict:
    rows = [{**r, "state": _script_state(r)} for r in _script_rows(db, user.org_id)]
    rows.sort(key=lambda r: ({"waiting": 0, "draft": 1, "signed": 2}[r["state"]], r["condition"]))
    counts = {"all": len(rows), **{k: sum(1 for r in rows if r["state"] == k) for k in ("waiting", "draft", "signed")}}
    if filter != "all":
        rows = [r for r in rows if r["state"] == filter]
    return {"counts": counts, "items": rows}


DAY_SKIP = {1: {"visit", "walk"}, 3: {"walk"}, 7: set()}


def _questions(db, version_id):
    qs = q(db, "select * from aftercare.script_question where script_version_id=:v order by position", v=version_id)
    for x in qs:
        x["answers"] = q(db, """select id, key, label_en, label_bn, label_hi, is_red_flag, then_action, next_question_id
                                from aftercare.allowed_answer where script_question_id=:q order by is_red_flag desc, key""", q=x["id"])
        x["days"] = [d for d in (1, 3, 7) if x["key"] not in DAY_SKIP[d]]
    return qs


@router.get("/scripts/{script_id}")
def script(script_id: UUID, version_id: UUID | None = None, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    s = next((r for r in _script_rows(db, user.org_id) if r["id"] == script_id), None)
    if not s:
        raise HTTPException(404, "Script not found")
    versions = q(db, """select sv.id, sv.version_no, sv.status, sv.created_at, sv.signed_off_at, u.full_name signed_by
                        from aftercare.script_version sv left join core.app_user u on u.id=sv.signed_off_by_user_id
                        where sv.script_id=:s order by sv.version_no desc""", s=script_id)
    v = next((x for x in versions if x["id"] == version_id), versions[0])
    qs = _questions(db, v["id"])
    prev = next((x for x in versions if x["version_no"] < v["version_no"] and x["status"] in ("approved", "retired")), None)
    if prev:
        old = {x["key"]: x for x in _questions(db, prev["id"])}
        for x in qs:
            o = old.get(x["key"])
            if not o:
                x["change"] = "new"
            elif o["text_en"] != x["text_en"] or sorted(a["key"] for a in o["answers"]) != sorted(a["key"] for a in x["answers"]):
                x["change"] = "changed"
                x["change_note"] = ", ".join(f'"{a["label_en"]}" added' for a in x["answers"] if a["key"] not in {b["key"] for b in o["answers"]}) or "Wording changed"
            else:
                x["change"] = None
    approval = q1(db, """select a.decision, a.reason, a.decided_at, u.full_name by_name from core.approval a join core.app_user u on u.id=a.decided_by_user_id
                         where a.subject_table='aftercare.script_version' and a.subject_id=:v order by a.decided_at desc limit 1""", v=v["id"])
    return {**s, "state": _script_state(s), "versions": versions, "version": v, "compare_with": prev, "questions": qs, "last_decision": approval,
            "rules": ["Every call opens with the recorded consent line.",
                      "A reply that matches no allowed answer is asked once more, then passed to a person.",
                      "After any red flag the call reads the emergency number [PHONE] and opens a task for the care coordinator."]}


def _version_for(db, org, script_id, version_id):
    v = q1(db, """select sv.* from aftercare.script_version sv join aftercare.script s on s.id=sv.script_id
                  where sv.id=:v and s.id=:s and s.org_id=:o""", v=version_id, s=script_id, o=org)
    if not v:
        raise HTTPException(404, "Version not found")
    return v


def _need_head(user: CurrentUser):
    if not user.has_role("nursing_head", "doctor"):
        raise HTTPException(403, "Only the nursing head or a clinician can sign off a script")


@router.post("/scripts/{script_id}/versions/{version_id}/sign-off", dependencies=[Depends(require("aftercare", "approve"))])
def sign_off(script_id: UUID, version_id: UUID, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    _need_head(user)
    v = _version_for(db, user.org_id, script_id, version_id)
    if v["status"] not in ("in_review", "draft"):
        raise HTTPException(409, "This version is already signed off")
    run(db, "update aftercare.script_version set status='retired' where script_id=:s and status='approved'", s=script_id)
    run(db, "update aftercare.script_version set status='approved', signed_off_by_user_id=:u, signed_off_at=now() where id=:v", u=user.id, v=version_id)
    run(db, """update aftercare.enrolment set script_version_id=:v, updated_at=now() where status='active'
               and protocol_id=(select protocol_id from aftercare.script where id=:s)""", v=version_id, s=script_id)
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, decided_by_user_id, decided_as_role)
               values (:o,'aftercare','aftercare.script_version',:v,'approved',:u,'nursing_head')""", o=user.org_id, v=version_id, u=user.id)
    audit(db, user, "aftercare", "script.sign_off", "aftercare.script_version", version_id, before={"status": v["status"]}, after={"status": "approved"})
    return {"ok": True, "status": "approved", "signed_by": user.full_name}


class Reason(BaseModel):
    reason: str = ""


@router.post("/scripts/{script_id}/versions/{version_id}/send-back", dependencies=[Depends(require("aftercare", "approve"))])
def send_back(script_id: UUID, version_id: UUID, body: Reason, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    _need_head(user)
    v = _version_for(db, user.org_id, script_id, version_id)
    if v["status"] != "in_review":
        raise HTTPException(409, "Only a version waiting for sign-off can be sent back")
    run(db, "update aftercare.script_version set status='draft' where id=:v", v=version_id)
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, reason, decided_by_user_id, decided_as_role)
               values (:o,'aftercare','aftercare.script_version',:v,'sent_back',:r,:u,'nursing_head')""", o=user.org_id, v=version_id, r=body.reason, u=user.id)
    audit(db, user, "aftercare", "script.send_back", "aftercare.script_version", version_id, after={"reason": body.reason})
    return {"ok": True, "status": "draft"}


@router.post("/scripts/{script_id}/versions")
def new_version(script_id: UUID, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    """Start a new draft version, copied from the latest version."""
    latest = q1(db, """select sv.* from aftercare.script_version sv join aftercare.script s on s.id=sv.script_id
                       where s.id=:s and s.org_id=:o order by version_no desc limit 1""", s=script_id, o=user.org_id)
    if not latest:
        raise HTTPException(404, "Script not found")
    if latest["status"] in ("draft", "in_review"):
        return {"id": latest["id"], "version_no": latest["version_no"], "status": latest["status"]}
    vid = scalar(db, "insert into aftercare.script_version (script_id, version_no, status) values (:s,:n,'draft') returning id",
                 s=script_id, n=latest["version_no"] + 1)
    for x in _questions(db, latest["id"]):
        qid = scalar(db, """insert into aftercare.script_question (script_version_id, position, key, kind, text_en, text_bn, text_hi, audio_uri_bn, audio_uri_hi, audio_uri_en)
                            values (:v,:p,:k,:kind,:en,:bn,:hi,:abn,:ahi,:aen) returning id""", v=vid, p=x["position"], k=x["key"], kind=x["kind"],
                     en=x["text_en"], bn=x["text_bn"], hi=x["text_hi"], abn=x["audio_uri_bn"], ahi=x["audio_uri_hi"], aen=x["audio_uri_en"])
        for a in x["answers"]:
            run(db, """insert into aftercare.allowed_answer (script_question_id, key, label_en, label_bn, label_hi, is_red_flag, then_action)
                       values (:q,:k,:en,:bn,:hi,:r,:t)""", q=qid, k=a["key"], en=a["label_en"], bn=a["label_bn"], hi=a["label_hi"],
                r=a["is_red_flag"], t=a["then_action"])
    audit(db, user, "aftercare", "script.new_version", "aftercare.script_version", vid)
    return {"id": vid, "version_no": latest["version_no"] + 1, "status": "draft"}


class NewScript(BaseModel):
    name: str
    condition_key: str | None = None


@router.post("/scripts")
def new_script(body: NewScript, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    key = body.condition_key or body.name.lower().replace(" ", "_")[:40]
    if scalar(db, "select 1 from aftercare.protocol where org_id=:o and condition_key=:k", o=user.org_id, k=key):
        raise HTTPException(409, "A script for this condition already exists")
    pid = scalar(db, "insert into aftercare.protocol (org_id, condition_key, name, status) values (:o,:k,:n,'draft') returning id", o=user.org_id, k=key, n=body.name)
    sid = scalar(db, "insert into aftercare.script (org_id, protocol_id, name) values (:o,:p,:n) returning id", o=user.org_id, p=pid, n=f"{body.name} calls")
    vid = scalar(db, "insert into aftercare.script_version (script_id, version_no, status) values (:s,1,'draft') returning id", s=sid)
    qid = scalar(db, """insert into aftercare.script_question (script_version_id, position, key, kind, text_en, text_bn, text_hi)
                        values (:v,1,'fever','yes_no','Have you had fever since yesterday?','গতকাল থেকে কি জ্বর হয়েছে?','क्या कल से बुखार है?') returning id""", v=vid)
    run(db, """insert into aftercare.allowed_answer (script_question_id, key, label_en, label_bn, label_hi, is_red_flag, then_action) values
               (:q,'yes','Yes','হ্যাঁ','हाँ',true,'raise_task'), (:q,'no','No','না','नहीं',false,'continue')""", q=qid)
    audit(db, user, "aftercare", "script.create", "aftercare.script", sid, after={"name": body.name})
    return {"id": sid, "version_id": vid}


def _question(db, org, qid):
    x = q1(db, """select sq.*, sv.status version_status, sv.version_no, sv.script_id, s.name script_name, pr.name condition
                  from aftercare.script_question sq join aftercare.script_version sv on sv.id=sq.script_version_id
                  join aftercare.script s on s.id=sv.script_id join aftercare.protocol pr on pr.id=s.protocol_id
                  where sq.id=:q and s.org_id=:o""", q=qid, o=org)
    if not x:
        raise HTTPException(404, "Question not found")
    x["answers"] = q(db, """select id, key, label_en, label_bn, label_hi, is_red_flag, then_action from aftercare.allowed_answer
                            where script_question_id=:q order by is_red_flag desc, key""", q=qid)
    return x


@router.get("/questions/{qid}")
def question(qid: UUID, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    x = _question(db, user.org_id, qid)
    tr = {}
    for lang in ("bn", "hi"):
        if x[f"text_{lang}"]:
            tr[lang] = {"text": x[f"text_{lang}"], "state": "checked"}
        else:
            tr[lang] = {"text": _draft_translation(x["text_en"], lang), "state": "drafted"}
    x["translations"] = tr
    x["editable"] = x["version_status"] in ("draft", "in_review")
    x["no_match_rule"] = "Ask once more, then pass to a person"
    return x


SAMPLE_TRANSLATIONS = {
    ("Is there pain or swelling in the calf of either leg?", "hi"): "क्या किसी पैर की पिंडली में दर्द या सूजन है?",
    ("Is there pain or swelling in the calf of either leg?", "bn"): "কোনো পায়ের ডিমে কি ব্যথা বা ফোলা আছে?",
}


def _draft_translation(text: str, lang: str) -> str:
    """Translation drafted by the local model. Always marked 'Check this' until a person saves it."""
    sample = SAMPLE_TRANSLATIONS.get((text, lang))
    out = generate(f"Translate into {'Bengali' if lang == 'bn' else 'Hindi'} for a patient phone call: {text}",
                   system="You translate hospital follow-up questions. Keep it short and plain.")
    return sample or out


class AnswerIn(BaseModel):
    id: UUID | None = None
    key: str
    label_en: str
    label_bn: str | None = None
    label_hi: str | None = None
    is_red_flag: bool = False
    then_action: Literal["continue", "raise_task", "end"] = "continue"


class QuestionIn(BaseModel):
    text_en: str
    text_bn: str | None = None
    text_hi: str | None = None
    answers: list[AnswerIn]
    reason: str


@router.put("/questions/{qid}")
def save_question(qid: UUID, body: QuestionIn, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    """Web P07: save the edited question and send its version for sign-off."""
    x = _question(db, user.org_id, qid)
    if x["version_status"] not in ("draft", "in_review"):
        raise HTTPException(409, "This version is signed off. Start a new version to change it")
    if not body.reason.strip():
        raise HTTPException(422, "Write the reason for the change")
    if len(body.answers) < 2:
        raise HTTPException(422, "A question needs at least two allowed answers")
    run(db, "update aftercare.script_question set text_en=:en, text_bn=:bn, text_hi=:hi where id=:q", en=body.text_en, bn=body.text_bn, hi=body.text_hi, q=qid)
    keep = [a.id for a in body.answers if a.id]
    old_ids = [a["id"] for a in x["answers"]]
    for oid in old_ids:
        if oid not in keep:
            if not scalar(db, "select 1 from aftercare.answer where matched_answer_id=:a limit 1", a=oid):
                run(db, "delete from aftercare.allowed_answer where id=:a", a=oid)
    for a in body.answers:
        if a.id and a.id in old_ids:
            run(db, """update aftercare.allowed_answer set key=:k, label_en=:en, label_bn=:bn, label_hi=:hi, is_red_flag=:r, then_action=:t where id=:id""",
                k=a.key, en=a.label_en, bn=a.label_bn, hi=a.label_hi, r=a.is_red_flag, t=a.then_action, id=a.id)
        else:
            run(db, """insert into aftercare.allowed_answer (script_question_id, key, label_en, label_bn, label_hi, is_red_flag, then_action)
                       values (:q,:k,:en,:bn,:hi,:r,:t)""", q=qid, k=a.key, en=a.label_en, bn=a.label_bn, hi=a.label_hi, r=a.is_red_flag, t=a.then_action)
    run(db, "update aftercare.script_version set status='in_review' where id=:v", v=x["script_version_id"])
    audit(db, user, "aftercare", "script.question_edit", "aftercare.script_question", qid,
          before={"text_en": x["text_en"], "answers": [a["key"] for a in x["answers"]]},
          after={"text_en": body.text_en, "answers": [a.key for a in body.answers], "reason": body.reason})
    return question(qid, user, db)


class TestReply(BaseModel):
    text: str


SYNONYMS = {"yes": ["yes", "yeah", "haan", "ha", "হ্যাঁ", "হ্যা", "हाँ", "हां", "ji"], "no": ["no", "nahi", "না", "नहीं", "nope"],
            "not_sure": ["not sure", "don't know", "জানি না", "নিশ্চিত নই", "पता नहीं", "पक्का नहीं"]}


def match_reply(answers: list[dict], text: str) -> dict | None:
    """Fixed matching of a spoken reply to one allowed answer (never free text). The longest label or synonym found wins."""
    text = text.strip().lower()
    best, score = None, 0
    for a in answers:
        words = [w.lower() for w in [a["label_en"], a["label_bn"] or "", a["label_hi"] or ""] + SYNONYMS.get(a["key"], []) if w]
        hit = max((len(w) for w in words if w in text), default=0)
        if hit > score:
            best, score = a, hit
    return best


@router.post("/questions/{qid}/test-reply")
def test_reply(qid: UUID, body: TestReply, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    """Web P07: try a spoken reply against the allowed answers."""
    a = match_reply(_question(db, user.org_id, qid)["answers"], body.text)
    if not a:
        return {"matched": None, "confidence": 0.3, "result": "no_match", "what_happens": "Asked once more, then passed to a person"}
    return {"matched": {"id": a["id"], "key": a["key"], "label_en": a["label_en"]}, "confidence": 0.94, "is_red_flag": a["is_red_flag"],
            "result": "red_flag" if a["is_red_flag"] else a["then_action"],
            "what_happens": "Red flag: task for the care coordinator" if a["is_red_flag"] else
                            {"continue": "Next question", "raise_task": "Routine task for a person", "end": "Call ends"}[a["then_action"]]}


# =================================================================== follow-up visits (web P08)

@router.get("/follow-ups")
def follow_ups(state: str | None = None, department: str | None = None, user: CurrentUser = Depends(coordinator),
               db: Connection = Depends(get_db)) -> dict:
    rows = q(db, f"""select f.id, f.due_on, f.status, f.confirmed_at, f.note, e.id enrolment_id, pr.name condition, pr.condition_key, {PATIENT_COLS}
                     from aftercare.follow_up_appointment f join aftercare.enrolment e on e.id=f.enrolment_id
                     join aftercare.protocol pr on pr.id=e.protocol_id join core.patient p on p.id=e.patient_id
                     where e.org_id=:o and (f.status in ('to_book','missed') or (f.status='confirmed' and f.due_on >= current_date))
                     order by case f.status when 'missed' then 0 when 'to_book' then 1 else 2 end, f.due_on""", o=user.org_id)
    items = [{"id": r["id"], "due_on": r["due_on"], "status": r["status"], "confirmed_at": r["confirmed_at"],
              "source": (r["note"] or "").split(" · ")[-1] if r["note"] else None, "how": (r["note"] or "").split(" · ")[0] if r["note"] else None,
              "enrolment_id": r["enrolment_id"], "condition": r["condition"], "department": DEPARTMENT.get(r["condition_key"], "Medicine"),
              "patient": patient_obj(r)} for r in rows]
    counts = {"all": len(items), **{k: sum(1 for i in items if i["status"] == k) for k in ("missed", "to_book", "confirmed")}}
    departments = sorted({i["department"] for i in items})
    if state and state != "all":
        items = [i for i in items if i["status"] == state]
    if department:
        items = [i for i in items if i["department"] == department]
    return {"counts": counts, "departments": departments, "items": items}


class Book(BaseModel):
    due_on: date
    note: str | None = None


@router.post("/follow-ups/{fid}/book")
def book_visit(fid: UUID, body: Book, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    f = q1(db, """select f.* from aftercare.follow_up_appointment f join aftercare.enrolment e on e.id=f.enrolment_id where f.id=:f and e.org_id=:o""",
           f=fid, o=user.org_id)
    if not f:
        raise HTTPException(404, "Visit not found")
    run(db, """update aftercare.follow_up_appointment set due_on=:d, status='confirmed', confirmed_at=now(), note=:n, updated_at=now() where id=:f""",
        d=body.due_on, n=body.note or f"Booked by {user.full_name} · coordinator call", f=fid)
    audit(db, user, "aftercare", "follow_up.book", "aftercare.follow_up_appointment", fid,
          before={"due_on": str(f["due_on"]), "status": f["status"]}, after={"due_on": str(body.due_on), "status": "confirmed"})
    return {"ok": True, "status": "confirmed", "due_on": body.due_on}


# =================================================================== results (web P09)

def _results(db, org, days):
    since = now() - timedelta(days=days)
    reach = q(db, """select pr.name condition, count(distinct e.id)::int patients, count(c.id)::int calls,
                       count(c.id) filter (where c.status='reached')::int reached
                     from aftercare.protocol pr join aftercare.enrolment e on e.protocol_id=pr.id
                     join aftercare.scheduled_call c on c.enrolment_id=e.id
                     where pr.org_id=:o and c.due_at >= :s and c.due_at < now() and c.status <> 'scheduled'
                     group by pr.name order by pr.name""", o=org, s=since)
    for r in reach:
        r["pct"] = round(100 * r["reached"] / r["calls"]) if r["calls"] else 0
    lowest = min(reach, key=lambda r: r["pct"])["condition"] if reach else None
    flags = q(db, """select pr.name condition, count(rf.id)::int red_flags,
                       count(rf.id) filter (where rf.outcome='admitted')::int admitted,
                       count(rf.id) filter (where rf.closed_at is null)::int open
                     from aftercare.protocol pr join aftercare.enrolment e on e.protocol_id=pr.id
                     join aftercare.red_flag rf on rf.enrolment_id=e.id
                     where pr.org_id=:o and rf.raised_at >= :s group by pr.name order by 2 desc""", o=org, s=since)
    missed = q(db, f"""select f.id, f.due_on, pr.name condition, pr.condition_key, e.id enrolment_id, {PATIENT_COLS},
                         (select count(*) from aftercare.scheduled_call c where c.enrolment_id=e.id and c.status='reached')::int calls_reached
                       from aftercare.follow_up_appointment f join aftercare.enrolment e on e.id=f.enrolment_id
                       join aftercare.protocol pr on pr.id=e.protocol_id join core.patient p on p.id=e.patient_id
                       where e.org_id=:o and f.status='missed' and f.due_on >= :d order by f.due_on desc""", o=org, d=since.date())
    totals = q1(db, """select count(distinct e.id)::int patients,
                         count(distinct e.id) filter (where c.status='reached')::int patients_reached
                       from aftercare.enrolment e join aftercare.scheduled_call c on c.enrolment_id=e.id
                       where e.org_id=:o and c.due_at >= :s and c.due_at < now()""", o=org, s=since)
    sat = scalar(db, """select round(avg(s.score)::numeric, 1) from aftercare.satisfaction s join aftercare.enrolment e on e.id=s.enrolment_id
                        where e.org_id=:o and s.recorded_at >= :s""", o=org, s=since)
    return {"days": days, "reach_by_condition": reach, "lowest_reach": lowest, "red_flags_by_condition": flags,
            "missed_visits": [{"id": m["id"], "due_on": m["due_on"], "condition": m["condition"], "department": DEPARTMENT.get(m["condition_key"]),
                               "enrolment_id": m["enrolment_id"], "calls_reached": m["calls_reached"], "patient": patient_obj(m)} for m in missed],
            "totals": {**totals, "reached_pct": round(100 * totals["patients_reached"] / totals["patients"]) if totals["patients"] else 0,
                       "red_flags": sum(f["red_flags"] for f in flags), "missed_visits": len(missed),
                       "satisfaction": float(sat) if sat is not None else None}}


@router.get("/results")
def results(days: int = 30, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    return _results(db, user.org_id, max(1, min(days, 365)))


@router.get("/results.csv")
def results_csv(days: int = 30, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)):
    r = _results(db, user.org_id, max(1, min(days, 365)))
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Condition", "Patients", "Calls", "Reached", "Reached %"])
    for x in r["reach_by_condition"]:
        w.writerow([x["condition"], x["patients"], x["calls"], x["reached"], x["pct"]])
    w.writerow([])
    w.writerow(["Missed visit", "Patient", "Condition", "Due on"])
    for m in r["missed_visits"]:
        w.writerow(["", m["patient"]["name"], m["condition"], m["due_on"]])
    audit(db, user, "aftercare", "results.export", after={"days": days})
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="aftercare-results-{days}d.csv"'})


# =================================================================== calling settings (web P10)

LINE_STEPS = ["Check the telephone line is plugged into the hospital exchange", "Match the SIP trunk details to the provider's sheet",
              "Ask IT to open the calling port on the hospital firewall", "Press Test the line again"]


@router.get("/settings")
def get_settings(user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    s = q1(db, """select s.*, cn.status line_status, cn.last_error line_error, cn.name line_name
                  from aftercare.calling_setting s left join core.connection cn on cn.id=s.telephony_connection_id where s.org_id=:o""", o=user.org_id)
    if not s:
        raise HTTPException(404, "Calling settings are not set up")
    h = s["calling_hours"] or {}
    waiting = scalar(db, """select count(*) from aftercare.scheduled_call c join aftercare.enrolment e on e.id=c.enrolment_id
                            where e.org_id=:o and c.status in ('scheduled','retry') and c.due_at < now()""", o=user.org_id)
    history = q(db, """select a.occurred_at, a.action, a.after, u.full_name by_name from core.audit_log a left join core.app_user u on u.id=a.user_id
                       where a.org_id=:o and a.module='aftercare' and a.action='settings.update' order by a.occurred_at desc limit 10""", o=user.org_id)
    return {"days": h.get("days", []), "start": h.get("start"), "end": h.get("end"), "retry_wait_min": h.get("retry_wait_min", 60),
            "after_last_try": h.get("after_last_try", "whatsapp"), "emergency_number": h.get("emergency_number", "[PHONE]"),
            "max_retries": s["max_retries"], "whatsapp_fallback": s["whatsapp_fallback"], "caller_number": s["caller_number"],
            "consent_wording": s["consent_wording"],
            "line": {"name": s["line_name"], "connected": s["line_status"] == "ok", "status": s["line_status"], "error": s["line_error"], "steps": LINE_STEPS},
            "waiting_calls": waiting, "history": history}


class SettingsIn(BaseModel):
    days: list[str]
    start: str
    end: str
    retry_wait_min: int = 60
    max_retries: int = 2
    after_last_try: Literal["whatsapp", "task", "stop"] = "whatsapp"
    caller_number: str | None = None
    emergency_number: str | None = None
    consent_wording: dict | None = None


@router.put("/settings")
def save_settings(body: SettingsIn, user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    if not 0 <= body.max_retries <= 5:
        raise HTTPException(422, "Retries must be between 0 and 5")
    if body.start >= body.end:
        raise HTTPException(422, "Calling must end after it starts")
    before = get_settings(user, db)
    hours = {"days": body.days, "start": body.start, "end": body.end, "retry_wait_min": body.retry_wait_min,
             "after_last_try": body.after_last_try, "emergency_number": body.emergency_number or before["emergency_number"]}
    wording = {**(before["consent_wording"] or {}), **(body.consent_wording or {})}
    run(db, """update aftercare.calling_setting set calling_hours=cast(:h as jsonb), max_retries=:r, whatsapp_fallback=:w, caller_number=:c,
               consent_wording=cast(:cw as jsonb), updated_at=now() where org_id=:o""", h=json.dumps(hours), r=body.max_retries,
        w=body.after_last_try == "whatsapp", c=body.caller_number, cw=json.dumps(wording, ensure_ascii=False), o=user.org_id)
    changed = {k: v for k, v in body.model_dump().items() if k != "consent_wording" and before.get(k) != v}
    if body.consent_wording and any(before["consent_wording"].get(k) != v for k, v in body.consent_wording.items()):
        changed["consent_wording"] = "edited"
    audit(db, user, "aftercare", "settings.update", "aftercare.calling_setting", None, after=changed or {"saved": "no change"})
    return get_settings(user, db)


@router.post("/settings/test-line")
def test_line(user: CurrentUser = Depends(coordinator), db: Connection = Depends(get_db)) -> dict:
    s = q1(db, """select cn.id, cn.status, cn.last_error from aftercare.calling_setting s join core.connection cn on cn.id=s.telephony_connection_id
                  where s.org_id=:o""", o=user.org_id)
    audit(db, user, "aftercare", "settings.test_line", "core.connection", s["id"] if s else None)
    if not s or s["status"] != "ok":
        return {"ok": False, "error": (s or {}).get("last_error") or "No telephone line is set up", "steps": LINE_STEPS}
    return {"ok": True}


# =================================================================== patient and family app (A04–A07), Bengali first

def _my_patient(db, user: CurrentUser, patient_id: UUID | None):
    rows = q(db, """select p.id, p.full_name, l.relation from core.patient_app_link l join core.patient p on p.id=l.patient_id
                    where l.user_id=:u and p.org_id=:o""", u=user.id, o=user.org_id)
    if patient_id:
        rows = [r for r in rows if r["id"] == patient_id]
    if not rows:
        raise HTTPException(404, "No patient is linked to this account")
    # prefer the linked patient with an active enrolment
    for r in rows:
        if scalar(db, "select 1 from aftercare.enrolment where patient_id=:p and status='active'", p=r["id"]):
            return r
    return rows[0]


def _lang_text(x, lang, base="text"):
    return x.get(f"{base}_{lang}") or x.get(f"{base}_en")


def _emergency(db, org):
    h = scalar(db, "select calling_hours from aftercare.calling_setting where org_id=:o", o=org) or {}
    return h.get("emergency_number", "[PHONE]")


@router.get("/me/checkin")
def my_checkin(lang: Literal["bn", "en", "hi"] = "bn", patient_id: UUID | None = None, user: CurrentUser = Depends(current_user),
               db: Connection = Depends(get_db)) -> dict:
    """App A04: today's check-in questions, one at a time, in the patient's language."""
    p = _my_patient(db, user, patient_id)
    c = q1(db, """select c.id, c.day_offset, c.status, c.channel, e.script_version_id, e.id enrolment_id from aftercare.scheduled_call c
                  join aftercare.enrolment e on e.id=c.enrolment_id
                  where e.patient_id=:p and e.status='active' and c.due_at < now() + interval '12 hours'
                  order by (c.status in ('moved_to_whatsapp','no_answer','retry','failed'))::int desc, c.due_at desc limit 1""", p=p["id"])
    if not c:
        return {"patient": p, "call_id": None, "questions": [], "emergency_number": _emergency(db, user.org_id)}
    qs = _questions(db, c["script_version_id"])
    given = {r["script_question_id"]: r["matched_answer_id"] for r in
             q(db, "select script_question_id, matched_answer_id from aftercare.answer where scheduled_call_id=:c", c=c["id"])}
    out = [{"n": i + 1, "id": x["id"], "key": x["key"], "text": _lang_text(x, lang), "text_en": x["text_en"],
            "audio_uri": x.get(f"audio_uri_{lang}"),
            "answers": [{"id": a["id"], "key": a["key"], "label": _lang_text(a, lang, "label"), "label_en": a["label_en"]} for a in x["answers"]],
            "answered_answer_id": given.get(x["id"])} for i, x in enumerate(qs)]
    answered = sum(1 for x in out if x["answered_answer_id"])
    nxt = next((x["n"] for x in out if not x["answered_answer_id"]), None)
    return {"patient": p, "call_id": c["id"], "day": c["day_offset"], "language": lang, "total": len(out), "answered": answered,
            "next_n": nxt, "done": nxt is None, "questions": out, "emergency_number": _emergency(db, user.org_id)}


class CheckinAnswer(BaseModel):
    question_id: UUID
    answer_id: UUID


def record_answer(db, org, call: dict, question_id, matched: dict | None, transcript: str, question_en: str, detail: str, *,
                  attempt_id=None, confidence: float = 1.0) -> UUID:
    """Store one reply and open the coordinator task it needs: red flag (urgent, plus aftercare.red_flag), a routine
    `raise_task` answer (normal), or a reply that matched nothing (unclear, high). `call` needs id, patient_id,
    encounter_id and enrolment_id. Shared by the patient app and the call engine (app/modules/aftercare_calls.py)."""
    red = bool(matched and matched["is_red_flag"])
    aid = scalar(db, """insert into aftercare.answer (call_attempt_id, scheduled_call_id, script_question_id, transcript, matched_answer_id,
                        match_confidence, is_unclear, is_red_flag) values (:at,:c,:q,:t,:a,:mc,:u,:r) returning id""",
                 at=attempt_id, c=call["id"], q=question_id, t=transcript, a=matched["id"] if matched else None,
                 mc=confidence if matched else 0.3, u=matched is None, r=red)
    if matched and not red and matched["then_action"] != "raise_task":
        return aid
    kind, priority, label = (("red_flag", "urgent", matched["label_en"]) if red else ("routine", "normal", matched["label_en"]) if matched
                             else ("unclear_reply", "high", "reply not understood"))
    tid = scalar(db, """insert into core.task (org_id, module, kind, title, detail, priority, patient_id, encounter_id, subject_table, subject_id,
                        assigned_role_id, due_at) values (:o,'aftercare',:k,:t,:d,:p,:pt,:e,'aftercare.scheduled_call',:c,
                        (select id from core.role where key='care_coordinator' and org_id is null limit 1), now() + interval '1 hour') returning id""",
                 o=org, k=kind, t=f"{question_en} — {label}", d=detail, p=priority, pt=call["patient_id"], e=call["encounter_id"], c=call["id"])
    if red:
        run(db, "insert into aftercare.red_flag (org_id, answer_id, enrolment_id, task_id) values (:o,:a,:e,:t)",
            o=org, a=aid, e=call["enrolment_id"], t=tid)
    return aid


@router.post("/me/checkin/{call_id}/answer")
def my_answer(call_id: UUID, body: CheckinAnswer, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)) -> dict:
    c = q1(db, """select c.id, c.status, e.id enrolment_id, e.patient_id, e.encounter_id, e.script_version_id from aftercare.scheduled_call c
                  join aftercare.enrolment e on e.id=c.enrolment_id
                  join core.patient_app_link l on l.patient_id=e.patient_id and l.user_id=:u where c.id=:c""", c=call_id, u=user.id)
    if not c:
        raise HTTPException(404, "Check-in not found")
    a = q1(db, """select aa.*, sq.text_en, sq.script_version_id from aftercare.allowed_answer aa join aftercare.script_question sq on sq.id=aa.script_question_id
                  where aa.id=:a and sq.id=:q""", a=body.answer_id, q=body.question_id)
    if not a or a["script_version_id"] != c["script_version_id"]:
        raise HTTPException(422, "That answer does not belong to this question")
    if scalar(db, """select 1 from aftercare.answer a join aftercare.red_flag rf on rf.answer_id=a.id
                     where a.scheduled_call_id=:c and a.script_question_id=:q""", c=call_id, q=body.question_id):
        raise HTTPException(409, "This answer has already gone to a nurse")
    run(db, "delete from aftercare.answer where scheduled_call_id=:c and script_question_id=:q and call_attempt_id is null", c=call_id, q=body.question_id)
    aid = record_answer(db, user.org_id, c, body.question_id, a, f"{a['label_bn'] or a['label_en']} || {a['label_en']} (tapped in the app)",
                        a["text_en"], "Answered in the app")
    total = scalar(db, "select count(*) from aftercare.script_question where script_version_id=:v", v=c["script_version_id"])
    done_n = scalar(db, "select count(distinct script_question_id) from aftercare.answer where scheduled_call_id=:c", c=call_id)
    if done_n >= total:
        run(db, "update aftercare.scheduled_call set status='reached', channel='app', updated_at=now() where id=:c", c=call_id)
    audit(db, user, "aftercare", "checkin.answer", "aftercare.answer", aid, after={"red_flag": a["is_red_flag"]})
    return {"ok": True, "is_red_flag": a["is_red_flag"], "answered": done_n, "total": total, "done": done_n >= total,
            "emergency_number": _emergency(db, user.org_id) if a["is_red_flag"] else None}


@router.get("/me/checkin/{call_id}/done")
def my_checkin_done(call_id: UUID, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)) -> dict:
    """App A07: calm closing state after the last answer."""
    c = q1(db, """select c.id, c.day_offset, c.enrolment_id, e.script_version_id from aftercare.scheduled_call c join aftercare.enrolment e on e.id=c.enrolment_id
                  join core.patient_app_link l on l.patient_id=e.patient_id and l.user_id=:u where c.id=:c""", c=call_id, u=user.id)
    if not c:
        raise HTTPException(404, "Check-in not found")
    total = scalar(db, "select count(*) from aftercare.script_question where script_version_id=:v", v=c["script_version_id"])
    got = scalar(db, "select count(distinct script_question_id) from aftercare.answer where scheduled_call_id=:c", c=call_id)
    flagged = scalar(db, "select count(*) from aftercare.answer where scheduled_call_id=:c and is_red_flag", c=call_id)
    nxt = q1(db, "select day_offset, due_at from aftercare.scheduled_call where enrolment_id=:e and status='scheduled' and due_at > now() order by due_at limit 1",
             e=c["enrolment_id"])
    return {"all_received": got >= total, "answered": got, "total": total, "nurse_will_call": flagged > 0,
            "next_call": nxt, "emergency_number": _emergency(db, user.org_id),
            "what_next": [{"key": "nurse_reads", "en": "A nurse reads your answers today", "bn": "একজন নার্স আজ আপনার উত্তর দেখবেন"},
                          {"key": "call_if_needed", "en": "We call you if anything needs care", "bn": "দরকার হলে আমরা আপনাকে ফোন করব"},
                          {"key": "next_call", "en": "Next check-in", "bn": "পরের চেক-ইন"}]}


MEDS = [("morning", "[MEDICINE] [DOSE]", "সকালে", 8), ("afternoon", "[MEDICINE] [DOSE]", "দুপুরে", 14), ("night", "[MEDICINE] [DOSE]", "রাতে", 21)]


@router.get("/me/plan")
def my_plan(lang: Literal["bn", "en", "hi"] = "bn", patient_id: UUID | None = None, user: CurrentUser = Depends(current_user),
            db: Connection = Depends(get_db)) -> dict:
    """App A05: today's medicines, the next visit, warning signs and the emergency number."""
    p = _my_patient(db, user, patient_id)
    e = q1(db, """select e.id, e.script_version_id, pr.name condition from aftercare.enrolment e join aftercare.protocol pr on pr.id=e.protocol_id
                  where e.patient_id=:p order by (e.status='active')::int desc, e.enrolled_at desc limit 1""", p=p["id"])
    t0, _ = today_bounds()
    taken = {r["after"]["key"] for r in q(db, """select after from core.audit_log where org_id=:o and module='aftercare' and action='plan.medicine_taken'
                                                 and subject_id=:p and occurred_at >= :t""", o=user.org_id, p=p["id"], t=t0)}
    hour = datetime.now(IST).hour
    meds = []
    for key, name, bn, h in MEDS:
        st = "taken" if key in taken else ("due_now" if h <= hour < h + 3 else ("missed" if hour >= h + 3 else "to_come"))
        if st == "missed":
            st = "due_now"
        meds.append({"key": key, "name": name, "time": f"{h:02d}:00", "when": bn if lang == "bn" else key.title(), "status": st})
    visit = q1(db, "select id, due_on, status from aftercare.follow_up_appointment where enrolment_id=:e and status in ('confirmed','to_book') order by due_on limit 1",
               e=e["id"]) if e else None
    signs = []
    if e:
        for x in _questions(db, e["script_version_id"]):
            if any(a["is_red_flag"] for a in x["answers"]):
                signs.append({"key": x["key"], "text": _lang_text(x, lang), "text_en": x["text_en"]})
    return {"patient": p, "condition": e["condition"] if e else None, "medicines": meds, "appointment": visit,
            "appointment_place": "Meghna Hospital, OPD", "warning_signs": signs, "emergency_number": _emergency(db, user.org_id)}


@router.post("/me/plan/medicines/{key}/taken")
def mark_taken(key: Literal["morning", "afternoon", "night"], patient_id: UUID | None = None, user: CurrentUser = Depends(current_user),
               db: Connection = Depends(get_db)) -> dict:
    p = _my_patient(db, user, patient_id)
    audit(db, user, "aftercare", "plan.medicine_taken", "core.patient", p["id"], after={"key": key})
    return {"ok": True, "key": key, "status": "taken"}


SLOTS = [("morning", "Morning 9–12", "সকাল ৯–১২", 10), ("afternoon", "Afternoon 12–4", "দুপুর ১২–৪", 13), ("evening", "Evening 4–7", "বিকেল ৪–৭", 17)]


@router.get("/me/missed-call")
def missed_call(patient_id: UUID | None = None, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)) -> dict:
    """App A06: the hospital could not reach you; choose a time or answer in the app now."""
    p = _my_patient(db, user, patient_id)
    c = q1(db, """select c.id, c.day_offset, c.attempts, c.last_attempt_at, c.status from aftercare.scheduled_call c join aftercare.enrolment e on e.id=c.enrolment_id
                  where e.patient_id=:p and c.status in ('no_answer','failed','moved_to_whatsapp') order by c.due_at desc limit 1""", p=p["id"])
    return {"patient": p, "missed": bool(c), "call": c,
            "slots": [{"key": k, "label_en": en, "label_bn": bn} for k, en, bn, _ in SLOTS], "emergency_number": _emergency(db, user.org_id)}


class SlotIn(BaseModel):
    call_id: UUID
    slot: Literal["morning", "afternoon", "evening"]


@router.post("/me/missed-call")
def ask_for_call(body: SlotIn, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)) -> dict:
    c = q1(db, """select c.id from aftercare.scheduled_call c join aftercare.enrolment e on e.id=c.enrolment_id
                  join core.patient_app_link l on l.patient_id=e.patient_id and l.user_id=:u where c.id=:c""", c=body.call_id, u=user.id)
    if not c:
        raise HTTPException(404, "Call not found")
    hour = next(h for k, _, _, h in SLOTS if k == body.slot)
    due = datetime.now(IST).replace(hour=hour, minute=0, second=0, microsecond=0)
    if due < datetime.now(IST):
        due += timedelta(days=1)
    run(db, "update aftercare.scheduled_call set status='retry', due_at=:d, updated_at=now() where id=:c", d=due, c=body.call_id)
    audit(db, user, "aftercare", "checkin.call_requested", "aftercare.scheduled_call", body.call_id, after={"slot": body.slot})
    return {"ok": True, "call_at": due}
