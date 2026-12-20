"""Physio: patients and tasks, progress toward the target angle, prescribing, the exercise library and set-up,
session detail, clinic results and settings. Plus the patient's phone endpoints under /physio/me (Bengali first).

Only numbers reach the server; video never leaves the phone.
"""
import uuid
from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.engine import Connection

from ..audit import audit
from ..auth import CurrentUser, current_user, module_access, require, staff_only
from ..common import add_task, age, close_tasks, now, or_404, record_approval, week_start
from ..db import get_db, q, q1, run, scalar
from .physio_figures import gif_url

router = APIRouter(prefix="/physio", tags=["Physio"], dependencies=[Depends(module_access("physio"))])
MODULE = "physio"
HIGH_PAIN = 7  # sample internal value behind the [LIMIT] shown to staff



def _programme_for_patient(db, org, pid):
    return q1(db, """select p.*, u.full_name prescribed_by from physio.programme p join core.app_user u on u.id=p.prescribed_by_user_id
                     where p.org_id=:o and p.patient_id=:p order by (p.status='active') desc, p.created_at desc limit 1""", o=org, p=pid)


def _programme_exercises(db, prog_id):
    return q(db, """select pe.id programme_exercise_id, pe.position, pe.sets, pe.repetitions, pe.hold_seconds, pe.target_angle, pe.side, pe.days_of_week,
                           e.id exercise_id, e.key, e.name, e.name_bn, e.drawing_key, e.body_region, e.joints_measured,
                           s.angle_min, s.angle_max, s.camera_position
                    from physio.programme_exercise pe join physio.exercise e on e.id=pe.exercise_id
                    left join physio.exercise_setting s on s.exercise_id=e.id
                    where pe.programme_id=:p order by pe.position""", p=prog_id)


def _session_angles(db, prog_id, exercise_id=None):
    """Best angle per session for one exercise (defaults to the first in the programme)."""
    return q(db, """select s.id session_id, s.started_at, s.status, s.pain_score, s.difficulty, max(r.peak_angle) best_angle,
                           count(r.id) filter (where r.within_limits) reps_ok, count(r.id) reps
                    from physio.session s
                    left join physio.session_set ss on ss.session_id=s.id
                    left join physio.programme_exercise pe on pe.id=ss.programme_exercise_id
                    left join physio.repetition r on r.session_set_id=ss.id
                    where s.programme_id=:p and (cast(:e as uuid) is null or pe.exercise_id=:e)
                    group by s.id order by s.started_at""", p=prog_id, e=exercise_id)


# ============================================================================ P01 Patients

@router.get("/overview")
def overview(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    org = str(user.org_id)
    progs = q(db, """select pr.id programme_id, pr.status programme_status, pr.condition, pr.starts_on, p.id patient_id, p.full_name name, p.phone, p.mrn,
                            p.date_of_birth from physio.programme pr join core.patient p on p.id=pr.patient_id where pr.org_id=:o order by p.full_name""", o=org)
    ids = [pr["programme_id"] for pr in progs]
    wk = week_start(date.today())
    # The first exercise of each programme, sessions this week and best angle per session (for that exercise): three statements for all rows.
    firsts = {r["programme_id"]: r for r in q(db, """select distinct on (pe.programme_id) pe.programme_id, pe.days_of_week, pe.target_angle,
                                                            e.id exercise_id, e.name from physio.programme_exercise pe join physio.exercise e on e.id=pe.exercise_id
                                                     where pe.programme_id = any(:ids) order by pe.programme_id, pe.position""", ids=ids)}
    done_by = {r["programme_id"]: r["n"] for r in q(db, """select programme_id, count(*) n from physio.session
                                                           where programme_id = any(:ids) and started_at >= :w group by 1""", ids=ids, w=wk)}
    angles_by: dict = {}
    for a in q(db, """with f as (select distinct on (programme_id) programme_id, exercise_id from physio.programme_exercise
                                 where programme_id = any(:ids) order by programme_id, position)
                      select s.programme_id, s.started_at, s.pain_score, max(r.peak_angle) best_angle
                      from physio.session s left join f on f.programme_id=s.programme_id
                      left join physio.session_set ss on ss.session_id=s.id
                      left join physio.programme_exercise pe on pe.id=ss.programme_exercise_id
                      left join physio.repetition r on r.session_set_id=ss.id
                      where s.programme_id = any(:ids) and (f.exercise_id is null or pe.exercise_id=f.exercise_id)
                      group by s.id order by s.started_at""", ids=ids):
        angles_by.setdefault(a["programme_id"], []).append(a)
    tasks = _tasks(db, org, "open")
    task_by_patient = {}
    for t in tasks:
        task_by_patient.setdefault(t["patient_id"], t)
    patients = []
    for pr in progs:
        first = firsts.get(pr["programme_id"])
        planned_days = set(first["days_of_week"] or []) if first else set()
        planned = sum(1 for i in range(7) if (wk + timedelta(days=i)).isoweekday() in planned_days)
        angles = angles_by.get(pr["programme_id"], [])
        trend = [float(a["best_angle"]) for a in angles if a["best_angle"] is not None][-10:]
        last = angles[-1] if angles else None
        t = task_by_patient.get(pr["patient_id"])
        flag = t["kind"] if t else ("no_sessions" if not angles else "on_track")
        dob = pr.pop("date_of_birth")
        patients.append({**pr, "age": age(dob), "sessions_planned": planned, "sessions_done": done_by.get(pr["programme_id"], 0), "rom_trend": trend,
                         "target_angle": first["target_angle"] if first else None, "exercise": first["name"] if first else None,
                         "last_pain": last["pain_score"] if last else None, "last_session_at": last["started_at"] if last else None,
                         "flag": flag, "task_id": t["id"] if t else None})
    done_week = sum(p["sessions_done"] for p in patients)
    plan_week = sum(p["sessions_planned"] for p in patients)
    return {"stats": {"patients": len(patients), "open_tasks": len(tasks), "sessions_week": done_week, "planned_week": plan_week,
                      "high_pain": sum(1 for t in tasks if t["kind"] == "high_pain")},
            "tasks": tasks, "patients": patients}


# ============================================================================ P07 Tasks

def _tasks(db, org, status: str = "open", reason: str | None = None):
    st = ("open", "in_progress") if status == "open" else ("done", "dismissed")
    return q(db, """select t.id, t.kind, t.title, t.detail, t.priority, t.status, t.created_at, t.due_at, t.closed_at, t.outcome, t.subject_table, t.subject_id,
                           p.id patient_id, p.full_name patient, p.phone, cu.full_name closed_by
                    from core.task t left join core.patient p on p.id=t.patient_id left join core.app_user cu on cu.id=t.closed_by_user_id
                    where t.org_id=:o and t.module='physio' and t.status = any(:st) and (cast(:k as text) is null or t.kind=:k)
                    order by case t.priority when 'urgent' then 0 when 'high' then 1 else 2 end, t.created_at""", o=org, st=list(st), k=reason)


@router.get("/tasks")
def tasks(status: Literal["open", "closed"] = "open", reason: str | None = None, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    org = str(user.org_id)
    items = _tasks(db, org, status, reason)
    pids = list({t["patient_id"] for t in items if t["patient_id"]})
    # Each patient's current programme and its last four sessions, in two statements for the whole list.
    progs = {r["patient_id"]: r for r in q(db, """select distinct on (patient_id) patient_id, id, condition from physio.programme
                                                  where org_id=:o and patient_id = any(:p) order by patient_id, (status='active') desc, created_at desc""",
                                           o=org, p=pids)}
    sessions: dict = {}
    for r in q(db, """select programme_id, id, started_at, status, pain_score, difficulty from (
                        select s.*, row_number() over (partition by programme_id order by started_at desc) rn from physio.session s
                        where programme_id = any(:p)) x where rn <= 4 order by programme_id, started_at desc""", p=[p["id"] for p in progs.values()]):
        sessions.setdefault(r.pop("programme_id"), []).append(r)
    for t in items:
        prog = progs.get(t["patient_id"])
        t["programme_id"] = prog["id"] if prog else None
        t["condition"] = prog["condition"] if prog else None
        t["last_sessions"] = sessions.get(prog["id"], []) if prog else []
        ev = []
        if t["kind"] == "high_pain" and t["last_sessions"]:
            s = t["last_sessions"][0]
            ev = [{"label": f"Pain {s['pain_score']} of 10", "source": f"Session, {s['started_at']:%d %b}"},
                  {"label": "Ended early" if s["status"] != "completed" else "Completed", "source": "Phone app"}]
        elif t["kind"] == "range_drop":
            ev = [{"label": "Best angle falling 10 days", "source": "Repetition angles"}, {"label": "Pain steady", "source": "Session pain scores"}]
        elif t["kind"] == "missed_sessions":
            ev = [{"label": t["detail"] or "Sessions missed", "source": "Phone app sync"}]
        t["evidence"] = ev
        t["calls"] = []
    c = q1(db, """select count(*) filter (where status in ('open','in_progress') and kind='high_pain')::int high_pain,
                         count(*) filter (where status in ('open','in_progress') and kind='range_drop')::int range_drop,
                         count(*) filter (where status in ('open','in_progress') and kind='missed_sessions')::int missed_sessions,
                         count(*) filter (where status in ('done','dismissed'))::int closed
                  from core.task where org_id=:o and module='physio'""", o=org)
    closed = c.pop("closed")
    return {"items": items, "counts": c, "closed_count": closed}


class SeenIn(BaseModel):
    note: str | None = None


@router.post("/tasks/{tid}/seen")
def task_seen(tid: uuid.UUID, body: SeenIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    t = or_404(q1(db, "select id, status from core.task where id=:t and org_id=:o and module='physio'", t=tid, o=str(user.org_id)), "Task not found")
    if t["status"] in ("done", "dismissed"):
        raise HTTPException(409, "Task already closed")
    close_tasks(db, user, "id=:t", outcome=body.note or "Seen", t=tid)
    audit(db, user, MODULE, "task_seen", "core.task", tid, before={"status": t["status"]}, after={"status": "done", "note": body.note})
    return {"id": tid, "status": "done", "closed_by": user.full_name}


# ============================================================================ P02 Patient progress

@router.get("/patients/{pid}")
def patient_progress(pid: uuid.UUID, exercise_id: uuid.UUID | None = None, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    org = str(user.org_id)
    p = or_404(q1(db, "select id, full_name, mrn, phone, date_of_birth, sex, preferred_language from core.patient where id=:p and org_id=:o", p=pid, o=org),
               "Patient not found")
    p["age"] = age(p.pop("date_of_birth", None))
    prog = _programme_for_patient(db, org, pid)
    if not prog:
        return {"patient": p, "programme": None, "exercises": [], "sessions": [], "grid": [], "weeks": [], "notes": [], "task": None}
    pes = _programme_exercises(db, prog["id"])
    chosen = exercise_id or (pes[0]["exercise_id"] if pes else None)
    target = next((e["target_angle"] for e in pes if e["exercise_id"] == chosen), None)
    angles = _session_angles(db, prog["id"], chosen)
    sessions = [{**a, "best_angle": float(a["best_angle"]) if a["best_angle"] is not None else None, "day": a["started_at"].date().isoformat()} for a in angles]
    by_day = {s["day"]: s for s in sessions}
    today = date.today()
    start = week_start(today) - timedelta(weeks=4)
    planned_days = set(pes[0]["days_of_week"]) if pes else set()
    grid = []
    for w in range(5):
        ws = start + timedelta(weeks=w)
        days = []
        for i in range(7):
            d = ws + timedelta(days=i)
            s = by_day.get(d.isoformat())
            if d > today:
                st = "future"
            elif s:
                st = "high_pain" if (s["pain_score"] or 0) >= HIGH_PAIN else ("partial" if s["status"] != "completed" else "done")
            elif d == today:
                st = "today"
            elif d < prog["starts_on"]:
                st = "before"
            elif d.isoweekday() in planned_days:
                st = "missed"
            else:
                st = "rest"
            days.append({"day": d.isoformat(), "state": st, "session_id": s["session_id"] if s else None, "pain": s["pain_score"] if s else None})
        grid.append({"week_start": ws.isoformat(), "days": days})
    weeks = q(db, "select week_start, sessions_planned, sessions_done, best_angle, average_pain from physio.weekly_progress where programme_id=:p order by week_start", p=prog["id"])
    notes = q(db, """select n.id, n.body, n.created_at, u.full_name author from physio.therapist_note n join core.app_user u on u.id=n.author_user_id
                     where n.programme_id=:p order by n.created_at desc""", p=prog["id"])
    task = q1(db, """select id, kind, title, detail, priority, created_at from core.task where org_id=:o and module='physio' and patient_id=:p
                     and status in ('open','in_progress') order by created_at limit 1""", o=org, p=pid)
    first_angle = next((s["best_angle"] for s in sessions if s["best_angle"] is not None), None)
    last_angle = next((s["best_angle"] for s in reversed(sessions) if s["best_angle"] is not None), None)
    return {"patient": p, "programme": prog, "exercises": pes, "exercise_id": chosen, "target_angle": target, "sessions": sessions, "grid": grid,
            "weeks": weeks, "notes": notes, "task": task, "first_angle": first_angle, "last_angle": last_angle,
            "today_done": any(s["day"] == today.isoformat() for s in sessions)}


class NoteIn(BaseModel):
    body: str = Field(min_length=1)


@router.post("/patients/{pid}/notes")
def add_note(pid: uuid.UUID, body: NoteIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    prog = or_404(_programme_for_patient(db, str(user.org_id), pid), "No programme")
    nid = scalar(db, "insert into physio.therapist_note (programme_id, author_user_id, body) values (:p,:u,:b) returning id", p=prog["id"], u=user.id, b=body.body)
    audit(db, user, MODULE, "note_added", "physio.therapist_note", nid)
    return {"id": nid}


# ============================================================================ P03 Prescribe

@router.get("/patients/{pid}/programme")
def get_programme(pid: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    org = str(user.org_id)
    p = or_404(q1(db, "select id, full_name, preferred_language from core.patient where id=:p and org_id=:o", p=pid, o=org), "Patient not found")
    prog = _programme_for_patient(db, org, pid)
    reminders = q(db, "select time_of_day, days_of_week, enabled from physio.reminder where programme_id=:p order by time_of_day", p=prog["id"]) if prog else []
    sent = q1(db, """select a.decided_at, u.full_name by from core.approval a join core.app_user u on u.id=a.decided_by_user_id
                     where a.subject_table='physio.programme' and a.subject_id=:p order by a.decided_at desc limit 1""", p=prog["id"]) if prog else None
    return {"patient": p, "programme": prog, "exercises": _programme_exercises(db, prog["id"]) if prog else [], "reminders": reminders,
            "sent": sent, "library": q(db, """select e.id, e.key, e.name, e.name_bn, e.body_region, e.drawing_key, s.default_target_angle, s.default_hold_seconds
                                               from physio.exercise e left join physio.exercise_setting s on s.exercise_id=e.id
                                               where e.org_id=:o and e.is_active order by e.name""", o=org),
            "limits": {"high_pain": "[LIMIT]", "range_drop": "[ANGLE]", "missed_days": "[LIMIT]"}}


class PEIn(BaseModel):
    exercise_id: uuid.UUID
    sets: int = 2
    repetitions: int = 10
    hold_seconds: int | None = None
    target_angle: float | None = None
    side: Literal["left", "right", "both"] = "both"
    days_of_week: list[int] = Field(default_factory=lambda: [1, 2, 3, 4, 5, 6, 7])
    enabled: bool = True


class ProgrammeIn(BaseModel):
    patient_id: uuid.UUID | None = None
    condition: str | None = None
    note: str | None = None
    exercises: list[PEIn] = Field(default_factory=list)
    reminder_time: str | None = None


def _write_exercises(db, prog_id, items: list[PEIn]):
    used = {r["id"] for r in q(db, """select distinct pe.id from physio.programme_exercise pe join physio.session_set ss on ss.programme_exercise_id=pe.id
                                      where pe.programme_id=:p""", p=prog_id)}
    existing = q(db, "select id, exercise_id from physio.programme_exercise where programme_id=:p", p=prog_id)
    by_ex = {r["exercise_id"]: r["id"] for r in existing}
    keep = set()
    pos = 1
    for it in items:
        if not it.enabled:
            continue
        pe = by_ex.get(it.exercise_id)
        if pe:
            run(db, """update physio.programme_exercise set position=:pos, sets=:s, repetitions=:r, hold_seconds=:h, target_angle=:t, side=:side, days_of_week=:d
                       where id=:id""", pos=pos, s=it.sets, r=it.repetitions, h=it.hold_seconds, t=it.target_angle, side=it.side, d=it.days_of_week, id=pe)
        else:
            pe = scalar(db, """insert into physio.programme_exercise (programme_id, exercise_id, position, sets, repetitions, hold_seconds, target_angle, side, days_of_week)
                               values (:p,:e,:pos,:s,:r,:h,:t,:side,:d) returning id""", p=prog_id, e=it.exercise_id, pos=pos, s=it.sets, r=it.repetitions,
                        h=it.hold_seconds, t=it.target_angle, side=it.side, d=it.days_of_week)
        keep.add(pe)
        pos += 1
    for r in existing:
        if r["id"] not in keep:
            if r["id"] in used:  # keep history; park it at the end with no days (paused)
                run(db, "update physio.programme_exercise set days_of_week='{}', position=:pos where id=:id", pos=100 + pos, id=r["id"])
                pos += 1
            else:
                run(db, "delete from physio.programme_exercise where id=:id", id=r["id"])


@router.post("/programmes")
def create_programme(body: ProgrammeIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    if not body.patient_id:
        raise HTTPException(400, "Choose a patient")
    if not q1(db, "select 1 from core.patient where id=:p and org_id=:o", p=body.patient_id, o=str(user.org_id)):
        raise HTTPException(404, "Patient not found")
    pid = scalar(db, """insert into physio.programme (org_id, patient_id, prescribed_by_user_id, condition, starts_on, status, note)
                        values (:o,:p,:u,:c,current_date,'paused',:n) returning id""", o=user.org_id, p=body.patient_id, u=user.id, c=body.condition, n=body.note)
    _write_exercises(db, pid, body.exercises)
    audit(db, user, MODULE, "programme_draft_created", "physio.programme", pid, after={"exercises": len(body.exercises)})
    return {"id": pid, "status": "draft"}


@router.put("/programmes/{prog_id}")
def update_programme(prog_id: uuid.UUID, body: ProgrammeIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    or_404(q1(db, "select * from physio.programme where id=:p and org_id=:o", p=prog_id, o=str(user.org_id)), "Programme not found")
    for it in body.exercises:
        if it.sets < 1 or it.repetitions < 1:
            raise HTTPException(400, "Sets and repetitions must be at least 1")
    before = _programme_exercises(db, prog_id)
    _write_exercises(db, prog_id, body.exercises)
    run(db, "update physio.programme set note=coalesce(:n, note), condition=coalesce(:c, condition), updated_at=now() where id=:p", n=body.note, c=body.condition, p=prog_id)
    if body.reminder_time:
        run(db, "delete from physio.reminder where programme_id=:p", p=prog_id)
        run(db, "insert into physio.reminder (programme_id, time_of_day) values (:p, cast(:t as time))", p=prog_id, t=body.reminder_time)
    audit(db, user, MODULE, "programme_saved", "physio.programme", prog_id, before={"exercises": len(before)}, after={"exercises": len([e for e in body.exercises if e.enabled])})
    return {"id": prog_id, "status": "draft_saved", "saved_at": now()}


class SendIn(BaseModel):
    message: str | None = None
    message_bn: str | None = None


@router.post("/programmes/{prog_id}/send", dependencies=[Depends(require("physio", "approve"))])
def send_programme(prog_id: uuid.UUID, body: SendIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    or_404(q1(db, "select * from physio.programme where id=:p and org_id=:o", p=prog_id, o=str(user.org_id)), "Programme not found")
    run(db, "update physio.programme set status='active', updated_at=now() where id=:p", p=prog_id)
    run(db, "insert into physio.patient_message (programme_id, from_user_id, body, body_bn) values (:p,:u,:b,:bn)", p=prog_id, u=user.id,
        b=body.message or "Your programme has been updated.", bn=body.message_bn or "আপনার ব্যায়াম বদলানো হয়েছে।")
    record_approval(db, user, "physio", "physio.programme", prog_id, "released", role="physiotherapist")
    audit(db, user, MODULE, "programme_sent", "physio.programme", prog_id)
    return {"id": prog_id, "status": "sent", "sent_by": user.full_name, "sent_at": now()}


# ============================================================================ P04/P05 Exercise library & set-up

@router.get("/exercises")
def exercises(joint: str | None = None, search: str | None = None, region: str | None = None, limit: int | None = Query(None, ge=1, le=1000),
              offset: int = Query(0, ge=0), user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    """The organisation's exercise library (the whole Euphoria library once adopted, ~225). `limit`/`offset` page it."""
    rows = q(db, """select e.id, e.key, e.name, e.name_bn, e.body_region, e.joints_measured, e.drawing_key, e.is_active,
                           s.angle_min, s.angle_max, s.default_target_angle, s.default_hold_seconds, s.camera_position,
                           (select count(distinct pr.patient_id) from physio.programme_exercise pe join physio.programme pr on pr.id=pe.programme_id
                            where pe.exercise_id=e.id and pr.status='active' and cardinality(pe.days_of_week)>0) patients
                    from physio.exercise e left join physio.exercise_setting s on s.exercise_id=e.id
                    where e.org_id=:o and (cast(:j as text) is null or :j = any(e.joints_measured))
                      and (cast(:q as text) is null or e.name ilike '%'||:q||'%' or e.name_bn ilike '%'||:q||'%' or e.key ilike '%'||:q||'%')
                      and (cast(:r as text) is null or e.body_region = :r)
                    order by e.body_region, e.name""", o=str(user.org_id), j=joint, q=search, r=region)
    total = len(rows)
    if limit is not None or offset:
        rows = rows[offset: offset + limit if limit is not None else None]
    for r in rows:
        r["state"] = "limits_not_set" if r["angle_max"] is None else ("not_in_use" if not r["is_active"] or not r["patients"] else "ready")
        r["recorded"] = (r["drawing_key"] or "").startswith("rec:")
        r["gif_url"] = gif_url(r["id"])
    joints = sorted({j for r in q(db, "select unnest(joints_measured) j from physio.exercise where org_id=:o", o=str(user.org_id)) for j in [r["j"]]})
    return {"items": rows, "joints": joints, "total": total}


@router.get("/exercises/{eid}")
def exercise(eid: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    e = or_404(q1(db, """select e.*, s.angle_min, s.angle_max, s.default_target_angle, s.default_hold_seconds, s.camera_position, s.updated_at settings_updated_at,
                         u.full_name updated_by
                  from physio.exercise e left join physio.exercise_setting s on s.exercise_id=e.id left join core.app_user u on u.id=s.updated_by_user_id
                  where e.id=:e and e.org_id=:o""", e=eid, o=str(user.org_id)), "Exercise not found")
    e["cues"] = q(db, "select id, cue_key, text_en, text_bn, text_hi, audio_uri_bn is not null has_audio from physio.exercise_cue where exercise_id=:e order by cue_key", e=eid)
    e["state"] = "limits_not_set" if e["angle_max"] is None else "ready"
    e["recorded"] = (e["drawing_key"] or "").startswith("rec:")
    e["gif_url"] = gif_url(e["id"])
    return e


class CueIn(BaseModel):
    cue_key: str
    text_en: str
    text_bn: str | None = None
    text_hi: str | None = None


class ExerciseIn(BaseModel):
    angle_min: float | None = None
    angle_max: float | None = None
    default_target_angle: float | None = None
    default_hold_seconds: int | None = None
    camera_position: str | None = None
    is_active: bool | None = None
    cues: list[CueIn] | None = None


@router.put("/exercises/{eid}")
def update_exercise(eid: uuid.UUID, body: ExerciseIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    before = exercise(eid, user, db)
    if body.angle_min is not None and body.angle_max is not None and body.angle_min >= body.angle_max:
        raise HTTPException(400, "The lower limit must be below the upper limit")
    if scalar(db, "select 1 from physio.exercise_setting where exercise_id=:e", e=eid):
        run(db, """update physio.exercise_setting set angle_min=:mn, angle_max=:mx, default_target_angle=:t, default_hold_seconds=:h,
                   camera_position=coalesce(:c, camera_position), updated_by_user_id=:u, updated_at=now() where exercise_id=:e""",
            mn=body.angle_min, mx=body.angle_max, t=body.default_target_angle, h=body.default_hold_seconds, c=body.camera_position, u=user.id, e=eid)
    else:
        run(db, """insert into physio.exercise_setting (exercise_id, angle_min, angle_max, default_target_angle, default_hold_seconds, camera_position, updated_by_user_id)
                   values (:e,:mn,:mx,:t,:h,:c,:u)""", e=eid, mn=body.angle_min, mx=body.angle_max, t=body.default_target_angle, h=body.default_hold_seconds,
            c=body.camera_position, u=user.id)
    if body.is_active is not None:
        drawing = scalar(db, "select drawing_key from physio.exercise where id=:e", e=eid) or ""
        if body.is_active and drawing.startswith("rec:") and not user.can("physio", "approve"):
            raise HTTPException(403, "A recorded exercise must be approved before use")
        run(db, "update physio.exercise set is_active=:a, updated_at=now() where id=:e", a=body.is_active, e=eid)
    for c in body.cues or []:
        run(db, """insert into physio.exercise_cue (exercise_id, cue_key, text_en, text_bn, text_hi) values (:e,:k,:en,:bn,:hi)
                   on conflict (exercise_id, cue_key) do update set text_en=excluded.text_en, text_bn=excluded.text_bn, text_hi=excluded.text_hi""",
            e=eid, k=c.cue_key, en=c.text_en, bn=c.text_bn or None, hi=c.text_hi or None)
    audit(db, user, MODULE, "exercise_setup_saved", "physio.exercise", eid,
          before={k: before.get(k) for k in ("angle_min", "angle_max", "default_target_angle")}, after=body.model_dump(exclude={"cues"}))
    return exercise(eid, user, db)


class NewExercise(BaseModel):
    name: str
    name_bn: str | None = None
    body_region: str | None = None
    joints_measured: list[str] = Field(default_factory=list)


@router.post("/exercises")
def add_exercise(body: NewExercise, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    key = "_".join(body.name.lower().split())[:40] + "_" + uuid.uuid4().hex[:4]
    eid = scalar(db, """insert into physio.exercise (org_id, key, name, name_bn, body_region, joints_measured, drawing_key)
                        values (:o,:k,:n,:b,:r,:j,'generic') returning id""", o=user.org_id, k=key, n=body.name, b=body.name_bn, r=body.body_region, j=body.joints_measured)
    run(db, "insert into physio.exercise_setting (exercise_id, updated_by_user_id) values (:e,:u)", e=eid, u=user.id)
    audit(db, user, MODULE, "exercise_added", "physio.exercise", eid)
    return {"id": eid}


# ============================================================================ P06 Session detail

def _session_detail(db, sid, org):
    s = or_404(q1(db, """select s.*, pr.patient_id, pr.condition, p.full_name patient, p.phone from physio.session s join physio.programme pr on pr.id=s.programme_id
                  join core.patient p on p.id=pr.patient_id where s.id=:s and pr.org_id=:o""", s=sid, o=org), "Session not found")
    pes = _programme_exercises(db, s["programme_id"])
    sets = q(db, "select ss.id, ss.programme_exercise_id, ss.set_no, ss.repetitions_done, ss.rest_seconds from physio.session_set ss where ss.session_id=:s order by ss.set_no", s=sid)
    reps = q(db, """select r.session_set_id, r.rep_no, r.side, r.peak_angle, r.hold_ms, r.within_limits, r.cue_key from physio.repetition r
                    join physio.session_set ss on ss.id=r.session_set_id where ss.session_id=:s order by r.rep_no""", s=sid)
    rep_by_set: dict = {}
    for r in reps:
        r["peak_angle"] = float(r["peak_angle"]) if r["peak_angle"] is not None else None
        rep_by_set.setdefault(r["session_set_id"], []).append(r)
    exercises = []
    for pe in pes:
        ex_sets = [{**ss, "reps": rep_by_set.get(ss["id"], [])} for ss in sets if ss["programme_exercise_id"] == pe["programme_exercise_id"]]
        all_reps = [r for ss in ex_sets for r in ss["reps"]]
        angles = [r["peak_angle"] for r in all_reps if r["peak_angle"] is not None]
        left = [r["peak_angle"] for r in all_reps if r["side"] == "left" and r["peak_angle"] is not None]
        right = [r["peak_angle"] for r in all_reps if r["side"] == "right" and r["peak_angle"] is not None]
        exercises.append({"programme_exercise_id": pe["programme_exercise_id"], "name": pe["name"], "name_bn": pe["name_bn"], "drawing_key": pe["drawing_key"],
                          "target_angle": pe["target_angle"], "planned_sets": pe["sets"], "planned_reps": pe["repetitions"],
                          "state": "not_done" if not ex_sets else ("done" if len(ex_sets) >= pe["sets"] else "partial"),
                          "best_angle": max(angles) if angles else None, "sets": ex_sets,
                          "left_best": max(left) if left else None, "right_best": max(right) if right else None,
                          "not_counted": sum(1 for r in all_reps if not r["within_limits"])})
    prev = q1(db, "select id from physio.session where programme_id=:p and started_at < :t order by started_at desc limit 1", p=s["programme_id"], t=s["started_at"])
    nxt = q1(db, "select id from physio.session where programme_id=:p and started_at > :t order by started_at limit 1", p=s["programme_id"], t=s["started_at"])
    s["minutes"] = int((s["ended_at"] - s["started_at"]).total_seconds() // 60) if s["ended_at"] else None
    return {**s, "exercises": exercises, "prev_id": prev["id"] if prev else None, "next_id": nxt["id"] if nxt else None,
            "high_pain": (s["pain_score"] or 0) >= HIGH_PAIN}


@router.get("/sessions/{sid}")
def session_detail(sid: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    return _session_detail(db, sid, str(user.org_id))


# ============================================================================ P08 Clinic results

@router.get("/results")
def results(weeks: int = 8, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    org = str(user.org_id)
    rows = q(db, """select w.week_start, sum(w.sessions_planned) planned, sum(w.sessions_done) done from physio.weekly_progress w
                    join physio.programme p on p.id=w.programme_id where p.org_id=:o and w.week_start >= :s group by 1 order by 1""",
             o=org, s=week_start(date.today()) - timedelta(weeks=weeks - 1))
    weekly = [{"week": r["week_start"].strftime("%d %b"), "planned": int(r["planned"] or 0), "done": int(r["done"] or 0)} for r in rows]
    cur = week_start(date.today())
    cur_done = scalar(db, "select count(*) from physio.session s join physio.programme p on p.id=s.programme_id where p.org_id=:o and s.started_at >= :w", o=org, w=cur)
    if rows and rows[-1]["week_start"] == cur:
        weekly[-1]["in_progress"] = True
        weekly[-1]["done"] = cur_done
    else:
        weekly.append({"week": cur.strftime("%d %b"), "planned": None, "done": cur_done, "in_progress": True})
    by_prog = q(db, """select p.condition, pt.full_name patient, min(w.best_angle) filter (where w.best_angle is not null) first_angle,
                              (array_agg(w.best_angle order by w.week_start desc) filter (where w.best_angle is not null))[1] last_angle,
                              count(w.*) weeks, round(avg(w.average_pain),1) avg_pain,
                              sum(w.sessions_done) done, sum(w.sessions_planned) planned
                       from physio.programme p join core.patient pt on pt.id=p.patient_id left join physio.weekly_progress w on w.programme_id=p.id
                       where p.org_id=:o group by p.id, p.condition, pt.full_name order by p.condition""", o=org)
    for r in by_prog:
        r["change"] = round(float(r["last_angle"]) - float(r["first_angle"]), 1) if r["first_angle"] is not None and r["last_angle"] is not None else None
        r["stage"] = "Early (weeks 1–4)" if (r["weeks"] or 0) <= 4 else "Middle (weeks 5–8)"
        r["adherence"] = round(100 * r["done"] / r["planned"]) if r["planned"] else None
    total_done = sum(w["done"] for w in weekly)
    total_plan = sum(w["planned"] or 0 for w in weekly)
    return {"weekly": weekly, "by_programme": by_prog, "adherence": round(100 * total_done / total_plan) if total_plan else None,
            "avg_change": round(sum(r["change"] for r in by_prog if r["change"] is not None) / max(1, sum(1 for r in by_prog if r["change"] is not None)), 1),
            "open_tasks": scalar(db, "select count(*) from core.task where org_id=:o and module='physio' and status in ('open','in_progress')", o=org)}


# ============================================================================ P09 Settings

@router.get("/settings")
def settings_get(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    org = str(user.org_id)
    s = q1(db, "select languages, default_reminder_time, on_phone_statement, updated_at from physio.clinic_setting where org_id=:o", o=org) or {
        "languages": ["bn", "en"], "default_reminder_time": None, "on_phone_statement": None, "updated_at": None}
    staff = q(db, """select u.id, u.full_name, u.phone, array_agg(r.key) roles from core.app_user u join core.user_role ur on ur.user_id=u.id
                     join core.role r on r.id=ur.role_id where u.org_id=:o and r.key in ('physiotherapist','clinic_admin') and u.full_name not like 'Demo%'
                     group by u.id order by u.full_name""", o=org)
    return {**s, "staff": staff, "limits": [{"key": "high_pain", "label": "Pain after a session", "value": "[LIMIT]", "unit": "of 10"},
                                            {"key": "range_drop", "label": "Drop in best angle", "value": "[ANGLE]", "unit": "°"},
                                            {"key": "missed_days", "label": "Days without a session", "value": "[LIMIT]", "unit": "days"}],
            "review_day": "Friday", "quiet_hours": {"from": "21:00", "to": "07:00"}, "new_tasks_to": "Treating physiotherapist"}


class SettingsIn(BaseModel):
    languages: list[Literal["bn", "en", "hi"]] | None = None
    default_reminder_time: str | None = None
    on_phone_statement: str | None = None


@router.put("/settings")
def settings_put(body: SettingsIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    before = settings_get(user, db)
    if body.languages is not None and not body.languages:
        raise HTTPException(400, "Keep at least one language")
    run(db, """insert into physio.clinic_setting (org_id, languages, default_reminder_time, on_phone_statement) values (:o, :l, cast(:t as time), :s)
               on conflict (org_id) do update set languages=coalesce(:l, physio.clinic_setting.languages),
               default_reminder_time=coalesce(cast(:t as time), physio.clinic_setting.default_reminder_time),
               on_phone_statement=coalesce(:s, physio.clinic_setting.on_phone_statement), updated_at=now()""",
        o=user.org_id, l=body.languages, t=body.default_reminder_time, s=body.on_phone_statement)
    audit(db, user, MODULE, "settings_saved", "physio.clinic_setting", None, before={"languages": before["languages"]}, after=body.model_dump())
    return settings_get(user, db)


# ============================================================================ Patient phone (A01–A09)

def _my_programme(db, user: CurrentUser):
    pid = or_404(scalar(db, "select patient_id from core.patient_app_link where user_id=:u and relation='self' limit 1", u=user.id),
                 "No patient record linked to this account")
    return pid, _programme_for_patient(db, str(user.org_id), pid)


@router.get("/me/today")
def me_today(user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    pid, prog = _my_programme(db, user)
    setting = q1(db, "select on_phone_statement, languages from physio.clinic_setting where org_id=:o", o=user.org_id) or {}
    if not prog or prog["status"] != "active":
        return {"state": "no_programme", "programme": None, "exercises": [], "new_message": None, "on_phone_statement": setting.get("on_phone_statement")}
    today = date.today()
    pes = [e for e in _programme_exercises(db, prog["id"]) if today.isoweekday() in (e["days_of_week"] or [])]
    done_rows = q(db, """select distinct ss.programme_exercise_id from physio.session s join physio.session_set ss on ss.session_id=s.id
                         where s.programme_id=:p and s.started_at::date = current_date""", p=prog["id"])
    done_ids = {r["programme_exercise_id"] for r in done_rows}
    for e in pes:
        e["done_today"] = e["programme_exercise_id"] in done_ids
        e["gif_url"] = gif_url(e["exercise_id"])
    msg = q1(db, "select id, body, body_bn, sent_at from physio.patient_message where programme_id=:p and read_at is null order by sent_at desc limit 1", p=prog["id"])
    state = "rest_day" if not pes else ("done" if all(e["done_today"] for e in pes) else "due")
    return {"state": state, "programme": {"id": prog["id"], "condition": prog["condition"], "prescribed_by": prog["prescribed_by"]},
            "exercises": pes, "new_message": msg, "on_phone_statement": setting.get("on_phone_statement"), "languages": setting.get("languages")}


@router.get("/me/exercises/{pe_id}")
def me_exercise(pe_id: uuid.UUID, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    _, prog = _my_programme(db, user)
    pe = or_404(next((e for e in _programme_exercises(db, prog["id"]) if e["programme_exercise_id"] == pe_id), None) if prog else None, "Exercise not in your programme")
    pe["gif_url"] = gif_url(pe["exercise_id"])
    pe["cues"] = q(db, "select cue_key, text_en, text_bn, text_hi, audio_uri_bn from physio.exercise_cue where exercise_id=:e order by cue_key", e=pe["exercise_id"])
    pe["setup_steps_bn"] = ["ফোনটি কোমরের উচ্চতায় রাখুন", "দুই মিটার পিছনে দাঁড়ান", "পুরো শরীর পর্দায় দেখা যাচ্ছে কিনা দেখুন"]
    pe["setup_steps_en"] = ["Stand the phone at hip height", "Step back two metres", "Check your whole body is on the screen"]
    return pe


class StartIn(BaseModel):
    started_at: datetime | None = None
    device_id: uuid.UUID | None = None


@router.post("/me/sessions")
def me_start(body: StartIn, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    _, prog = _my_programme(db, user)
    if not prog:
        raise HTTPException(404, "No programme")
    sid = scalar(db, "insert into physio.session (programme_id, device_id, started_at, status) values (:p,:d,:t,'partial') returning id",
                 p=prog["id"], d=body.device_id, t=body.started_at or now())
    return {"id": sid}


class RepIn(BaseModel):
    rep_no: int
    side: Literal["left", "right"] | None = None
    peak_angle: float | None = None
    hold_ms: int | None = None
    within_limits: bool = True
    cue_key: str | None = None


class SetIn(BaseModel):
    programme_exercise_id: uuid.UUID
    set_no: int
    rest_seconds: int | None = None
    repetitions: list[RepIn] = Field(default_factory=list)


def _my_session(db, user, sid):
    _, prog = _my_programme(db, user)
    s = or_404(q1(db, "select * from physio.session where id=:s and programme_id=:p", s=sid, p=prog["id"]) if prog else None, "Session not found")
    return s, prog


@router.post("/me/sessions/{sid}/sets")
def me_set(sid: uuid.UUID, body: SetIn, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    s, prog = _my_session(db, user, sid)
    if not scalar(db, "select 1 from physio.programme_exercise where id=:pe and programme_id=:p", pe=body.programme_exercise_id, p=prog["id"]):
        raise HTTPException(400, "Exercise not in this programme")
    ss = scalar(db, "insert into physio.session_set (session_id, programme_exercise_id, set_no, repetitions_done, rest_seconds) values (:s,:pe,:n,:r,:rest) returning id",
                s=sid, pe=body.programme_exercise_id, n=body.set_no, r=sum(1 for r in body.repetitions if r.within_limits), rest=body.rest_seconds)
    for r in body.repetitions:
        run(db, """insert into physio.repetition (session_set_id, rep_no, side, peak_angle, hold_ms, within_limits, cue_key)
                   values (:ss,:n,:side,:a,:h,:ok,:c)""", ss=ss, n=r.rep_no, side=r.side, a=r.peak_angle, h=r.hold_ms, ok=r.within_limits, c=r.cue_key)
    return {"set_id": ss, "counted": sum(1 for r in body.repetitions if r.within_limits)}


class DoneIn(BaseModel):
    pain_score: int = Field(ge=0, le=10)
    difficulty: Literal["easy", "ok", "hard"]
    status: Literal["completed", "partial", "abandoned"] = "completed"


@router.post("/me/sessions/{sid}/done")
def me_done(sid: uuid.UUID, body: DoneIn, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    s, prog = _my_session(db, user, sid)
    run(db, "update physio.session set ended_at=now(), status=:st, pain_score=:p, difficulty=:d, synced_at=now() where id=:s",
        st=body.status, p=body.pain_score, d=body.difficulty, s=sid)
    task = None
    if body.pain_score >= HIGH_PAIN:
        task = add_task(db, user.org_id, "physio", "high_pain", "High pain after session", detail=f"Pain {body.pain_score} of 10",
                        priority="urgent", patient_id=prog["patient_id"], subject_table="physio.session", subject_id=sid,
                        assigned_to_user_id=prog["prescribed_by_user_id"], due_in="6 hours")
    # Roll up this week
    ws = week_start(date.today())
    agg = q1(db, """select count(*) n, avg(pain_score) pain from physio.session where programme_id=:p and started_at >= :w""", p=prog["id"], w=ws)
    best = scalar(db, """select max(r.peak_angle) from physio.repetition r join physio.session_set ss on ss.id=r.session_set_id join physio.session s on s.id=ss.session_id
                         join physio.programme_exercise pe on pe.id=ss.programme_exercise_id where s.programme_id=:p and s.started_at >= :w and pe.position=1""", p=prog["id"], w=ws)
    run(db, """insert into physio.weekly_progress (programme_id, week_start, sessions_planned, sessions_done, best_angle, average_pain) values (:p,:w,6,:n,:b,:a)
               on conflict (programme_id, week_start) do update set sessions_done=excluded.sessions_done, best_angle=excluded.best_angle, average_pain=excluded.average_pain""",
        p=prog["id"], w=ws, n=agg["n"], b=best, a=round(float(agg["pain"]), 1) if agg["pain"] is not None else None)
    audit(db, user, MODULE, "session_done", "physio.session", sid, after={"pain": body.pain_score, "difficulty": body.difficulty})
    return {"id": sid, "status": "sent", "task_opened": bool(task)}


@router.get("/me/progress")
def me_progress(user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    _, prog = _my_programme(db, user)
    if not prog:
        return {"weeks": [], "enough_data": False}
    weeks = q(db, "select week_start, sessions_planned, sessions_done, best_angle, average_pain from physio.weekly_progress where programme_id=:p order by week_start desc limit 6", p=prog["id"])
    weeks.reverse()
    pes = _programme_exercises(db, prog["id"])
    this_week = weeks[-1] if weeks else None
    return {"weeks": weeks, "enough_data": len(weeks) >= 2, "target_angle": pes[0]["target_angle"] if pes else None,
            "exercise": pes[0]["name"] if pes else None, "exercise_bn": pes[0]["name_bn"] if pes else None,
            "this_week": this_week, "review_day": "Friday", "review_day_bn": "শুক্রবার"}


@router.get("/me/messages")
def me_messages(user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    _, prog = _my_programme(db, user)
    if not prog:
        return {"items": []}
    items = q(db, """select m.id, m.body, m.body_bn, m.sent_at, m.read_at, u.full_name from_name from physio.patient_message m
                     left join core.app_user u on u.id=m.from_user_id where m.programme_id=:p order by m.sent_at desc""", p=prog["id"])
    changes = [{"en": f"{e['name']}: {e['sets']} × {e['repetitions']}", "bn": f"{e['name_bn']}: {e['sets']} × {e['repetitions']}",
                "paused": not e["days_of_week"]} for e in _programme_exercises(db, prog["id"])]
    return {"items": items, "changes": changes, "clinic_phone": "033 4000 5678"}


@router.post("/me/messages/{mid}/read")
def me_read(mid: uuid.UUID, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    _, prog = _my_programme(db, user)
    or_404(run(db, "update physio.patient_message set read_at=coalesce(read_at, now()) where id=:m and programme_id=:p", m=mid, p=prog["id"]) if prog else 0,
           "Message not found")
    return {"ok": True}
