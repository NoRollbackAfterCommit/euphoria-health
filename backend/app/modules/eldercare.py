"""Elder Care: monitored homes, one home's day, alerts in progress with the escalation chain, installation,
sensors, routine limits, people to alert, past-alert review, monthly summary and consent. Plus the family
phone endpoints under /eldercare/family (Bengali first).

An aid to caregivers, not an emergency service. No cameras in private rooms.
"""
import uuid
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.engine import Connection

from ..audit import audit
from ..auth import CurrentUser, current_user, staff_only, module_access, require
from ..db import get_db, q, q1, run, scalar

router = APIRouter(prefix="/eldercare", tags=["Elder Care"], dependencies=[Depends(module_access("eldercare"))])
MODULE = "eldercare"
NOTICE = "An aid to caregivers, not an emergency service. In an emergency call [PHONE]."
STATE_ORDER = {"alert": 0, "check_in": 1, "offline": 2, "learning": 3, "paused": 4, "all_well": 5, "installing": 6}
KIND_LABEL = {"possible_fall": "Possible fall", "inactivity": "No movement", "missed_routine": "Missed routine",
              "help_request": "Help button", "device_offline": "Home offline"}


def _org(u: CurrentUser) -> str:
    return str(u.org_id)


def _home_state(h: dict, open_alerts: list[dict]) -> str:
    if h["status"] == "learning" and not h["installed_at"]:
        return "installing"
    if any(a["kind"] in ("possible_fall", "help_request") for a in open_alerts):
        return "alert"
    if h["status"] == "offline":
        return "offline"
    if h["status"] == "paused":
        return "paused"
    if any(a["kind"] in ("inactivity", "missed_routine") for a in open_alerts):
        return "check_in"
    if h["status"] == "learning":
        return "learning"
    return "all_well"


def _homes(db, org, home_ids: list | None = None):
    homes = q(db, """select h.id, h.status, h.address_line, h.city, h.installed_at, h.baseline_ready_at, p.id patient_id, p.full_name resident, p.phone,
                            p.date_of_birth, p.sex
                     from eldercare.home h join core.patient p on p.id=h.resident_patient_id
                     where h.org_id=:o and (cast(:ids as uuid[]) is null or h.id = any(:ids))""", o=org, ids=home_ids)
    if not homes:
        return []
    ids = [h["id"] for h in homes]
    alerts = q(db, "select id, home_id, kind, raised_at, voice_check from eldercare.alert where home_id = any(:ids) and status <> 'closed' order by raised_at", ids=ids)
    last = q(db, """select distinct on (e.home_id) e.home_id, e.occurred_at, r.name room from eldercare.sensor_event e
                    left join eldercare.sensor s on s.id=e.sensor_id left join eldercare.room r on r.id=s.room_id
                    where e.home_id = any(:ids) and e.kind in ('motion','door_open','door_close','presence') order by e.home_id, e.occurred_at desc""", ids=ids)
    lastmap = {r["home_id"]: r for r in last}
    sens = q(db, """select home_id, count(*) total, count(*) filter (where status='low_battery') low, count(*) filter (where status='offline') offline
                    from eldercare.sensor where home_id = any(:ids) group by home_id""", ids=ids)
    smap = {r["home_id"]: r for r in sens}
    pauses = q(db, "select home_id, ends_at, paused_by from eldercare.pause where home_id = any(:ids) and started_at <= now() and (ends_at is null or ends_at > now())", ids=ids)
    pmap = {r["home_id"]: r for r in pauses}
    out = []
    for h in homes:
        ha = [a for a in alerts if a["home_id"] == h["id"]]
        st = _home_state(h, ha)
        h["age"] = (date.today() - h["date_of_birth"]).days // 365 if h["date_of_birth"] else None
        h.pop("date_of_birth", None)
        lm = lastmap.get(h["id"])
        out.append({**h, "state": st, "open_alert": ha[-1] if ha else None, "open_alerts": len(ha),
                    "last_activity": {"at": lm["occurred_at"], "room": lm["room"]} if lm else None,
                    "sensors": smap.get(h["id"], {"total": 0, "low": 0, "offline": 0}), "pause": pmap.get(h["id"]),
                    "learning_day": (datetime.now(timezone.utc) - h["installed_at"]).days if h["status"] == "learning" and h["installed_at"] else None})
    out.sort(key=lambda x: (STATE_ORDER[x["state"]], x["resident"]))
    return out


def _home(db, org, hid):
    h = _homes(db, org, [hid])
    if not h:
        raise HTTPException(404, "Home not found")
    return h[0]


# ============================================================================ P01 Homes

@router.get("/homes")
def homes(state: str | None = None, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    items = _homes(db, _org(user))
    counts = {k: sum(1 for h in items if h["state"] == k) for k in STATE_ORDER}
    if state:
        items = [h for h in items if h["state"] == state]
    return {"items": items, "counts": counts, "notice": NOTICE}


# ============================================================================ P02 One home today

def _timeline(db, hid, day: date):
    rows = q(db, """select extract(hour from e.occurred_at)::int h, r.name room, r.kind, count(*) n from eldercare.sensor_event e
                    left join eldercare.sensor s on s.id=e.sensor_id left join eldercare.room r on r.id=s.room_id
                    where e.home_id=:h and e.occurred_at::date=:d group by 1,2,3""", h=hid, d=day)
    rooms = q(db, "select id, name, kind from eldercare.room where home_id=:h order by name", h=hid)
    grid = []
    for r in rooms:
        hours = [0] * 24
        for x in rows:
            if x["room"] == r["name"]:
                hours[x["h"]] = x["n"]
        grid.append({"room": r["name"], "kind": r["kind"], "hours": hours})
    return grid


def _reminders_day(db, hid, day: date):
    return q(db, """select m.id, m.label, m.time_of_day, e.due_at, e.status, e.confirmed_at, e.confirmed_by from eldercare.medicine_reminder m
                    left join eldercare.reminder_event e on e.medicine_reminder_id=m.id and e.due_at::date=:d
                    where m.home_id=:h order by m.time_of_day""", h=hid, d=day)


@router.get("/homes/{hid}")
def home_today(hid: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    h = _home(db, _org(user), hid)
    rooms = q(db, "select id, name, kind from eldercare.room where home_id=:h order by name", h=hid)
    sensors = q(db, """select s.id, s.room_id, s.kind, s.serial_no, s.battery_pct, s.signal_pct, s.status, s.last_seen_at from eldercare.sensor s
                       where s.home_id=:h order by s.kind""", h=hid)
    for r in rooms:
        r["sensors"] = [s for s in sensors if s["room_id"] == r["id"]]
        last = q1(db, """select max(e.occurred_at) at from eldercare.sensor_event e join eldercare.sensor s on s.id=e.sensor_id where s.room_id=:r
                         and e.occurred_at::date=current_date""", r=r["id"])
        r["last_activity"] = last["at"] if last else None
    box = q1(db, "select serial_no, firmware, status, last_seen_at, sim_number from eldercare.edge_box where home_id=:h", h=hid)
    yest = q1(db, "select * from eldercare.daily_summary where home_id=:h and day=current_date - 1", h=hid)
    return {**h, "rooms": rooms, "box": box, "timeline": _timeline(db, hid, date.today()), "reminders": _reminders_day(db, hid, date.today()),
            "yesterday": yest, "now_hour": datetime.now(timezone.utc).hour, "notice": NOTICE}


# ============================================================================ P03 Alerts

def _alert(db, org, aid):
    a = q1(db, """select a.*, h.address_line, p.full_name resident, p.phone resident_phone, h.id home_id, u.full_name closed_by
                  from eldercare.alert a join eldercare.home h on h.id=a.home_id join core.patient p on p.id=h.resident_patient_id
                  left join core.app_user u on u.id=a.closed_by_user_id where a.id=:a and a.org_id=:o""", a=aid, o=org)
    if not a:
        raise HTTPException(404, "Alert not found")
    return a


def _alert_detail(db, a):
    steps = q(db, """select st.step_no, st.channel, st.sent_at, st.responded_at, st.response, c.id contact_id, c.full_name, c.relation, c.phone
                     from eldercare.alert_step st left join eldercare.contact c on c.id=st.contact_id where st.alert_id=:a order by st.step_no""", a=a["id"])
    contacts = q(db, "select id, full_name, relation, phone, position, reach_by, available_hours from eldercare.contact where home_id=:h order by position", h=a["home_id"])
    told = {s["contact_id"] for s in steps}
    nxt = next((c for c in contacts if c["id"] not in told), None)
    trig = q1(db, """select e.occurred_at, e.value, r.name room, s.kind sensor from eldercare.sensor_event e left join eldercare.sensor s on s.id=e.sensor_id
                     left join eldercare.room r on r.id=s.room_id where e.id=:e""", e=a["trigger_event_id"]) if a["trigger_event_id"] else None
    current = len(steps) - 1 if steps else 0
    return {**a, "kind_label": KIND_LABEL.get(a["kind"], a["kind"]), "steps": steps, "contacts": contacts, "next_contact": nxt, "trigger": trig,
            "minutes_open": int((datetime.now(timezone.utc) - a["raised_at"]).total_seconds() // 60), "current_step": current,
            "anyone_answered": any(s["response"] in ("acknowledged", "going") for s in steps), "notice": NOTICE}


@router.get("/alerts/{aid}")
def alert_detail(aid: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    return _alert_detail(db, _alert(db, _org(user), aid))


@router.post("/alerts/{aid}/escalate")
def escalate(aid: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    a = _alert_detail(db, _alert(db, _org(user), aid))
    if a["status"] == "closed":
        raise HTTPException(409, "Alert is closed")
    nxt = a["next_contact"]
    if not nxt:
        raise HTTPException(409, "Final step reached")
    run(db, "update eldercare.alert_step set response=coalesce(response,'no_response'), responded_at=coalesce(responded_at, now()) where alert_id=:a", a=aid)
    run(db, "insert into eldercare.alert_step (alert_id, step_no, contact_id, channel) values (:a,:n,:c,'call')", a=aid, n=len(a["steps"]) + 1, c=nxt["id"])
    audit(db, user, MODULE, "alert_escalated", "eldercare.alert", aid, after={"to": nxt["full_name"]})
    return _alert_detail(db, _alert(db, _org(user), aid))


class CloseIn(BaseModel):
    outcome: Literal["real", "false", "unknown"]
    note: str | None = None


@router.post("/alerts/{aid}/close")
def close_alert(aid: uuid.UUID, body: CloseIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    a = _alert(db, _org(user), aid)
    if a["status"] == "closed":
        raise HTTPException(409, "Alert already closed")
    run(db, "update eldercare.alert set status='closed', outcome=:o, outcome_note=:n, closed_by_user_id=:u, closed_at=now() where id=:a",
        o=body.outcome, n=body.note, u=user.id, a=aid)
    if a["kind"] in ("possible_fall", "help_request", "inactivity", "missed_routine"):
        left = scalar(db, "select count(*) from eldercare.alert where home_id=:h and status<>'closed'", h=a["home_id"])
        if not left:
            run(db, "update eldercare.home set status='active', updated_at=now() where id=:h and status='alert'", h=a["home_id"])
    run(db, "update core.task set status='done', closed_at=now(), closed_by_user_id=:u, outcome=:o where subject_table='eldercare.alert' and subject_id=:a and status in ('open','in_progress')",
        u=user.id, o=f"Closed: {body.outcome}", a=aid)
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, reason, decided_by_user_id, decided_as_role)
               values (:o,'eldercare','eldercare.alert',:a,'signed',:r,:u,'care_agency_coordinator')""", o=user.org_id, a=aid, r=f"{body.outcome}: {body.note or ''}", u=user.id)
    audit(db, user, MODULE, "alert_closed", "eldercare.alert", aid, before={"status": a["status"]}, after=body.model_dump())
    return _alert_detail(db, _alert(db, _org(user), aid))


@router.get("/alerts")
def alerts(verdict: Literal["unmarked", "real", "false", "unknown", "all"] = "all", days: int = 60,
           user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    rows = q(db, """select a.id, a.kind, a.raised_at, a.closed_at, a.voice_check, a.status, a.outcome, a.outcome_note, h.id home_id, h.address_line,
                           p.full_name resident, u.full_name closed_by,
                           (select min(st.responded_at) from eldercare.alert_step st where st.alert_id=a.id and st.response in ('acknowledged','going')) answered_at
                    from eldercare.alert a join eldercare.home h on h.id=a.home_id join core.patient p on p.id=h.resident_patient_id
                    left join core.app_user u on u.id=a.closed_by_user_id
                    where a.org_id=:o and a.status='closed' and a.raised_at > now() - make_interval(days => :d) order by a.raised_at desc""", o=_org(user), d=days)
    for r in rows:
        r["kind_label"] = KIND_LABEL.get(r["kind"], r["kind"])
        r["verdict"] = r["outcome"] or "unmarked"
        r["answer_minutes"] = int((r["answered_at"] - r["raised_at"]).total_seconds() // 60) if r["answered_at"] else None
    counts = {k: sum(1 for r in rows if r["verdict"] == k) for k in ("unmarked", "real", "false", "unknown")}
    # A simple pattern: a home with 2+ false alerts of one kind suggests a limit review.
    pattern = None
    seen: dict = {}
    for r in rows:
        if r["verdict"] == "false":
            k = (r["home_id"], r["kind"])
            seen[k] = seen.get(k, 0) + 1
            if seen[k] >= 2 and not pattern:
                pattern = {"home_id": r["home_id"], "resident": r["resident"], "kind": r["kind_label"], "count": seen[k]}
    if not pattern:
        by_kind: dict = {}
        for r in rows:
            if r["verdict"] == "false":
                by_kind.setdefault(r["kind_label"], []).append(r)
        if by_kind:
            kind, rs = max(by_kind.items(), key=lambda kv: len(kv[1]))
            pattern = {"home_id": rs[0]["home_id"], "resident": None, "homes": len({r["home_id"] for r in rs}), "kind": kind, "count": len(rs)}
    if verdict != "all":
        rows = [r for r in rows if r["verdict"] == verdict]
    return {"items": rows, "counts": counts, "pattern": pattern}


class VerdictIn(BaseModel):
    outcome: Literal["real", "false", "unknown"]
    note: str | None = None


@router.post("/alerts/{aid}/verdict")
def verdict(aid: uuid.UUID, body: VerdictIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    a = _alert(db, _org(user), aid)
    if a["status"] != "closed":
        raise HTTPException(409, "Close the alert first")
    run(db, "update eldercare.alert set outcome=:o, outcome_note=coalesce(:n, outcome_note) where id=:a", o=body.outcome, n=body.note, a=aid)
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, reason, decided_by_user_id, decided_as_role)
               values (:o,'eldercare','eldercare.alert',:a,'approved',:r,:u,'care_agency_coordinator')""", o=user.org_id, a=aid, r=f"Marked {body.outcome}", u=user.id)
    audit(db, user, MODULE, "alert_marked", "eldercare.alert", aid, before={"outcome": a["outcome"]}, after={"outcome": body.outcome})
    return {"id": aid, "verdict": body.outcome}


# ============================================================================ P04 Install

INSTALL_STEPS = [("rooms", "Rooms"), ("pair_sensors", "Pair sensors"), ("test_sensors", "Test sensors"), ("consent", "Record consent"), ("contacts", "Add contacts")]


@router.get("/homes/{hid}/install")
def install(hid: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    h = _home(db, _org(user), hid)
    steps = {r["step_key"]: r for r in q(db, """select st.step_key, st.status, st.done_at, u.full_name done_by from eldercare.install_step st
                                                left join core.app_user u on u.id=st.done_by_user_id where st.home_id=:h""", h=hid)}
    sensors = q(db, """select s.id, s.kind, s.serial_no, r.name room, s.status, s.battery_pct, s.signal_pct,
                              (select passed from eldercare.sensor_test t where t.sensor_id=s.id order by tested_at desc limit 1) passed,
                              (select tested_at from eldercare.sensor_test t where t.sensor_id=s.id order by tested_at desc limit 1) tested_at
                       from eldercare.sensor s left join eldercare.room r on r.id=s.room_id where s.home_id=:h order by r.name, s.kind""", h=hid)
    out = [{"key": k, "label": l, "status": steps.get(k, {}).get("status", "todo"), "done_at": steps.get(k, {}).get("done_at"),
            "done_by": steps.get(k, {}).get("done_by")} for k, l in INSTALL_STEPS]
    current = next((i for i, s in enumerate(out) if s["status"] != "done"), len(out))
    next_test = next((s["id"] for s in sensors if s["passed"] is None), None)
    return {"home": h, "steps": out, "current": current, "sensors": sensors, "next_test": next_test,
            "all_passed": all(s["passed"] for s in sensors) and bool(sensors),
            "rooms": q(db, "select id, name, kind from eldercare.room where home_id=:h order by name", h=hid)}


@router.post("/homes/{hid}/install/{step_key}")
def install_step(hid: uuid.UUID, step_key: str, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    data = install(hid, user, db)
    if step_key not in dict(INSTALL_STEPS):
        raise HTTPException(404, "No such step")
    if step_key == "test_sensors" and not data["all_passed"]:
        raise HTTPException(409, "Every sensor must pass its test first")
    run(db, """insert into eldercare.install_step (home_id, step_key, status, done_by_user_id, done_at) values (:h,:k,'done',:u,now())
               on conflict (home_id, step_key) do update set status='done', done_by_user_id=:u, done_at=now()""", h=hid, k=step_key, u=user.id)
    if all(s["status"] == "done" or s["key"] == step_key for s in data["steps"]):
        run(db, "update eldercare.home set installed_at=coalesce(installed_at, now()), installed_by_user_id=:u, status='learning', updated_at=now() where id=:h", u=user.id, h=hid)
    audit(db, user, MODULE, "install_step_done", "eldercare.home", hid, after={"step": step_key})
    return install(hid, user, db)


class TestIn(BaseModel):
    passed: bool
    note: str | None = None


@router.post("/sensors/{sid}/test")
def sensor_test(sid: uuid.UUID, body: TestIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    s = q1(db, "select s.id, s.home_id from eldercare.sensor s join eldercare.home h on h.id=s.home_id where s.id=:s and h.org_id=:o", s=sid, o=_org(user))
    if not s:
        raise HTTPException(404, "Sensor not found")
    run(db, "insert into eldercare.sensor_test (sensor_id, passed, tested_by_user_id, note) values (:s,:p,:u,:n)", s=sid, p=body.passed, u=user.id, n=body.note)
    audit(db, user, MODULE, "sensor_tested", "eldercare.sensor", sid, after=body.model_dump())
    return install(s["home_id"], user, db)


# ============================================================================ P05 Sensors and box

def _sensors(db, hid):
    rows = q(db, """select s.id, s.kind, s.serial_no, s.battery_pct, s.signal_pct, s.status, s.last_seen_at, r.name room
                    from eldercare.sensor s left join eldercare.room r on r.id=s.room_id where s.home_id=:h order by r.name, s.kind""", h=hid)
    box = q1(db, "select serial_no, firmware, status, last_seen_at, sim_number from eldercare.edge_box where home_id=:h", h=hid)
    return {"sensors": rows, "box": box, "sms_fallback": True,
            "offline_steps": ["Check the sensor is on its mount", "Press its button once and wait for the green light", "Book an installer visit if it stays offline"],
            "battery_steps": ["Twist the back cover off", "Change to two AA batteries", "Press the button; the light blinks green"]}


@router.get("/homes/{hid}/sensors")
def sensors(hid: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    h = _home(db, _org(user), hid)
    return {"home": h, **_sensors(db, hid)}


@router.post("/homes/{hid}/sensors/check")
def sensors_check(hid: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    _home(db, _org(user), hid)
    run(db, "update eldercare.sensor set last_seen_at=now() where home_id=:h and status<>'offline'", h=hid)
    audit(db, user, MODULE, "sensors_checked", "eldercare.home", hid)
    return sensors(hid, user, db)


@router.post("/homes/{hid}/installer-visit")
def installer_visit(hid: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    h = _home(db, _org(user), hid)
    tid = scalar(db, """insert into core.task (org_id, module, kind, title, priority, patient_id, subject_table, subject_id, due_at)
                        values (:o,'eldercare','installer_visit',:t,'normal',:p,'eldercare.home',:h, now() + interval '1 day') returning id""",
                 o=user.org_id, t=f"Installer visit: {h['address_line']}", p=h["patient_id"], h=hid)
    audit(db, user, MODULE, "installer_visit_booked", "eldercare.home", hid)
    return {"task_id": tid}


# ============================================================================ P06 Routine and limits

@router.get("/homes/{hid}/routine")
def routine(hid: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    h = _home(db, _org(user), hid)
    b = q1(db, "select * from eldercare.routine_baseline where home_id=:h order by computed_at desc limit 1", h=hid)
    avg = q1(db, """select round(avg(active_minutes)) active, round(avg(sleep_hours),1) sleep, count(*) days from eldercare.daily_summary
                    where home_id=:h and day > current_date - 14""", h=hid)
    hourly = q(db, """select extract(hour from occurred_at)::int h, count(*) n from eldercare.sensor_event where home_id=:h
                      and occurred_at > now() - interval '14 days' and kind in ('motion','door_open') group by 1 order by 1""", h=hid)
    curve = [0] * 24
    for r in hourly:
        curve[r["h"]] = r["n"]
    learning = h["status"] == "learning"
    limits = [
        {"key": "inactivity", "label": "No movement in the day", "value": "[LIMIT]", "unit": "minutes", "leads_to": "check_in"},
        {"key": "late_wake", "label": "Not up by", "value": "[LIMIT]", "unit": "after usual", "leads_to": "check_in"},
        {"key": "bathroom", "label": "Long time in bathroom", "value": "[LIMIT]", "unit": "minutes", "leads_to": "alert"},
        {"key": "night_out", "label": "Front door at night", "value": "[LIMIT]", "unit": "", "leads_to": "check_in"},
        {"key": "fall", "label": "Possible fall", "value": "Always", "unit": "", "leads_to": "alert"},
    ]
    return {"home": h, "learning": learning, "learning_day": h["learning_day"], "learning_days": 14, "baseline": b,
            "averages": avg, "activity_curve": curve, "limits": limits, "sensitivity": b["sensitivity"] if b else "normal"}


class RoutineIn(BaseModel):
    usual_wake: str | None = None
    usual_sleep: str | None = None
    inactivity_limit_min: int | None = None
    sensitivity: Literal["low", "normal", "high"] | None = None
    quiet_periods: list[dict] | None = None


@router.put("/homes/{hid}/routine")
def routine_put(hid: uuid.UUID, body: RoutineIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    _home(db, _org(user), hid)
    import json as _json
    old = q1(db, "select * from eldercare.routine_baseline where home_id=:h order by computed_at desc limit 1", h=hid) or {}
    run(db, """insert into eldercare.routine_baseline (home_id, usual_wake, usual_sleep, quiet_periods, inactivity_limit_min, sensitivity, set_by_user_id)
               values (:h, cast(:w as time), cast(:s as time), cast(:q as jsonb), :i, :sen, :u)""", h=hid,
        w=body.usual_wake or (old.get("usual_wake").isoformat() if old.get("usual_wake") else None),
        s=body.usual_sleep or (old.get("usual_sleep").isoformat() if old.get("usual_sleep") else None),
        q=_json.dumps(body.quiet_periods if body.quiet_periods is not None else old.get("quiet_periods", [])),
        i=body.inactivity_limit_min if body.inactivity_limit_min is not None else old.get("inactivity_limit_min"),
        sen=body.sensitivity or old.get("sensitivity", "normal"), u=user.id)
    audit(db, user, MODULE, "limits_saved", "eldercare.home", hid, before={"sensitivity": old.get("sensitivity")}, after=body.model_dump())
    return routine(hid, user, db)


# ============================================================================ P07 People to alert

def _contacts(db, hid):
    rows = q(db, "select id, user_id, full_name, relation, phone, position, reach_by, available_hours from eldercare.contact where home_id=:h order by position", h=hid)
    for r in rows:
        r["is_care_desk"] = (r["relation"] or "").lower() == "care agency"
    # Night gap: hours 23:00–06:59 covered only by the care desk.
    night_ok = any(not r["is_care_desk"] and (r["available_hours"].get("from", "00:00") <= "00:00" and r["available_hours"].get("to", "23:59") >= "23:59") for r in rows)
    return {"items": rows, "night_gap": not night_ok, "night_gap_hours": "23:00–07:00", "notice": NOTICE,
            "sms_fallback": "If the home is offline, alerts go by SMS from the home box."}


@router.get("/homes/{hid}/contacts")
def contacts(hid: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    h = _home(db, _org(user), hid)
    return {"home": h, **_contacts(db, hid)}


class ContactIn(BaseModel):
    full_name: str
    relation: str | None = None
    phone: str | None = None
    reach_by: list[Literal["app", "call", "sms"]] = Field(default_factory=lambda: ["call"])
    available_hours: dict = Field(default_factory=lambda: {"from": "08:00", "to": "22:00"})


def _reorder(db, hid, ids: list[uuid.UUID]):
    rows = q(db, "select id, relation from eldercare.contact where home_id=:h", h=hid)
    known = {r["id"] for r in rows}
    if set(ids) != known:
        raise HTTPException(400, "Send every contact once")
    desk = [r["id"] for r in rows if (r["relation"] or "").lower() == "care agency"]
    order = [i for i in ids if i not in desk] + desk  # care desk stays last
    run(db, "update eldercare.contact set position = position + 100 where home_id=:h", h=hid)
    for pos, cid in enumerate(order, start=1):
        run(db, "update eldercare.contact set position=:p, updated_at=now() where id=:c", p=pos, c=cid)


@router.post("/homes/{hid}/contacts")
def add_contact(hid: uuid.UUID, body: ContactIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    import json as _json
    _home(db, _org(user), hid)
    ids = [r["id"] for r in q(db, "select id from eldercare.contact where home_id=:h order by position", h=hid)]
    run(db, "update eldercare.contact set position = position + 100 where home_id=:h", h=hid)
    cid = scalar(db, """insert into eldercare.contact (home_id, full_name, relation, phone, position, reach_by, available_hours)
                        values (:h,:n,:r,:p,:pos,:rb,cast(:ah as jsonb)) returning id""", h=hid, n=body.full_name, r=body.relation, p=body.phone, pos=1000,
                 rb=body.reach_by, ah=_json.dumps(body.available_hours))
    _reorder(db, hid, ids + [cid])
    audit(db, user, MODULE, "contact_added", "eldercare.contact", cid)
    return contacts(hid, user, db)


class OrderIn(BaseModel):
    contact_ids: list[uuid.UUID]
    home_id: uuid.UUID | None = None


@router.put("/homes/{hid}/contacts/order")
def order_contacts(hid: uuid.UUID, body: OrderIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    _home(db, _org(user), hid)
    _reorder(db, hid, body.contact_ids)
    audit(db, user, MODULE, "contacts_reordered", "eldercare.home", hid, after={"order": [str(i) for i in body.contact_ids]})
    return contacts(hid, user, db)


# ============================================================================ P09 Monthly summary

def _monthly_subject(hid, month: date):
    return uuid.uuid5(uuid.NAMESPACE_URL, f"euphoria:eldercare:{hid}:{month:%Y-%m}")


@router.get("/homes/{hid}/monthly")
def monthly(hid: uuid.UUID, month: str | None = None, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    h = _home(db, _org(user), hid)
    m = date.fromisoformat(month + "-01") if month else (date.today().replace(day=1) - timedelta(days=1)).replace(day=1)
    end = (m + timedelta(days=32)).replace(day=1)
    days = q(db, """select day, active_minutes, sleep_hours, reminders_taken, reminders_missed, alerts_count from eldercare.daily_summary
                    where home_id=:h and day >= :s and day < :e order by day""", h=hid, s=m, e=end)
    baseline_ready = h["baseline_ready_at"].date() if h["baseline_ready_at"] else None
    weeks: dict = {}
    for d in days:
        ws = d["day"] - timedelta(days=d["day"].weekday())
        w = weeks.setdefault(ws, {"week_start": ws, "days": 0, "sleep": 0.0, "active": 0, "taken": 0, "missed": 0, "alerts": 0,
                                  "learning": bool(baseline_ready is None or ws < baseline_ready)})
        w["days"] += 1
        w["sleep"] += float(d["sleep_hours"] or 0)
        w["active"] += d["active_minutes"] or 0
        w["taken"] += d["reminders_taken"] or 0
        w["missed"] += d["reminders_missed"] or 0
        w["alerts"] += d["alerts_count"] or 0
    week_rows = [{**w, "sleep": round(w["sleep"] / w["days"], 1), "active": round(w["active"] / w["days"])} for w in weeks.values()]
    sleep_avg = round(sum(float(d["sleep_hours"] or 0) for d in days) / len(days), 1) if days else None
    taken = sum(d["reminders_taken"] or 0 for d in days)
    missed = sum(d["reminders_missed"] or 0 for d in days)
    alerts_n = sum(d["alerts_count"] or 0 for d in days)
    first = h["resident"].split()[0]
    draft = (f"{first} kept a steady routine in {m:%B}. Average sleep was {sleep_avg} hours a night. "
             f"Medicines were confirmed {taken} times and missed {missed} times. There {'was' if alerts_n == 1 else 'were'} {alerts_n} alert{'s' if alerts_n != 1 else ''}, "
             f"each followed up by the care desk.") if days else None
    draft_bn = (f"{m:%B} মাসে {first}-এর দিন স্বাভাবিক ছিল। গড় ঘুম {sleep_avg} ঘণ্টা। ওষুধ {taken} বার নেওয়া হয়েছে, {missed} বার বাদ গেছে।") if days else None
    appr = q1(db, """select a.decided_at, a.reason, u.full_name by from core.approval a join core.app_user u on u.id=a.decided_by_user_id
                     where a.subject_table='eldercare.monthly_summary' and a.subject_id=:s order by a.decided_at desc limit 1""", s=_monthly_subject(hid, m))
    return {"home": h, "month": m, "days": days, "weeks": week_rows, "sleep_avg": sleep_avg, "taken": taken, "missed": missed, "alerts": alerts_n,
            "draft": draft, "draft_bn": draft_bn, "check_this": ["each followed up by the care desk"], "status": "sent" if appr else "draft", "approval": appr}


class MonthlyIn(BaseModel):
    month: str | None = None
    text: str | None = None


@router.post("/homes/{hid}/monthly/approve", dependencies=[Depends(require("eldercare", "approve"))])
def monthly_approve(hid: uuid.UUID, body: MonthlyIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    data = monthly(hid, body.month, user, db)
    if not data["draft"]:
        raise HTTPException(409, "Nothing to send for that month")
    sid = _monthly_subject(hid, data["month"])
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, reason, decided_by_user_id, decided_as_role)
               values (:o,'eldercare','eldercare.monthly_summary',:s,'released',:r,:u,'care_agency_coordinator')""", o=user.org_id, s=sid, r=body.text or data["draft"], u=user.id)
    for fam in q(db, "select l.user_id from core.patient_app_link l where l.patient_id=:p and l.relation='family'", p=data["home"]["patient_id"]):
        run(db, """insert into core.notification (org_id, user_id, patient_id, channel, title, body, subject_table, subject_id, status, sent_at)
                   values (:o,:u,:p,'push','Monthly summary',:b,'eldercare.home',:h,'sent',now())""", o=user.org_id, u=fam["user_id"], p=data["home"]["patient_id"],
            b=data["draft_bn"], h=hid)
    audit(db, user, MODULE, "monthly_summary_sent", "eldercare.home", hid, after={"month": data["month"].isoformat()})
    return monthly(hid, body.month, user, db)


# ============================================================================ P10 Consent and pauses

@router.get("/homes/{hid}/consent")
def consent(hid: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    h = _home(db, _org(user), hid)
    c = q(db, """select c.id, c.given_by, c.method, c.language, c.wording_shown, c.given_at, c.withdrawn_at, u.full_name recorded_by
                 from core.consent c left join core.app_user u on u.id=c.recorded_by_user_id
                 where c.patient_id=:p and c.purpose='eldercare_monitoring' order by (c.given_by='patient') desc, c.given_at desc""", p=h["patient_id"])
    pauses = q(db, "select id, paused_by, started_at, ends_at, reason from eldercare.pause where home_id=:h order by started_at desc", h=hid)
    now = datetime.now(timezone.utc)
    for p in pauses:
        p["state"] = "active" if p["started_at"] <= now and (p["ends_at"] is None or p["ends_at"] > now) else (
            "ended_early" if (p["reason"] or "").lower().startswith("ended early") else "ended_on_time")
    family = q(db, """select u.full_name, l.relation, l.linked_at from core.patient_app_link l join core.app_user u on u.id=l.user_id
                      where l.patient_id=:p and l.relation<>'self'""", p=h["patient_id"])
    return {"home": h, "consents": c, "current": next((x for x in c if not x["withdrawn_at"]), None), "pauses": pauses, "family": family,
            "withdraw_how": ["Say “stop monitoring” to the speaker", "Call the care desk", "Ask the installer on any visit"]}


class WithdrawIn(BaseModel):
    reason: str = Field(min_length=1)


@router.post("/homes/{hid}/consent/withdraw")
def withdraw(hid: uuid.UUID, body: WithdrawIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    data = consent(hid, user, db)
    cur = data["current"]
    if not cur:
        raise HTTPException(409, "No consent in place")
    run(db, "update core.consent set withdrawn_at=now(), updated_at=now() where id=:c", c=cur["id"])
    run(db, "update eldercare.home set status='paused', updated_at=now() where id=:h", h=hid)
    run(db, "insert into eldercare.pause (home_id, paused_by, reason) values (:h,'resident',:r)", h=hid, r=f"Consent withdrawn: {body.reason}")
    audit(db, user, MODULE, "consent_withdrawn", "core.consent", cur["id"], after={"reason": body.reason})
    return consent(hid, user, db)


# ============================================================================ Family phone (A01–A09)

def _family_home_ids(db, user: CurrentUser) -> list:
    return [r["id"] for r in q(db, """select h.id from eldercare.home h join core.patient_app_link l on l.patient_id=h.resident_patient_id
                                      where l.user_id=:u and h.org_id=:o""", u=user.id, o=user.org_id)]


def _family_home(db, user, home_id: uuid.UUID | None):
    ids = _family_home_ids(db, user)
    if not ids:
        raise HTTPException(404, "No home linked to this account")
    if home_id and home_id not in ids:
        raise HTTPException(404, "Home not found")
    homes = _homes(db, _org(user), [home_id] if home_id else ids)
    return homes[0]


@router.get("/family/homes")
def family_homes(user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    ids = _family_home_ids(db, user)
    return [{"id": h["id"], "resident": h["resident"], "address_line": h["address_line"], "state": h["state"]} for h in (_homes(db, _org(user), ids) if ids else [])]


@router.get("/family/home")
def family_home(home_id: uuid.UUID | None = None, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    h = _family_home(db, user, home_id)
    hid = h["id"]
    sleep = scalar(db, "select sleep_hours from eldercare.daily_summary where home_id=:h and day=current_date - 1", h=hid)
    box = q1(db, "select status, last_seen_at from eldercare.edge_box where home_id=:h", h=hid)
    pause = None
    if h["pause"]:
        pause = {"until": h["pause"]["ends_at"], "by": h["pause"]["paused_by"], "still_on": ["help_button", "medicine_reminders"], "override": False}
    return {"home": {"id": hid, "address_line": h["address_line"]}, "state": h["state"], "resident": h["resident"], "resident_phone": h["phone"],
            "last_activity": h["last_activity"], "sleep_hours": sleep, "reminders_today": _reminders_day(db, hid, date.today()),
            "open_alert": {"id": h["open_alert"]["id"], "kind": h["open_alert"]["kind"]} if h["open_alert"] and h["open_alert"]["kind"] != "device_offline" else None,
            "pause": pause, "offline": {"since": box["last_seen_at"], "sms_fallback": True, "last_sync": box["last_seen_at"]} if h["state"] == "offline" else None,
            "emergency_number": "[PHONE]", "notice": NOTICE}


def _family_alert(db, user, aid):
    a = _alert(db, _org(user), aid)
    if a["home_id"] not in _family_home_ids(db, user):
        raise HTTPException(404, "Alert not found")
    return _alert_detail(db, a)


@router.get("/family/alerts/{aid}")
def family_alert(aid: uuid.UUID, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    a = _family_alert(db, user, aid)
    a["emergency_number"] = "[PHONE]"
    return a


class RespondIn(BaseModel):
    response: Literal["acknowledged", "going", "passed_on"]


@router.post("/family/alerts/{aid}/respond")
def family_respond(aid: uuid.UUID, body: RespondIn, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    a = _family_alert(db, user, aid)
    if a["status"] == "closed":
        raise HTTPException(409, "Alert is closed")
    me = scalar(db, "select id from eldercare.contact where home_id=:h and user_id=:u", h=a["home_id"], u=user.id)
    step = next((s for s in a["steps"] if s["contact_id"] == me), None) if me else None
    if step:
        run(db, "update eldercare.alert_step set response=:r, responded_at=now() where alert_id=:a and step_no=:n", r=body.response, a=aid, n=step["step_no"])
    else:
        run(db, "insert into eldercare.alert_step (alert_id, step_no, contact_id, channel, responded_at, response) values (:a,:n,:c,'app',now(),:r)",
            a=aid, n=len(a["steps"]) + 1, c=me, r=body.response)
    if body.response in ("acknowledged", "going"):
        run(db, "update eldercare.alert set status='acknowledged' where id=:a and status='open'", a=aid)
    audit(db, user, MODULE, f"family_{body.response}", "eldercare.alert", aid)
    return _family_alert(db, user, aid)


@router.get("/family/alerts/{aid}/timeline")
def family_timeline(aid: uuid.UUID, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    a = _family_alert(db, user, aid)
    events = [{"at": a["raised_at"], "kind": "raised", "label": a["kind_label"]}]
    if a["voice_check"] != "not_done":
        events.append({"at": a["raised_at"] + timedelta(seconds=40), "kind": "voice_check", "label": a["voice_check"]})
    for s in a["steps"]:
        events.append({"at": s["sent_at"], "kind": "told", "label": s["full_name"], "channel": s["channel"], "response": s["response"], "responded_at": s["responded_at"]})
    if a["closed_at"]:
        events.append({"at": a["closed_at"], "kind": "closed", "label": a["outcome"], "by": a["closed_by"]})
    return {"alert": {k: a[k] for k in ("id", "kind", "kind_label", "status", "outcome", "outcome_note", "raised_at", "closed_at", "resident")},
            "events": events, "final_step_reached": a["next_contact"] is None}


@router.get("/family/alerts")
def family_alerts(home_id: uuid.UUID | None = None, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    h = _family_home(db, user, home_id)
    rows = q(db, "select id, kind, raised_at, status, outcome from eldercare.alert where home_id=:h order by raised_at desc limit 20", h=h["id"])
    for r in rows:
        r["kind_label"] = KIND_LABEL.get(r["kind"], r["kind"])
    return rows


@router.get("/family/summary/yesterday")
def family_yesterday(home_id: uuid.UUID | None = None, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    h = _family_home(db, user, home_id)
    d = date.today() - timedelta(days=1)
    s = q1(db, "select * from eldercare.daily_summary where home_id=:h and day=:d", h=h["id"], d=d)
    tl = _timeline(db, h["id"], d)
    hourly = [sum(r["hours"][i] for r in tl) for i in range(24)]
    return {"day": d, "resident": h["resident"], "summary": s, "hourly_activity": hourly, "state": "normal" if s and not s["alerts_count"] else "alerts"}


@router.get("/family/medicines")
def family_medicines(home_id: uuid.UUID | None = None, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    h = _family_home(db, user, home_id)
    today = _reminders_day(db, h["id"], date.today())
    now = datetime.now(timezone.utc)
    for r in today:
        if r["status"] == "pending" or r["status"] is None:
            r["status"] = "due"
    hist = q(db, """select e.due_at::date as day, count(*) filter (where e.status='taken') taken, count(*) filter (where e.status='missed') missed
                    from eldercare.reminder_event e join eldercare.medicine_reminder m on m.id=e.medicine_reminder_id
                    where m.home_id=:h and e.due_at::date between current_date - 7 and current_date - 1 group by 1 order by 1""", h=h["id"])
    return {"resident": h["resident"], "today": today, "history": hist, "now": now}


@router.get("/family/contacts")
def family_contacts(home_id: uuid.UUID | None = None, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    h = _family_home(db, user, home_id)
    return {"home_id": h["id"], **_contacts(db, h["id"])}


@router.put("/family/contacts/order")
def family_order(body: OrderIn, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    h = _family_home(db, user, body.home_id)
    _reorder(db, h["id"], body.contact_ids)
    audit(db, user, MODULE, "contacts_reordered_by_family", "eldercare.home", h["id"])
    return {"home_id": h["id"], **_contacts(db, h["id"])}


@router.get("/family/sensors")
def family_sensors(home_id: uuid.UUID | None = None, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    h = _family_home(db, user, home_id)
    return {"home_id": h["id"], "resident": h["resident"], **_sensors(db, h["id"])}
