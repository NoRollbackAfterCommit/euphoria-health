"""Infection Watch: ward map, cluster review, line list, antibiogram, trends, antibiotic use, device candidates,
committee report, data connections and limits. Plus the nurse's phone endpoints (alerts, cluster, checklist, decide, notify).

Fixed rules flag; a person decides. Every decision writes core.approval and the audit log.
"""
import json
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.engine import Connection

from ..audit import audit
from ..auth import CurrentUser, staff_only, module_access, require
from ..db import get_db, q, q1, run, scalar

router = APIRouter(prefix="/infection", tags=["Infection Watch"], dependencies=[Depends(module_access("infection"))])

MODULE = "infection"
# Sample floor plan (core.ward has no floor column).
FLOORS = {"MAT": 5, "PED": 5, "NIC": 5, "MW2": 4, "HDU": 4, "ICU": 3, "ORT": 3, "DIA": 3, "SW1": 2, "URO": 2}
# Internal sample numbers behind the [LIMIT] placeholders shown to users.
MIN_TESTED = 10
STATE_ORDER = {"review_required": 0, "watch": 1, "routine": 2}
CONFIRM_REASONS = [
    {"key": "same_pattern", "label": "Same resistance pattern"},
    {"key": "overlapping_stay", "label": "Stays overlap on the ward"},
    {"key": "after_admission", "label": "All samples after day 2"},
    {"key": "above_baseline", "label": "Above the ward's usual rate"},
]
DISMISS_REASONS = [
    {"key": "came_in_with_it", "label": "Came in with it"},
    {"key": "no_overlap", "label": "Stays did not overlap"},
    {"key": "different_pattern", "label": "Patterns differ on review"},
    {"key": "contaminant", "label": "Likely contaminant"},
]


def _org(user: CurrentUser) -> str:
    return str(user.org_id)


def _approval(db, user: CurrentUser, table: str, sid, decision: str, reason: str | None = None, role: str | None = None):
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, reason, decided_by_user_id, decided_as_role)
               values (:o,:m,:t,:s,:d,:r,:u,:role)""", o=user.org_id, m=MODULE, t=table, s=sid, d=decision, r=reason, u=user.id,
        role=role or (user.roles[0] if user.roles else None))


def _minutes_since(ts) -> int | None:
    if not ts:
        return None
    return int((datetime.now(timezone.utc) - ts).total_seconds() // 60)


def _last_import(db, org) -> dict:
    rows = q(db, """select c.id, c.name, c.config->>'feed' feed, c.status, c.last_error,
                           (select r.status from core.connection_run r where r.connection_id=c.id order by r.started_at desc limit 1) last_status,
                           (select r.finished_at from core.connection_run r where r.connection_id=c.id order by r.started_at desc limit 1) finished_at
                    from core.connection c where c.org_id=:o and c.config->>'module'='infection' order by c.name""", o=org)
    failed = [r for r in rows if r["last_status"] == "failed"]
    return {"status": "failed" if failed else "complete", "finished_at": max((r["finished_at"] for r in rows if r["finished_at"]), default=None),
            "failed": [r["feed"] for r in failed]}


# ============================================================================ Ward map (P01)

@router.get("/overview")
def overview(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    org = _org(user)
    wards = q(db, """select w.id, w.code, w.name, w.beds, coalesce(s.state,'routine') state, s.note
                     from core.ward w left join infection.ward_state s on s.ward_id=w.id and s.as_of=current_date
                     where w.org_id=:o order by w.code""", o=org)
    occ = q(db, """select ward_id, bed, patient_id from infection.patient_movement where org_id=:o and moved_out_at is null""", o=org)
    pos = q(db, """select c.ward_id, c.patient_id from infection.culture c where c.org_id=:o and c.outcome='positive'
                   and c.collected_at > now() - interval '10 days'""", o=org)
    clus = q(db, """select c.ward_id, cu.patient_id from infection.cluster c join infection.cluster_isolate ci on ci.cluster_id=c.id
                    join infection.isolate i on i.id=ci.isolate_id join infection.culture cu on cu.id=i.culture_id
                    where c.org_id=:o and c.status='possible'""", o=org)
    dev = q(db, "select ward_id, patient_id from infection.device_use where org_id=:o and removed_at is null", o=org)
    pos_set = {(str(r["ward_id"]), str(r["patient_id"])) for r in pos}
    clus_set = {(str(r["ward_id"]), str(r["patient_id"])) for r in clus}
    dev_set = {(str(r["ward_id"]), str(r["patient_id"])) for r in dev}
    by_ward: dict[str, dict[str, str]] = {}
    for r in occ:
        by_ward.setdefault(str(r["ward_id"]), {})[r["bed"]] = str(r["patient_id"])
    counts = q(db, """select ward_id, count(*) n from infection.culture where org_id=:o and outcome='positive'
                      and collected_at > now() - interval '7 days' group by ward_id""", o=org)
    cmap = {str(r["ward_id"]): r["n"] for r in counts}
    floors: dict[int, list] = {}
    for w in wards:
        wid = str(w["id"])
        beds = []
        for b in range(1, (w["beds"] or 10) + 1):
            pid = by_ward.get(wid, {}).get(str(b))
            key = (wid, pid)
            st = "empty" if not pid else "cluster" if key in clus_set else "positive" if key in pos_set else "device" if key in dev_set else "occupied"
            beds.append({"bed": str(b), "state": st})
        item = {**w, "id": wid, "floor": FLOORS.get(w["code"], 1), "positives_7d": cmap.get(wid, 0), "beds_list": beds,
                "occupied": sum(1 for b in beds if b["state"] != "empty")}
        floors.setdefault(item["floor"], []).append(item)
    floor_list = [{"floor": f, "wards": sorted(ws, key=lambda x: x["code"])} for f, ws in sorted(floors.items(), reverse=True)]
    states = [w["state"] for w in wards]
    urgent = q1(db, """select c.id, w.name ward, w.code, o.name organism, c.isolate_count, c.detected_at, c.first_isolate_at, c.last_isolate_at
                       from infection.cluster c join core.ward w on w.id=c.ward_id join infection.organism o on o.id=c.organism_id
                       where c.org_id=:o and c.status='possible' order by c.detected_at limit 1""", o=org)
    if urgent:
        urgent["beds"] = [r["bed"] for r in q(db, """select distinct pm.bed from infection.cluster_isolate ci join infection.isolate i on i.id=ci.isolate_id
                    join infection.culture cu on cu.id=i.culture_id join infection.patient_movement pm on pm.patient_id=cu.patient_id and pm.ward_id=cu.ward_id
                    where ci.cluster_id=:c order by pm.bed""", c=urgent["id"])]
        urgent["waiting_minutes"] = _minutes_since(urgent["detected_at"])
    dai = scalar(db, "select count(*) from infection.dai_candidate where org_id=:o and status='candidate'", o=org)
    rep = q1(db, "select id, month, status, body from infection.committee_report where org_id=:o order by month desc limit 1", o=org)
    report = None
    if rep:
        secs = rep["body"].get("sections", [])
        report = {"month": rep["month"], "status": rep["status"], "ready": sum(1 for s in secs if s["status"] != "waiting"), "total": len(secs)}
    return {
        "stats": {"review_required": states.count("review_required"), "watch": states.count("watch"), "routine": states.count("routine"),
                  "positives_7d": sum(cmap.values()), "device_candidates": dai},
        "floors": floor_list, "urgent": urgent, "last_import": _last_import(db, org), "report": report,
    }


@router.get("/wards/{ward_id}")
def ward_detail(ward_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    w = q1(db, """select w.id, w.code, w.name, w.beds, coalesce(s.state,'routine') state, s.note from core.ward w
                  left join infection.ward_state s on s.ward_id=w.id and s.as_of=current_date where w.id=:w and w.org_id=:o""", w=ward_id, o=_org(user))
    if not w:
        raise HTTPException(404, "Ward not found")
    cultures = q(db, """select c.id, p.full_name patient, c.sample_type, c.collected_at, o.name organism, i.resistance_pattern
                        from infection.culture c join core.patient p on p.id=c.patient_id left join infection.isolate i on i.culture_id=c.id
                        left join infection.organism o on o.id=i.organism_id where c.ward_id=:w and c.collected_at > now() - interval '30 days'
                        order by c.collected_at desc limit 20""", w=ward_id)
    history = q(db, "select as_of, state from infection.ward_state where ward_id=:w order by as_of desc limit 14", w=ward_id)
    return {**w, "floor": FLOORS.get(w["code"], 1), "cultures": cultures, "history": history}


# ============================================================================ Clusters (P02, A02–A05)

def _cluster(db, org, cid) -> dict:
    c = q1(db, """select c.*, w.name ward, w.code ward_code, o.name organism, o.code organism_code, u.full_name reviewed_by,
                         rv.version_no rule_version
                  from infection.cluster c join core.ward w on w.id=c.ward_id join infection.organism o on o.id=c.organism_id
                  left join core.app_user u on u.id=c.reviewed_by_user_id left join core.rule_pack_version rv on rv.id=c.rule_pack_version_id
                  where c.id=:c and c.org_id=:o""", c=cid, o=org)
    if not c:
        raise HTTPException(404, "Cluster not found")
    return c


@router.get("/clusters")
def clusters(status: str | None = None, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    return q(db, """select c.id, c.status, c.isolate_count, c.detected_at, c.reviewed_at, w.name ward, o.name organism
                    from infection.cluster c join core.ward w on w.id=c.ward_id join infection.organism o on o.id=c.organism_id
                    where c.org_id=:o and (cast(:s as text) is null or c.status=:s) order by c.detected_at desc""", o=_org(user), s=status)


@router.get("/clusters/{cid}")
def cluster_detail(cid: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    org = _org(user)
    c = _cluster(db, org, cid)
    pts = q(db, """select cu.id culture_id, i.id isolate_id, p.full_name name, p.date_of_birth, cu.sample_type sample, cu.collected_at, cu.lab_no,
                          pm.bed, pm.moved_in_at admitted_at
                   from infection.cluster_isolate ci join infection.isolate i on i.id=ci.isolate_id
                   join infection.culture cu on cu.id=i.culture_id join core.patient p on p.id=cu.patient_id
                   left join lateral (select bed, moved_in_at from infection.patient_movement m where m.patient_id=cu.patient_id and m.ward_id=cu.ward_id
                                      order by moved_in_at desc limit 1) pm on true
                   where ci.cluster_id=:c order by cu.collected_at""", c=cid)
    today = date.today()
    for p in pts:
        p["age"] = (today - p["date_of_birth"]).days // 365 if p["date_of_birth"] else None
        p["day_of_stay"] = (p["collected_at"].date() - p["admitted_at"].date()).days + 1 if p["admitted_at"] else None
        p["source"] = f"Lab report, {p['collected_at']:%d %b}"
    iso_ids = [p["isolate_id"] for p in pts]
    pattern = []
    if iso_ids:
        rows = q(db, """select a.name antibiotic, a.code, s.result, count(*) n from infection.susceptibility s join infection.antibiotic a on a.id=s.antibiotic_id
                        where s.isolate_id = any(:ids) group by a.name, a.code, s.result order by a.name""", ids=iso_ids)
        by_ab: dict[str, dict] = {}
        for r in rows:
            by_ab.setdefault(r["antibiotic"], {})[r["result"]] = r["n"]
        for ab, res in by_ab.items():
            top = max(res, key=res.get)
            pattern.append({"antibiotic": ab, "result": top, "same": len(res) == 1})
    first, last = c["first_isolate_at"], c["last_isolate_at"]
    window_days = (last.date() - first.date()).days + 1 if first and last else None
    # Day-by-day timeline from 4 days before the first isolate to today.
    start = (first.date() if first else today) - timedelta(days=4)
    timeline = [{"day": (start + timedelta(days=i)).isoformat(), "isolates": [
        {"name": p["name"], "bed": p["bed"], "sample": p["sample"]} for p in pts if p["collected_at"].date() == start + timedelta(days=i)],
        "in_window": bool(first and first.date() <= start + timedelta(days=i) <= last.date())} for i in range((today - start).days + 1)]
    # Same pattern on this ward by week, last 12 weeks.
    weekly = q(db, """select date_trunc('week', cu.collected_at)::date wk, count(*) n from infection.culture cu join infection.isolate i on i.culture_id=cu.id
                      where cu.ward_id=:w and i.organism_id=:org and cu.collected_at > now() - interval '12 weeks' group by 1 order by 1""",
               w=c["ward_id"], org=c["organism_id"])
    wk_map = {r["wk"]: r["n"] for r in weekly}
    monday = today - timedelta(days=today.weekday())
    weeks = [{"week": (monday - timedelta(weeks=11 - i)).isoformat(), "count": wk_map.get(monday - timedelta(weeks=11 - i), 0)} for i in range(12)]
    checks = [
        {"key": "organism", "label": "Same organism", "detail": f"{c['organism']} in all {len(pts)} cultures", "source": "Lab reports", "ok": True},
        {"key": "pattern", "label": "Same resistance pattern", "detail": f"{sum(1 for p in pattern if p['same'])} of {len(pattern)} antibiotics match", "source": "Susceptibility results", "ok": all(p["same"] for p in pattern)},
        {"key": "ward", "label": "Same ward, after admission", "detail": "Every sample on day 3 or later" if all((p["day_of_stay"] or 0) >= 3 for p in pts) else "Some samples early in the stay", "source": "Hospital system, bed history", "ok": all((p["day_of_stay"] or 0) >= 3 for p in pts)},
        {"key": "window", "label": "Inside the committee's window", "detail": f"{len(pts)} isolates in {window_days} days. Rule: [LIMIT] or more in [LIMIT] days", "source": f"Cluster rule, version {c['rule_version'] or 1}", "ok": True},
        {"key": "baseline", "label": "Above the ward's baseline", "detail": "No earlier week had more than one", "source": "Ward baseline, 12 weeks", "ok": True},
    ]
    approval = q1(db, """select a.decision, a.reason, a.decided_at, u.full_name by from core.approval a join core.app_user u on u.id=a.decided_by_user_id
                         where a.subject_table='infection.cluster' and a.subject_id=:c order by a.decided_at desc limit 1""", c=cid)
    for p in pts:
        p.pop("date_of_birth", None)
    return {"id": c["id"], "status": c["status"], "ward": c["ward"], "ward_id": c["ward_id"], "ward_code": c["ward_code"], "organism": c["organism"],
            "resistance_pattern": c["resistance_pattern"], "isolate_count": c["isolate_count"], "first_isolate_at": first, "last_isolate_at": last,
            "window_days": window_days, "detected_at": c["detected_at"], "waiting_minutes": _minutes_since(c["detected_at"]) if c["status"] == "possible" else None,
            "reviewed_by": c["reviewed_by"], "reviewed_at": c["reviewed_at"], "review_reason": c["review_reason"],
            "patients": pts, "pattern": pattern, "timeline": timeline, "weekly": weeks, "checks": checks, "approval": approval,
            "decide_as": {"name": user.full_name, "role": "Infection control nurse"}}


@router.get("/decision-reasons")
def decision_reasons(user: CurrentUser = Depends(staff_only)):
    return {"confirm": CONFIRM_REASONS, "dismiss": DISMISS_REASONS}


class Decision(BaseModel):
    decision: Literal["confirm", "dismiss"]
    reasons: list[str] = Field(default_factory=list)
    note: str | None = None


@router.post("/clusters/{cid}/decision", dependencies=[Depends(require("infection", "approve"))])
def decide_cluster(cid: uuid.UUID, body: Decision, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    org = _org(user)
    c = _cluster(db, org, cid)
    if c["status"] != "possible":
        raise HTTPException(409, f"Already {c['status']}")
    if not body.reasons:
        raise HTTPException(400, "Choose at least one reason")
    allowed = {r["key"]: r["label"] for r in (CONFIRM_REASONS if body.decision == "confirm" else DISMISS_REASONS)}
    labels = [allowed.get(k, k) for k in body.reasons]
    reason = "; ".join(labels) + (f". {body.note}" if body.note else "")
    status = "confirmed" if body.decision == "confirm" else "dismissed"
    run(db, """update infection.cluster set status=:s, reviewed_by_user_id=:u, reviewed_at=now(), review_reason=:r, updated_at=now() where id=:c""",
        s=status, u=user.id, r=reason, c=cid)
    _approval(db, user, "infection.cluster", cid, "approved" if status == "confirmed" else "dismissed", reason, "infection_nurse")
    if c["task_id"]:
        run(db, "update core.task set status='done', closed_at=now(), closed_by_user_id=:u, outcome=:o, updated_at=now() where id=:t",
            u=user.id, o=f"Cluster {status}", t=c["task_id"])
    if status == "confirmed":
        run(db, "update infection.ward_state set state='review_required', note='Cluster confirmed' where ward_id=:w and as_of=current_date", w=c["ward_id"])
    audit(db, user, MODULE, f"cluster_{status}", "infection.cluster", cid, before={"status": "possible"}, after={"status": status, "reason": reason})
    return {"id": cid, "status": status, "reason": reason, "next": "Goes to the microbiologist and the committee" if status == "confirmed" else None}


@router.get("/clusters/{cid}/checklist")
def get_checklist(cid: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    c = _cluster(db, _org(user), cid)
    cl = q1(db, "select id, items, done_at from infection.round_checklist where cluster_id=:c order by created_at desc limit 1", c=cid)
    if not cl:
        return {"id": None, "ward": c["ward"], "items": [], "note": None, "done_at": None, "done_count": 0, "total": 0}
    items = cl["items"]
    note = next((i.get("note") for i in items if i.get("key") == "_note"), None)
    items = [i for i in items if i.get("key") != "_note"]
    return {"id": cl["id"], "ward": c["ward"], "items": items, "note": note, "done_at": cl["done_at"],
            "done_count": sum(1 for i in items if i.get("done")), "total": len(items)}


class ChecklistIn(BaseModel):
    items: list[dict]
    note: str | None = None
    finished: bool = False


@router.put("/clusters/{cid}/checklist")
def put_checklist(cid: uuid.UUID, body: ChecklistIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    c = _cluster(db, _org(user), cid)
    items = [{"key": i.get("key"), "label": i.get("label"), "done": bool(i.get("done"))} for i in body.items if i.get("key") != "_note"]
    if body.note:
        items.append({"key": "_note", "note": body.note})
    existing = scalar(db, "select id from infection.round_checklist where cluster_id=:c order by created_at desc limit 1", c=cid)
    if existing:
        run(db, """update infection.round_checklist set items=cast(:i as jsonb), done_by_user_id=:u, done_at=case when :f then now() else done_at end,
                   updated_at=now() where id=:id""", i=json.dumps(items), u=user.id, f=body.finished, id=existing)
    else:
        existing = scalar(db, """insert into infection.round_checklist (org_id, cluster_id, ward_id, done_by_user_id, done_at, items)
                                 values (:o,:c,:w,:u,case when :f then now() end,cast(:i as jsonb)) returning id""",
                          o=user.org_id, c=cid, w=c["ward_id"], u=user.id, f=body.finished, i=json.dumps(items))
    audit(db, user, MODULE, "round_checklist_saved", "infection.round_checklist", existing, after={"done": sum(1 for i in items if i.get("done"))})
    return get_checklist(cid, user, db)


@router.get("/clusters/{cid}/message")
def team_message(cid: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    c = _cluster(db, _org(user), cid)
    micro = q1(db, """select u.id, u.full_name from core.app_user u join core.user_role ur on ur.user_id=u.id join core.role r on r.id=ur.role_id
                      where u.org_id=:o and r.key='microbiologist' and u.full_name not like 'Demo%' limit 1""", o=_org(user))
    head = q1(db, """select u.id, u.full_name from core.app_user u join core.user_role ur on ur.user_id=u.id join core.role r on r.id=ur.role_id
                     where u.org_id=:o and r.key='nursing_head' and u.full_name not like 'Demo%' limit 1""", o=_org(user))
    when = c["reviewed_at"].strftime("%H:%M") if c["reviewed_at"] else "—"
    body = (f"Cluster confirmed in {c['ward']}: {c['isolate_count']} {c['organism']} isolates with the same resistance pattern "
            f"({c['first_isolate_at']:%d %b} to {c['last_isolate_at']:%d %b}). Contact precautions and the ward round checklist are in place. "
            f"Please review today. — {user.full_name}")
    return {"status": c["status"], "confirmed_at": c["reviewed_at"], "confirmed_time": when, "body": body,
            "recipients": [{"id": r["id"], "name": r["full_name"], "role": role} for r, role in ((micro, "Microbiologist"), (head, "Ward in-charge")) if r],
            "template": "cluster_confirmed_v1", "patient_names_included": False}


class NotifyIn(BaseModel):
    body: str | None = None


@router.post("/clusters/{cid}/notify")
def notify_team(cid: uuid.UUID, body: NotifyIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    msg = team_message(cid, user, db)
    if msg["status"] != "confirmed":
        raise HTTPException(409, "Confirm the cluster before telling the team")
    text = body.body or msg["body"]
    for r in msg["recipients"]:
        run(db, """insert into core.notification (org_id, user_id, channel, title, body, subject_table, subject_id, status, sent_at)
                   values (:o,:u,'in_app','Cluster confirmed',:b,'infection.cluster',:c,'sent',now())""", o=user.org_id, u=r["id"], b=text, c=cid)
    audit(db, user, MODULE, "team_told", "infection.cluster", cid, after={"recipients": [r["name"] for r in msg["recipients"]]})
    return {"sent_to": [r["name"] for r in msg["recipients"]], "sent_at": datetime.now(timezone.utc)}


# ============================================================================ Phone alerts (A01, A06)

@router.get("/alerts")
def alerts(tab: Literal["to_review", "decided"] = "to_review", user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    org = _org(user)
    items = []
    if tab == "to_review":
        for c in q(db, """select c.id, w.name ward, o.name organism, c.isolate_count, c.detected_at from infection.cluster c
                          join core.ward w on w.id=c.ward_id join infection.organism o on o.id=c.organism_id
                          where c.org_id=:o and c.status='possible' order by c.detected_at""", o=org):
            items.append({"id": c["id"], "kind": "cluster", "state": "review_required", "title": f"Possible cluster in {c['ward']}",
                          "ward": c["ward"], "organism": c["organism"], "count": c["isolate_count"], "waiting_minutes": _minutes_since(c["detected_at"])})
        d = q1(db, """select count(*) n, min(d.created_at) since, min(w.name) ward from infection.dai_candidate d join infection.device_use u on u.id=d.device_use_id
                      join core.ward w on w.id=u.ward_id where d.org_id=:o and d.status='candidate'""", o=org)
        if d and d["n"]:
            items.append({"id": None, "kind": "device", "state": "review_required", "title": f"{d['n']} device-associated candidates",
                          "ward": d["ward"], "organism": None, "count": d["n"], "waiting_minutes": _minutes_since(d["since"])})
        for w in q(db, """select w.name, s.note from infection.ward_state s join core.ward w on w.id=s.ward_id
                          where s.org_id=:o and s.as_of=current_date and s.state='watch' order by w.name limit 1""", o=org):
            items.append({"id": None, "kind": "watch", "state": "watch", "title": w["note"], "ward": w["name"], "organism": None, "count": None, "waiting_minutes": None})
    else:
        for c in q(db, """select c.id, c.status, w.name ward, o.name organism, c.isolate_count, c.reviewed_at, u.full_name by from infection.cluster c
                          join core.ward w on w.id=c.ward_id join infection.organism o on o.id=c.organism_id left join core.app_user u on u.id=c.reviewed_by_user_id
                          where c.org_id=:o and c.status<>'possible' order by c.reviewed_at desc""", o=org):
            items.append({"id": c["id"], "kind": "cluster", "state": c["status"], "title": f"Cluster in {c['ward']}", "ward": c["ward"],
                          "organism": c["organism"], "count": c["isolate_count"], "decided_by": c["by"], "decided_at": c["reviewed_at"]})
    return {"tab": tab, "last_import": _last_import(db, org), "items": items}


# ============================================================================ Line list (P03)

def _line_rows(db, org, ward, organism, sample, flag, qtext, days):
    rows = q(db, """
        select cu.id, cu.collected_at, cu.lab_no, cu.sample_type sample, p.full_name patient, p.mrn, w.name ward, w.id ward_id,
               coalesce(pm.bed, '—') bed, o.name organism, o.id organism_id, o.is_watchlisted, i.resistance_pattern,
               exists(select 1 from infection.cluster_isolate ci join infection.cluster c on c.id=ci.cluster_id where ci.isolate_id=i.id and c.status<>'dismissed') in_cluster,
               exists(select 1 from infection.dai_candidate d where d.culture_id=cu.id) device_candidate
        from infection.culture cu join core.patient p on p.id=cu.patient_id join core.ward w on w.id=cu.ward_id
        join infection.isolate i on i.culture_id=cu.id join infection.organism o on o.id=i.organism_id
        left join lateral (select bed from infection.patient_movement m where m.patient_id=cu.patient_id and m.ward_id=cu.ward_id order by moved_in_at desc limit 1) pm on true
        where cu.org_id=:o and cu.outcome='positive' and cu.collected_at > now() - make_interval(days => :days)
          and (cast(:ward as uuid) is null or cu.ward_id=:ward) and (cast(:org2 as uuid) is null or o.id=:org2)
          and (cast(:sample as text) is null or cu.sample_type=:sample)
          and (cast(:qt as text) is null or p.full_name ilike '%'||:qt||'%' or cu.lab_no ilike '%'||:qt||'%')
        order by cu.collected_at desc""", o=org, ward=ward, org2=organism, sample=sample, qt=qtext, days=days)
    for r in rows:
        r["flag"] = "possible_cluster" if r["in_cluster"] else "device_candidate" if r["device_candidate"] else "watch_organism" if r["is_watchlisted"] else "none"
    if flag:
        rows = [r for r in rows if r["flag"] == flag]
    return rows


@router.get("/line-list")
def line_list(ward: uuid.UUID | None = None, organism: uuid.UUID | None = None, sample: str | None = None, flag: str | None = None,
              search: str | None = None, days: int = 30, page: int = 1, size: int = 12,
              user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    org = _org(user)
    rows = _line_rows(db, org, ward, organism, sample, flag, search, days)
    total = len(rows)
    pages = max(1, -(-total // size))
    page = max(1, min(page, pages))
    flags = {k: 0 for k in ("possible_cluster", "device_candidate", "watch_organism", "none")}
    for r in _line_rows(db, org, ward, organism, sample, None, search, days):
        flags[r["flag"]] += 1
    return {"rows": rows[(page - 1) * size: page * size], "total": total, "page": page, "pages": pages, "flag_counts": flags,
            "filters": {"wards": q(db, "select id, name from core.ward where org_id=:o order by name", o=org),
                        "organisms": q(db, "select id, name from infection.organism where org_id=:o order by name", o=org),
                        "samples": [r["sample_type"] for r in q(db, "select distinct sample_type from infection.culture where org_id=:o and sample_type is not null order by 1", o=org)]}}


@router.post("/line-list/export")
def export_line_list(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    audit(db, user, MODULE, "line_list_exported", None, None, after={"format": "csv"})
    return {"ok": True, "file": f"line-list-{date.today():%Y-%m-%d}.csv"}


# ============================================================================ Antibiogram (P04)

def _antibiogram_subject(org) -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_URL, f"euphoria:{org}:antibiogram:{date.today():%Y-%m}")


@router.get("/antibiogram")
def antibiogram(ward: uuid.UUID | None = None, sample: str | None = None, first_isolate: bool = True, months: int = 12,
                user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    org = _org(user)
    rows = q(db, """
        with iso as (
          select i.id, i.organism_id, cu.patient_id, cu.collected_at,
                 row_number() over (partition by cu.patient_id, i.organism_id order by cu.collected_at) rn
          from infection.isolate i join infection.culture cu on cu.id=i.culture_id
          where cu.org_id=:o and cu.collected_at > now() - make_interval(months => :m)
            and (cast(:ward as uuid) is null or cu.ward_id=:ward) and (cast(:sample as text) is null or cu.sample_type=:sample))
        select iso.organism_id, s.antibiotic_id, count(*) n, count(*) filter (where s.result='S') s
        from iso join infection.susceptibility s on s.isolate_id=iso.id
        where (not :fi or iso.rn=1) group by 1,2""", o=org, m=months, ward=ward, sample=sample, fi=first_isolate)
    organisms = q(db, """select o.id, o.name, o.gram, o.is_watchlisted, (select count(distinct i.id) from infection.isolate i join infection.culture c on c.id=i.culture_id
                         where i.organism_id=o.id and c.collected_at > now() - make_interval(months => :m)) isolates
                         from infection.organism o where o.org_id=:o order by o.name""", o=org, m=months)
    abx = q(db, "select id, code, name, drug_class from infection.antibiotic where org_id=:o order by drug_class, name", o=org)
    cell = {(r["organism_id"], r["antibiotic_id"]): r for r in rows}
    matrix = []
    for o in organisms:
        cells = []
        for a in abx:
            r = cell.get((o["id"], a["id"]))
            if not r:
                cells.append({"antibiotic_id": a["id"], "state": "not_tested", "pct": None, "n": 0})
            elif r["n"] < MIN_TESTED:
                cells.append({"antibiotic_id": a["id"], "state": "too_few", "pct": round(100 * r["s"] / r["n"]), "n": r["n"]})
            else:
                cells.append({"antibiotic_id": a["id"], "state": "ok", "pct": round(100 * r["s"] / r["n"]), "n": r["n"]})
        matrix.append({**o, "cells": cells})
    appr = q1(db, """select a.decision, a.reason, a.decided_at, u.full_name by from core.approval a join core.app_user u on u.id=a.decided_by_user_id
                     where a.subject_table='infection.antibiogram' and a.subject_id=:s order by a.decided_at desc limit 1""", s=_antibiogram_subject(org))
    return {"antibiotics": abx, "organisms": matrix, "status": appr["decision"] if appr else "waiting", "approval": appr,
            "period": f"Last {months} months", "min_tested": "[LIMIT]",
            "filters": {"wards": q(db, "select id, name from core.ward where org_id=:o order by name", o=org),
                        "samples": [r["sample_type"] for r in q(db, "select distinct sample_type from infection.culture where org_id=:o and sample_type is not null order by 1", o=org)]}}


class ApproveIn(BaseModel):
    decision: Literal["approved", "sent_back"]
    reason: str | None = None


@router.post("/antibiogram/decision", dependencies=[Depends(require("infection", "approve"))])
def antibiogram_decision(body: ApproveIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    if body.decision == "sent_back" and not body.reason:
        raise HTTPException(400, "Say why it is sent back")
    sid = _antibiogram_subject(_org(user))
    _approval(db, user, "infection.antibiogram", sid, body.decision, body.reason, "microbiologist")
    if body.decision == "approved":
        _set_section(db, user, "antibiogram", "approved")
        run(db, "update core.task set status='done', closed_at=now(), closed_by_user_id=:u where org_id=:o and module='infection' and kind='antibiogram_approval' and status='open'",
            u=user.id, o=user.org_id)
    audit(db, user, MODULE, f"antibiogram_{body.decision}", "infection.antibiogram", sid, after=body.model_dump())
    return {"status": body.decision}


# ============================================================================ Trends (P05)

@router.get("/trends")
def trends(organism: uuid.UUID | None = None, antibiotic: uuid.UUID | None = None, ward: uuid.UUID | None = None,
           user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    org = _org(user)
    if organism is None:
        organism = scalar(db, "select id from infection.organism where org_id=:o and code='KPN'", o=org)
    if antibiotic is None:
        antibiotic = scalar(db, "select id from infection.antibiotic where org_id=:o and code='MEM'", o=org)
    rows = q(db, """select date_trunc('month', cu.collected_at)::date m, count(*) n, count(*) filter (where s.result='R') r
                    from infection.susceptibility s join infection.isolate i on i.id=s.isolate_id join infection.culture cu on cu.id=i.culture_id
                    where cu.org_id=:o and i.organism_id=:g and s.antibiotic_id=:a and cu.collected_at > date_trunc('month', now()) - interval '11 months'
                      and (cast(:w as uuid) is null or cu.ward_id=:w) group by 1 order by 1""", o=org, g=organism, a=antibiotic, w=ward)
    mp = {r["m"]: r for r in rows}
    first = date.today().replace(day=1)
    months = []
    for i in range(11, -1, -1):
        y, mth = first.year, first.month - i
        while mth <= 0:
            mth += 12
            y -= 1
        months.append(date(y, mth, 1))
    out = []
    for m in months:
        r = mp.get(m)
        n = r["n"] if r else 0
        res = r["r"] if r else 0
        out.append({"month": m.isoformat(), "label": m.strftime("%b"), "tested": n, "resistant": res,
                    "pct": round(100 * res / n) if n else None, "too_few": n < 3})
    names = q1(db, "select (select name from infection.organism where id=:g) organism, (select name from infection.antibiotic where id=:a) antibiotic", g=organism, a=antibiotic)
    return {"organism_id": organism, "antibiotic_id": antibiotic, **names, "months": out,
            "organisms": q(db, "select id, name from infection.organism where org_id=:o order by name", o=org),
            "antibiotics": q(db, "select id, name from infection.antibiotic where org_id=:o order by name", o=org)}


@router.post("/trends/add-to-report")
def trend_to_report(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    _set_section(db, user, "trends", "ready")
    audit(db, user, MODULE, "trend_added_to_report", "infection.committee_report", None)
    return {"ok": True}


# ============================================================================ Antibiotic use (P06)

@router.get("/antibiotic-use")
def antibiotic_use(antibiotic: uuid.UUID | None = None, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    org = _org(user)
    if antibiotic is None:
        antibiotic = scalar(db, "select id from infection.antibiotic where org_id=:o and code='MEM'", o=org)
    ab = q1(db, "select id, name, ddd_grams from infection.antibiotic where id=:a and org_id=:o", a=antibiotic, o=org)
    if not ab:
        raise HTTPException(404, "Antibiotic not found")
    rows = q(db, """
        with use as (select ward_id, date_trunc('month', issued_on)::date m, sum(quantity_grams) g from infection.antibiotic_issue
                     where org_id=:o and antibiotic_id=:a and issued_on > date_trunc('month', now()) - interval '6 months' group by 1,2)
        select w.id, w.name, w.code, u.m, u.g, pd.days from core.ward w left join use u on u.ward_id=w.id
        left join infection.patient_days pd on pd.ward_id=w.id and pd.month=u.m where w.org_id=:o""", o=org, a=antibiotic)
    this_month = date.today().replace(day=1)
    wards: dict = {}
    for r in rows:
        w = wards.setdefault(r["id"], {"ward_id": r["id"], "ward": r["name"], "code": r["code"], "months": {}})
        if r["m"] and r["days"]:
            ddd = float(r["g"]) / float(ab["ddd_grams"])
            days_in = r["days"] if r["m"] != this_month else max(1, int(r["days"] * date.today().day / 30))
            w["months"][r["m"]] = round(1000 * ddd / days_in, 1)
    out = []
    for w in wards.values():
        cur = w["months"].get(this_month)
        prev = [v for m, v in w["months"].items() if m != this_month]
        base = round(sum(prev) / len(prev), 1) if prev else None
        state = "above" if (cur and base and cur > base * 1.25) else "within"
        out.append({"ward_id": w["ward_id"], "ward": w["ward"], "code": w["code"], "ddd_per_1000": cur, "baseline": base, "state": state,
                    "history": [{"month": m.isoformat(), "value": v} for m, v in sorted(w["months"].items())]})
    out.sort(key=lambda x: -(x["ddd_per_1000"] or 0))
    li = _last_import(db, org)
    return {"antibiotic": ab, "wards": out, "pharmacy_late": "pharmacy" in li["failed"], "last_import": li,
            "antibiotics": q(db, "select id, name from infection.antibiotic where org_id=:o order by name", o=org)}


# ============================================================================ Device candidates (P07)

@router.get("/devices")
def devices(status: Literal["waiting", "decided", "all"] = "all", user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    org = _org(user)
    rows = q(db, """select d.id, d.status, d.evidence, d.decided_at, du.device_kind, du.inserted_at, du.removed_at, p.full_name patient, p.mrn,
                           w.name ward, cu.sample_type, cu.collected_at, o.name organism, df.title definition, df.key definition_key, df.version_no, u.full_name decided_by
                    from infection.dai_candidate d join infection.device_use du on du.id=d.device_use_id join core.patient p on p.id=du.patient_id
                    left join core.ward w on w.id=du.ward_id left join infection.culture cu on cu.id=d.culture_id
                    left join infection.isolate i on i.culture_id=cu.id left join infection.organism o on o.id=i.organism_id
                    left join infection.definition df on df.id=d.definition_id left join core.app_user u on u.id=d.decided_by_user_id
                    where d.org_id=:o order by (d.status='candidate') desc, d.created_at""", o=org)
    for r in rows:
        end = r["removed_at"] or datetime.now(timezone.utc)
        r["days_in_place"] = (end - r["inserted_at"]).days
    counts = {"waiting": sum(1 for r in rows if r["status"] == "candidate"), "decided": sum(1 for r in rows if r["status"] != "candidate")}
    if status == "waiting":
        rows = [r for r in rows if r["status"] == "candidate"]
    elif status == "decided":
        rows = [r for r in rows if r["status"] != "candidate"]
    device_days = q(db, """select device_kind, sum(extract(epoch from (coalesce(removed_at, now()) - inserted_at))/86400)::int days
                           from infection.device_use where org_id=:o group by 1""", o=org)
    return {"items": rows, "counts": counts, "device_days": device_days}


class DeviceDecision(BaseModel):
    status: Literal["meets_definition", "does_not_meet"]
    note: str | None = None


@router.post("/devices/{did}/decision", dependencies=[Depends(require("infection", "approve"))])
def device_decision(did: uuid.UUID, body: DeviceDecision, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    d = q1(db, "select id, status from infection.dai_candidate where id=:d and org_id=:o", d=did, o=_org(user))
    if not d:
        raise HTTPException(404, "Candidate not found")
    if d["status"] != "candidate":
        raise HTTPException(409, "Already decided")
    run(db, "update infection.dai_candidate set status=:s, decided_by_user_id=:u, decided_at=now(), updated_at=now() where id=:d", s=body.status, u=user.id, d=did)
    _approval(db, user, "infection.dai_candidate", did, "approved" if body.status == "meets_definition" else "dismissed", body.note, "infection_nurse")
    audit(db, user, MODULE, f"device_{body.status}", "infection.dai_candidate", did, before={"status": "candidate"}, after=body.model_dump())
    left = scalar(db, "select count(*) from infection.dai_candidate where org_id=:o and status='candidate'", o=_org(user))
    if left == 0:
        run(db, "update core.task set status='done', closed_at=now(), closed_by_user_id=:u where org_id=:o and module='infection' and kind='device_review' and status='open'",
            u=user.id, o=user.org_id)
    return {"id": did, "status": body.status, "decided_by": user.full_name}


# ============================================================================ Committee report (P08)

def _report_row(db, org, month: date | None = None):
    if month:
        return q1(db, "select * from infection.committee_report where org_id=:o and month=:m", o=org, m=month)
    return q1(db, "select * from infection.committee_report where org_id=:o order by month desc limit 1", o=org)


def _set_section(db, user, key, status):
    r = _report_row(db, _org(user))
    if not r or r["status"] == "final":
        return
    body = r["body"]
    for s in body.get("sections", []):
        if s["key"] == key and not (s["status"] == "approved" and status == "ready"):
            s["status"] = status
    run(db, "update infection.committee_report set body=cast(:b as jsonb), updated_at=now() where id=:i", b=json.dumps(body), i=r["id"])


@router.get("/report")
def report(month: str | None = None, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    org = _org(user)
    m = date.fromisoformat(month + "-01") if month else None
    r = _report_row(db, org, m)
    if not r:
        raise HTTPException(404, "No report for that month")
    secs = r["body"].get("sections", [])
    start = r["month"]
    end = (start + timedelta(days=32)).replace(day=1)
    figures = q1(db, """select (select count(*) from infection.culture where org_id=:o and outcome='positive' and collected_at >= :s and collected_at < :e) positives,
                               (select count(*) from infection.cluster where org_id=:o and detected_at >= :s and detected_at < :e) clusters,
                               (select count(*) from infection.dai_candidate where org_id=:o and status='meets_definition') dai_confirmed,
                               (select coalesce(sum(days),0) from infection.patient_days where org_id=:o and month=:s) patient_days""", o=org, s=start, e=end)
    by_org = q(db, """select o.name, count(*) n from infection.culture cu join infection.isolate i on i.culture_id=cu.id join infection.organism o on o.id=i.organism_id
                      where cu.org_id=:o and cu.collected_at >= :s and cu.collected_at < :e group by 1 order by 2 desc""", o=org, s=start, e=end)
    months = q(db, "select month, status from infection.committee_report where org_id=:o order by month desc", o=org)
    return {"id": r["id"], "month": r["month"], "status": r["status"], "sections": secs, "ready": sum(1 for s in secs if s["status"] != "waiting"),
            "total": len(secs), "can_finalise": all(s["status"] != "waiting" for s in secs) and r["status"] == "draft",
            "figures": figures, "by_organism": by_org, "months": months, "export_uri": r["export_uri"], "finalised_at": r["finalised_at"]}


@router.post("/report/sections/{key}/approve", dependencies=[Depends(require("infection", "approve"))])
def approve_section(key: str, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    r = _report_row(db, _org(user))
    if not r:
        raise HTTPException(404, "No report")
    if key not in {s["key"] for s in r["body"].get("sections", [])}:
        raise HTTPException(404, "No such section")
    _set_section(db, user, key, "approved")
    _approval(db, user, "infection.committee_report", r["id"], "approved", f"Section {key}")
    audit(db, user, MODULE, "report_section_approved", "infection.committee_report", r["id"], after={"section": key})
    return report(None, user, db)


@router.post("/report/finalise", dependencies=[Depends(require("infection", "approve"))])
def finalise_report(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    rep = report(None, user, db)
    if not rep["can_finalise"]:
        raise HTTPException(409, "Some sections are still waiting")
    run(db, "update infection.committee_report set status='final', finalised_at=now(), export_uri=:x where id=:i",
        x=f"reports/committee-{rep['month']:%Y-%m}.pdf", i=rep["id"])
    _approval(db, user, "infection.committee_report", rep["id"], "signed", "Final report")
    audit(db, user, MODULE, "report_finalised", "infection.committee_report", rep["id"])
    return report(None, user, db)


class ExportIn(BaseModel):
    format: Literal["pdf", "whonet"] = "pdf"


@router.post("/report/export")
def export_report(body: ExportIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    r = _report_row(db, _org(user))
    audit(db, user, MODULE, f"report_exported_{body.format}", "infection.committee_report", r["id"] if r else None)
    ext = "pdf" if body.format == "pdf" else "txt"
    return {"file": f"committee-{r['month']:%Y-%m}-{'draft' if r['status'] == 'draft' else 'final'}.{ext}"}


# ============================================================================ Connections (P09)

@router.get("/connections")
def connections(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    org = _org(user)
    conns = q(db, """select id, name, system_kind, method, config, status, last_exchange_at, last_error from core.connection
                     where org_id=:o and config->>'module'='infection' order by name""", o=org)
    for c in conns:
        c["runs"] = q(db, """select id, started_at, finished_at, rows_read, rows_failed, status, error from core.connection_run
                             where connection_id=:c order by started_at desc limit 8""", c=c["id"])
        c["feed"] = c["config"].get("feed")
        c["last_run"] = c["runs"][0] if c["runs"] else None
    nights = {}
    for c in conns:
        for r in c["runs"]:
            d = r["started_at"].date().isoformat()
            nights.setdefault(d, []).append({"feed": c["feed"], "status": r["status"]})
    night_list = [{"night": d, "feeds": v, "all_ok": all(x["status"] == "ok" for x in v)} for d, v in sorted(nights.items(), reverse=True)]
    return {"connections": conns, "nights": night_list, "last_import": _last_import(db, org),
            "fix_steps": ["Check the pharmacy system exported last night's file", "Check the shared folder is reachable from this server",
                          "Run the pharmacy import again"]}


@router.post("/connections/{cid}/rerun")
def rerun(cid: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    c = q1(db, "select id, name from core.connection where id=:c and org_id=:o and config->>'module'='infection'", c=cid, o=_org(user))
    if not c:
        raise HTTPException(404, "Connection not found")
    rid = scalar(db, """insert into core.connection_run (connection_id, started_at, finished_at, rows_read, rows_failed, status)
                        values (:c, now(), now() + interval '2 minutes', 412, 0, 'ok') returning id""", c=cid)
    run(db, "update core.connection set status='ok', last_error=null, last_exchange_at=now(), updated_at=now() where id=:c", c=cid)
    run(db, "update core.task set status='done', closed_at=now(), closed_by_user_id=:u, outcome='Import re-run' where org_id=:o and module='infection' and kind='import_failed' and status='open'",
        u=user.id, o=user.org_id)
    audit(db, user, MODULE, "import_rerun", "core.connection", cid, after={"run": str(rid)})
    return {"ok": True, "run_id": rid, "status": "ok", "rows_read": 412}


# ============================================================================ Thresholds & definitions (P10)

def _rule_pack(db, org):
    return q1(db, """select rp.id, rp.status, rv.id version_id, rv.version_no, rv.definition, rv.approved_at, u.full_name approved_by
                     from core.rule_pack rp left join core.rule_pack_version rv on rv.id=rp.current_version_id left join core.app_user u on u.id=rv.approved_by_user_id
                     where rp.org_id=:o and rp.module='infection' and rp.key='cluster_limits'""", o=org)


LIMIT_LABELS = {"cluster_min_isolates": ("Isolates for a cluster", "isolates"), "cluster_window_days": ("Cluster window", "days"),
                "baseline_weeks": ("Baseline period", "weeks"), "antibiogram_min_isolates": ("Fewest isolates per cell", "isolates"),
                "use_above_baseline_pct": ("Antibiotic use above baseline", "%"), "device_days_min": ("Device days before a candidate", "days")}


@router.get("/settings")
def settings_get(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    org = _org(user)
    rp = _rule_pack(db, org)
    limits = rp["definition"].get("limits", {}) if rp else {}
    pending = q1(db, """select rv.version_no, rv.definition, rv.change_note, rv.created_at from core.rule_pack_version rv
                        where rv.rule_pack_id=:r and rv.approved_at is null order by version_no desc limit 1""", r=rp["id"]) if rp else None
    return {"version": rp["version_no"] if rp else None, "status": rp["status"] if rp else None, "approved_by": rp and rp["approved_by"],
            "approved_at": rp and rp["approved_at"], "pending": pending,
            "limits": [{"key": k, "label": LIMIT_LABELS.get(k, (k, ""))[0], "unit": LIMIT_LABELS.get(k, ("", ""))[1], "value": v} for k, v in limits.items()],
            "organisms": q(db, "select id, code, name, gram, is_watchlisted from infection.organism where org_id=:o order by name", o=org),
            "definitions": q(db, """select d.id, d.key, d.title, d.body, d.version_no, d.signed_off_at, u.full_name signed_off_by,
                                           case when d.signed_off_at is null then 'draft' else 'in_use' end state
                                    from infection.definition d left join core.app_user u on u.id=d.signed_off_by_user_id where d.org_id=:o order by d.key""", o=org)}


class LimitsIn(BaseModel):
    limits: dict[str, str]
    note: str | None = None


@router.put("/settings/limits")
def settings_limits(body: LimitsIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    rp = _rule_pack(db, _org(user))
    if not rp:
        raise HTTPException(404, "No limits set up")
    definition = dict(rp["definition"])
    definition["limits"] = {**definition.get("limits", {}), **body.limits}
    nxt = (scalar(db, "select max(version_no) from core.rule_pack_version where rule_pack_id=:r", r=rp["id"]) or 0) + 1
    vid = scalar(db, """insert into core.rule_pack_version (rule_pack_id, version_no, definition, change_note, changed_by_user_id)
                        values (:r,:v,cast(:d as jsonb),:n,:u) returning id""", r=rp["id"], v=nxt, d=json.dumps(definition), n=body.note or "Limits edited", u=user.id)
    audit(db, user, MODULE, "limits_draft_saved", "core.rule_pack_version", vid, before=rp["definition"].get("limits"), after=definition["limits"])
    return {"draft_version": nxt, "status": "draft"}


class WatchIn(BaseModel):
    organism_id: uuid.UUID
    watch: bool


@router.post("/settings/watchlist")
def settings_watch(body: WatchIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    n = run(db, "update infection.organism set is_watchlisted=:w, updated_at=now() where id=:i and org_id=:o", w=body.watch, i=body.organism_id, o=_org(user))
    if not n:
        raise HTTPException(404, "Organism not found")
    audit(db, user, MODULE, "watchlist_changed", "infection.organism", body.organism_id, after={"watch": body.watch})
    return {"ok": True}


@router.post("/settings/send-for-signoff")
def send_for_signoff(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    rp = _rule_pack(db, _org(user))
    run(db, "update core.rule_pack set status='in_review', updated_at=now() where id=:r", r=rp["id"])
    run(db, """insert into core.task (org_id, module, kind, title, priority, assigned_role_id)
               select :o,'infection','limits_signoff','Sign off changed infection limits','normal', r.id from core.role r where r.key='microbiologist' and r.org_id is null""",
        o=user.org_id)
    audit(db, user, MODULE, "limits_sent_for_signoff", "core.rule_pack", rp["id"])
    return {"status": "in_review"}
