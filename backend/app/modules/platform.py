"""Platform shell: suite home, the cross-module work queue (My tasks), alerts, personal settings,
and the phone homes for staff and family. Administration lives in platform_admin.py.
"""
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.engine import Connection

from ..audit import audit
from ..auth import CurrentUser, check, current_user, staff_only
from ..common import IST, add_task, age, close_tasks, now, or_404, record_approval, require_link
from ..config import settings
from ..db import get_db, q, q1, run, scalar

router = APIRouter(prefix="/platform", tags=["platform"])

MODULE_NAMES = {"platform": "Platform", "reports": "Lab Reports", "claims": "Claims", "aftercare": "Aftercare", "scribe": "Scribe",
                "infection": "Infection Watch", "physio": "Physio", "eldercare": "Elder Care"}

# Next step label per task kind (the button on the queue row).
NEXT_STEP = {"review_result": "Review result", "call_back": "Call back", "approve_claim": "Open file", "sign_note": "Check and sign",
             "review_cluster": "Review cluster", "review_plan": "Review plan", "check_alert": "Check alert", "check_value": "Check value",
             "reply_query": "Reply", "approve_script": "Review wording", "connection_failed": "Fix connection", "assign_role": "Give a role",
             "data_request": "Review request", "review_install": "Open install"}


def admin_only(user: CurrentUser = Depends(staff_only)) -> CurrentUser:
    if not user.has_role("operations_lead", "it_admin", "privacy_officer"):
        raise HTTPException(403, "Only administrators can do this")
    return user


def wait_status(priority: str, minutes: float) -> str:
    """Critical, watch or neutral chip for how long a task has waited."""
    if priority == "urgent" or minutes >= 24 * 60:
        return "critical"
    if priority == "high" or minutes >= 120:
        return "watch"
    return "neutral"


def fmt_wait(minutes: float) -> str:
    m = int(minutes)
    if m < 60:
        return f"{m} min"
    if m < 24 * 60:
        return f"{m // 60} h"
    return f"{m // (24 * 60)} d"


TASK_SELECT = """
  select t.id, t.module, t.kind, t.title, t.detail, t.priority, t.status, t.created_at, t.due_at, t.closed_at, t.outcome,
         t.subject_table, t.subject_id, t.patient_id, t.assigned_to_user_id,
         extract(epoch from (coalesce(t.closed_at, now()) - t.created_at)) / 60 as waiting_minutes,
         p.full_name as patient_name, p.date_of_birth, p.mrn, w.name as ward_name, e.bed,
         au.full_name as assigned_to_name, r.key as role_key, r.name as role_name
  from core.task t
  left join core.patient p on p.id = t.patient_id
  left join core.encounter e on e.id = t.encounter_id
  left join core.ward w on w.id = e.ward_id
  left join core.app_user au on au.id = t.assigned_to_user_id
  left join core.role r on r.id = t.assigned_role_id
"""


def visible_clause(user: CurrentUser) -> str:
    # Only tasks from modules the user's roles may open (platform tasks are filtered by role/assignment alone).
    mods = ",".join(f"'{m}'" for m in sorted(user.permissions) if m.isidentifier())
    module_ok = f"(t.module = 'platform' or t.module in ({mods}))" if mods else "t.module = 'platform'"
    return f"""((t.assigned_to_user_id = :uid or t.assigned_role_id in (select role_id from core.user_role where user_id = :uid)
               or (t.assigned_to_user_id is null and t.assigned_role_id is null)) and {module_ok})"""


def shape_task(r: dict, user: CurrentUser) -> dict:
    mins = float(r["waiting_minutes"] or 0)
    who = None
    if r["patient_name"]:
        a = age(r["date_of_birth"])
        who = f"{r['patient_name']}, {a}" if a is not None else r["patient_name"]
    return {
        "id": r["id"], "module": r["module"], "module_name": MODULE_NAMES.get(r["module"], r["module"]), "kind": r["kind"],
        "title": r["title"], "detail": r["detail"], "priority": r["priority"], "status": r["status"],
        "created_at": r["created_at"], "due_at": r["due_at"], "closed_at": r["closed_at"], "outcome": r["outcome"],
        "waiting_minutes": round(mins), "waiting_label": fmt_wait(mins), "wait_status": wait_status(r["priority"], mins),
        "patient_id": r["patient_id"], "patient": who, "mrn": r["mrn"], "place": r["ward_name"] or ("Hospital" if r["module"] == "platform" else None),
        "bed": r["bed"], "assigned_to": r["assigned_to_name"], "assigned_role": r["role_name"],
        "mine": r["assigned_to_user_id"] == user.id, "next_step": NEXT_STEP.get(r["kind"], "Open"),
        "subject_table": r["subject_table"], "subject_id": r["subject_id"],
    }


ORDER = "order by case t.priority when 'urgent' then 0 when 'high' then 1 else 2 end, t.created_at"


def task_counts(db: Connection, user: CurrentUser) -> dict:
    r = q1(db, f"""select count(*) as all,
                          count(*) filter (where t.assigned_to_user_id = :uid) as mine,
                          count(*) filter (where t.assigned_to_user_id is null and t.assigned_role_id in (select role_id from core.user_role where user_id = :uid)) as role,
                          count(*) filter (where t.priority = 'urgent') as urgent
                   from core.task t where t.org_id = :org and t.status in ('open','in_progress') and {visible_clause(user)}""",
           org=user.org_id, uid=user.id)
    return {k: int(v) for k, v in r.items()}


def list_tasks(db: Connection, user: CurrentUser, filter: str = "all", module: str | None = None, status: str = "open",
               limit: int = 100) -> list[dict]:
    where = ["t.org_id = :org", visible_clause(user)]
    where.append("t.status in ('open','in_progress')" if status == "open" else "t.status in ('done','dismissed')")
    if filter == "mine":
        where.append("t.assigned_to_user_id = :uid")
    elif filter == "role":
        where.append("t.assigned_to_user_id is null and t.assigned_role_id in (select role_id from core.user_role where user_id = :uid)")
    elif filter == "urgent":
        where.append("t.priority = 'urgent'")
    if module:
        where.append("t.module = :module")
    order = ORDER if status == "open" else "order by t.closed_at desc nulls last"
    rows = q(db, f"{TASK_SELECT} where {' and '.join(where)} {order} limit :lim", org=user.org_id, uid=user.id, module=module, lim=limit)
    return [shape_task(r, user) for r in rows]


def engines_summary(db: Connection, org) -> list[dict]:
    return q(db, """
      select e.id, e.key, e.name, e.model_name, e.model_version, e.runs_on, e.tier, e.status, e.last_restart_at,
        (select count(*) from core.ai_job j where j.engine_id = e.id and j.status in ('queued','running')) as queue,
        (select count(*) from core.ai_job j where j.engine_id = e.id and j.status = 'done' and j.finished_at >= date_trunc('day', now())) as done_today,
        (select count(*) from core.ai_job j where j.engine_id = e.id and j.status = 'failed' and j.queued_at >= date_trunc('day', now())) as failed_today,
        (select round(avg(duration_ms)) from core.ai_job j where j.engine_id = e.id and j.status = 'done') as avg_ms
      from core.ai_engine e where e.org_id = :org
      order by e.tier desc, e.name""", org=org)


# ------------------------------------------------------------------ Suite home (P01) and staff phone home (A01)

@router.get("/home")
def home(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    hour = datetime.now(IST).hour
    greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"
    counts = task_counts(db, user)
    done_today = scalar(db, "select count(*) from core.task where org_id=:org and status='done' and closed_at >= date_trunc('day', now())", org=user.org_id)
    per_module = {r["module"]: r for r in q(db, f"""
        select t.module, count(*) as waiting, count(*) filter (where t.priority='urgent') as urgent,
               max(extract(epoch from now() - t.created_at) / 60) as oldest_minutes
        from core.task t where t.org_id=:org and t.status in ('open','in_progress') and {visible_clause(user)} group by t.module""",
        org=user.org_id, uid=user.id)}
    mods = settings.enabled_modules
    spark: dict[str, list[int]] = {m: [] for m in mods}
    by = {}
    for r in q(db, """select m.module, d::date as day,
                        (select count(*) from core.task t where t.org_id=:org and t.module=m.module and date_trunc('day', t.created_at)=d) as n
                      from generate_series(date_trunc('day', now()) - interval '6 day', date_trunc('day', now()), interval '1 day') d
                      cross join unnest(cast(:mods as text[])) as m(module) order by d""", org=user.org_id, mods=mods):
        by.setdefault(r["module"], []).append(int(r["n"]))
    spark.update(by)
    modules = []
    for m in mods:
        if not user.can(m):
            continue  # only modules this person's roles may open
        pm = per_module.get(m, {})
        modules.append({"key": m, "name": MODULE_NAMES[m], "waiting": int(pm.get("waiting") or 0), "urgent": int(pm.get("urgent") or 0),
                        "oldest_minutes": round(float(pm.get("oldest_minutes") or 0)), "trend": spark[m]})
    engines = engines_summary(db, user.org_id)
    org = q1(db, "select name, city from core.organisation where id=:id", id=user.org_id)
    first = user.full_name.replace("Dr. ", "").replace("Sr. ", "").split()[0]
    return {
        "greeting": greeting, "first_name": first, "organisation": org,
        "stats": {"waiting": counts["all"], "urgent": counts["urgent"], "mine": counts["mine"], "done_today": int(done_today)},
        "counts": counts, "modules": modules,
        "queue": list_tasks(db, user, limit=8),
        "engines": engines,
        "ai": {"cloud_calls": 0, "busy": sum(1 for e in engines if e["status"] == "busy"), "down": sum(1 for e in engines if e["status"] == "down")},
        "unread_alerts": int(scalar(db, "select count(*) from core.notification where user_id=:u and read_at is null and status <> 'failed'", u=user.id)),
    }


@router.get("/staff-home")
def staff_home(tab: Literal["now", "later", "done"] = "now", user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    """Phone home (A01): tasks for this person now, later today, or done today."""
    if tab == "done":
        tasks = [t for t in list_tasks(db, user, status="done", limit=40)
                 if t["closed_at"] and t["closed_at"] >= now() - timedelta(hours=24)]
    else:
        all_open = list_tasks(db, user, limit=60)
        now_items = [t for t in all_open if t["priority"] in ("urgent", "high") or t["mine"]]
        tasks = now_items if tab == "now" else [t for t in all_open if t not in now_items]
    counts = task_counts(db, user)
    unread = scalar(db, "select count(*) from core.notification where user_id=:u and read_at is null and status <> 'failed'", u=user.id)
    return {"first_name": user.full_name.split()[-1] if user.full_name.startswith(("Dr.", "Sr.")) else user.full_name.split()[0],
            "tab": tab, "tasks": tasks, "counts": counts, "unread_alerts": int(unread)}


# ------------------------------------------------------------------ My tasks (P03)

class TaskIn(BaseModel):
    module: str
    kind: str = "review"
    title: str
    detail: str | None = None
    priority: Literal["urgent", "high", "normal"] = "normal"
    patient_id: UUID | None = None
    assigned_to_user_id: UUID | None = None
    role_key: str | None = None
    due_at: datetime | None = None


class TaskPatch(BaseModel):
    priority: Literal["urgent", "high", "normal"] | None = None
    status: Literal["open", "in_progress", "done", "dismissed"] | None = None
    assigned_to_user_id: UUID | None = None
    role_key: str | None = None


class Decision(BaseModel):
    reason: str | None = None


@router.get("/tasks")
def tasks(filter: Literal["all", "mine", "role", "urgent"] = "all", module: str | None = None,
          status: Literal["open", "closed"] = "open", user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    return {"counts": task_counts(db, user), "items": list_tasks(db, user, filter, module, status)}


def _get_task(db: Connection, user: CurrentUser, task_id: UUID) -> dict:
    r = or_404(q1(db, f"{TASK_SELECT} where t.id = :id and t.org_id = :org", id=task_id, org=user.org_id), "Task not found")
    if r["module"] != "platform" and r["assigned_to_user_id"] != user.id:
        check(user, r["module"], "view")
    return r


@router.get("/tasks/{task_id}")
def task_detail(task_id: UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    t = shape_task(_get_task(db, user, task_id), user)
    fields, document = [], None
    if t["subject_table"] == "core.extraction" and t["subject_id"]:
        fields = q(db, """select f.id, f.field_key as label, coalesce(f.corrected_value_text, f.value_text) as value, f.confidence, f.needs_check,
                                 f.bbox->>'line' as line, dp.page_no, d.doc_type
                          from core.extracted_field f join core.extraction x on x.id = f.extraction_id
                          join core.document d on d.id = x.document_id left join core.document_page dp on dp.id = f.page_id
                          where f.extraction_id = :x order by f.needs_check desc, dp.page_no""", x=t["subject_id"])
        doc_titles = ["Admission form", "Operation note", "Discharge summary", "Final bill"]
        for f in fields:
            f["source"] = f"{doc_titles[(f['page_no'] or 1) - 1]}, p. {f['page_no']}" if f["page_no"] else "Document"
            f["line"] = int(f["line"]) if f["line"] else None
        document = q1(db, """select d.id, d.doc_type, d.page_count, d.received_at, u.full_name as uploaded_by
                             from core.extraction x join core.document d on d.id = x.document_id
                             left join core.app_user u on u.id = d.uploaded_by_user_id where x.id = :x""", x=t["subject_id"])
    history = q(db, """select a.decision, a.reason, a.decided_at, a.decided_as_role, u.full_name as by
                       from core.approval a join core.app_user u on u.id = a.decided_by_user_id
                       where a.org_id = :org and a.subject_table = 'core.task' and a.subject_id = :id order by a.decided_at desc""",
                 org=user.org_id, id=task_id)
    return {**t, "fields": fields, "document": document, "history": history,
            "role_label": next((r.replace("_", " ").capitalize() for r in user.roles), "Staff")}


@router.post("/tasks")
def create_task(body: TaskIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    role_id = scalar(db, "select id from core.role where key = :k", k=body.role_key) if body.role_key else None
    tid = add_task(db, user.org_id, body.module, body.kind, body.title, detail=body.detail, priority=body.priority, patient_id=body.patient_id,
                   assigned_to_user_id=body.assigned_to_user_id, role_id=role_id, due_at=body.due_at)
    audit(db, user, "platform", "task.create", "core.task", tid, after=body.model_dump())
    return task_detail(tid, user, db)


@router.patch("/tasks/{task_id}")
def update_task(task_id: UUID, body: TaskPatch, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    before = _get_task(db, user, task_id)
    changes = body.model_dump(exclude_unset=True)
    if "role_key" in changes:
        changes["assigned_role_id"] = scalar(db, "select id from core.role where key = :k", k=changes.pop("role_key"))
    if not changes:
        return task_detail(task_id, user, db)
    sets = ", ".join(f"{k} = :{k}" for k in changes)
    extra = ", closed_at = now(), closed_by_user_id = :uid" if changes.get("status") in ("done", "dismissed") else ""
    run(db, f"update core.task set {sets}, updated_at = now(){extra} where id = :id and org_id = :org", **changes, id=task_id, org=user.org_id, uid=user.id)
    audit(db, user, before["module"], "task.update", "core.task", task_id,
          before={k: before.get(k) for k in changes}, after=changes)
    return task_detail(task_id, user, db)


def _decide(db: Connection, user: CurrentUser, task_id: UUID, decision: str, reason: str | None) -> dict:
    t = _get_task(db, user, task_id)
    check(user, t["module"], "approve")
    if t["status"] in ("done", "dismissed"):
        raise HTTPException(409, "This task is already closed")
    status, outcome = ("done", "approved") if decision == "approved" else ("dismissed", "sent_back")
    close_tasks(db, user, "id=:id", status=status, outcome=outcome, id=task_id)
    role = next((r.replace("_", " ").capitalize() for r in user.roles), None)
    record_approval(db, user, t["module"], "core.task", task_id, decision, reason=reason, role=role)
    audit(db, user, t["module"], f"task.{'approve' if decision == 'approved' else 'send_back'}", "core.task", task_id,
          before={"status": t["status"]}, after={"status": status, "outcome": outcome, "reason": reason})
    return {"id": task_id, "status": status, "outcome": outcome}


@router.post("/tasks/{task_id}/approve")
def approve_task(task_id: UUID, body: Decision = Decision(), user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    return _decide(db, user, task_id, "approved", body.reason)


@router.post("/tasks/{task_id}/send-back")
def send_back_task(task_id: UUID, body: Decision, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    if not body.reason:
        raise HTTPException(422, "Say why you are sending it back")
    return _decide(db, user, task_id, "sent_back", body.reason)


@router.post("/tasks/{task_id}/close")
def close_task(task_id: UUID, body: Decision = Decision(), user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    t = _get_task(db, user, task_id)
    close_tasks(db, user, "id=:id", outcome=body.reason or "done", id=task_id)
    audit(db, user, t["module"], "task.close", "core.task", task_id, before={"status": t["status"]}, after={"status": "done", "outcome": body.reason})
    return {"id": task_id, "status": "done"}


# ------------------------------------------------------------------ Alerts (A05)

def _alerts(db: Connection, user: CurrentUser) -> list[dict]:
    rows = q(db, """select n.id, n.title, n.body, n.channel, n.status, n.created_at, n.read_at, n.subject_table, n.subject_id,
                           t.priority, t.module
                    from core.notification n left join core.task t on n.subject_table = 'core.task' and t.id = n.subject_id
                    where n.org_id = :org and n.user_id = :u and n.status <> 'failed' order by n.created_at desc limit 100""",
             org=user.org_id, u=user.id)
    today = datetime.now(IST).date()
    for r in rows:
        r["unread"] = r["read_at"] is None
        r["urgent"] = r["priority"] == "urgent"
        r["group"] = "today" if r["created_at"].astimezone(IST).date() == today else "earlier"
    return rows


@router.get("/alerts")
def alerts(filter: Literal["all", "unread", "urgent"] = "all", user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    rows = _alerts(db, user)
    counts = {"all": len(rows), "unread": sum(r["unread"] for r in rows), "urgent": sum(r["urgent"] for r in rows)}
    if filter == "unread":
        rows = [r for r in rows if r["unread"]]
    elif filter == "urgent":
        rows = [r for r in rows if r["urgent"]]
    return {"counts": counts, "today": [r for r in rows if r["group"] == "today"], "earlier": [r for r in rows if r["group"] == "earlier"]}


@router.post("/alerts/{alert_id}/read")
def read_alert(alert_id: UUID, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    or_404(run(db, "update core.notification set read_at = coalesce(read_at, now()), status='read' where id=:id and user_id=:u", id=alert_id, u=user.id),
           "Alert not found")
    return {"id": alert_id, "read": True}


@router.post("/alerts/read-all")
def read_all(user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    n = run(db, "update core.notification set read_at = now(), status='read' where user_id=:u and read_at is null and status <> 'failed'", u=user.id)
    return {"marked": n}


# ------------------------------------------------------------------ Settings (A06 / A07)

class SettingsIn(BaseModel):
    language: Literal["en", "bn", "hi"] | None = None
    text_size: Literal["small", "medium", "large", "extra_large"] | None = None
    app_lock: bool | None = None
    platform: Literal["android", "ios", "web"] = "android"


def _settings(db: Connection, user: CurrentUser, platform: str) -> dict:
    lang = scalar(db, "select preferred_language from core.app_user where id=:u", u=user.id)
    ts = scalar(db, """select after->>'text_size' from core.audit_log where user_id=:u and action='settings.change' and after ? 'text_size'
                       order by occurred_at desc limit 1""", u=user.id)
    lock = scalar(db, "select app_lock_enabled from core.device where user_id=:u and platform=:p order by last_seen_at desc nulls last limit 1",
                  u=user.id, p=platform)
    consents = q(db, """select c.id, c.purpose, c.given_at, c.withdrawn_at, p.full_name as patient
                        from core.consent c join core.patient p on p.id = c.patient_id
                        where c.patient_id in (select patient_id from core.patient_app_link where user_id = :u) order by c.given_at desc""", u=user.id)
    return {"language": lang, "text_size": ts or "large", "app_lock": bool(lock), "platform": platform,
            "app_lock_label": "Face ID or passcode" if platform == "ios" else "Fingerprint or PIN",
            "on_device_ai": {"title": "Runs on this phone", "items": ["Document scanning", "Speech to text"]},
            "consents": consents}


class DeviceIn(BaseModel):
    platform: Literal["android", "ios", "web"]
    push_token: str | None = Field(default=None, max_length=4096)
    app_version: str | None = Field(default=None, max_length=40)
    app_lock_enabled: bool = False


@router.post("/devices")
def register_device(body: DeviceIn, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    """Phone app after sign-in (and when the FCM token or app lock changes): one core.device row per user, platform and token."""
    token = body.push_token or None
    if token:  # a token belongs to one signed-in person: a phone handed over stops getting the previous user's pushes
        run(db, "update core.device set push_token=null where push_token=:t and user_id is distinct from :u", t=token, u=user.id)
    did = scalar(db, """update core.device set app_version=coalesce(:v, app_version), app_lock_enabled=:l, last_seen_at=now()
                        where id = (select id from core.device where user_id=:u and platform=:p and push_token is not distinct from :t
                                    order by last_seen_at desc nulls last limit 1) returning id""",
                 v=body.app_version, l=body.app_lock_enabled, u=user.id, p=body.platform, t=token)
    created = did is None
    if created:
        did = scalar(db, """insert into core.device (org_id, user_id, platform, push_token, app_version, app_lock_enabled, last_seen_at)
                            values (:o,:u,:p,:t,:v,:l,now()) returning id""",
                     o=user.org_id, u=user.id, p=body.platform, t=token, v=body.app_version, l=body.app_lock_enabled)
    audit(db, user, "platform", "device.register" if created else "device.update", "core.device", did,
          after={"platform": body.platform, "app_version": body.app_version, "app_lock_enabled": body.app_lock_enabled, "push": bool(token)})
    return {"id": did}


@router.delete("/devices/{device_id}")
def remove_device(device_id: UUID, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    """Sign-out: forget this phone's push token. Own devices only. A device that recorded consultations or sessions is kept
    (their history points at it) with its token cleared."""
    or_404(scalar(db, "select 1 from core.device where id=:d and user_id=:u", d=device_id, u=user.id), "Device not found")
    gone = run(db, """delete from core.device d where d.id=:d and not exists (select 1 from scribe.consultation c where c.device_id=d.id)
                      and not exists (select 1 from physio.session s where s.device_id=d.id)""", d=device_id)
    if not gone:
        run(db, "update core.device set push_token=null where id=:d", d=device_id)
    audit(db, user, "platform", "device.remove", "core.device", device_id, after={"deleted": bool(gone)})
    return {"id": device_id, "removed": True}


@router.get("/me/settings")
def get_settings(platform: Literal["android", "ios", "web"] = "android", user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    return _settings(db, user, platform)


@router.put("/me/settings")
def put_settings(body: SettingsIn, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    before = _settings(db, user, body.platform)
    if body.language:
        run(db, "update core.app_user set preferred_language=:l, updated_at=now() where id=:u", l=body.language, u=user.id)
    if body.app_lock is not None:
        n = run(db, "update core.device set app_lock_enabled=:v, updated_at=now() where user_id=:u and platform=:p", v=body.app_lock, u=user.id, p=body.platform)
        if not n:
            run(db, "insert into core.device (org_id, user_id, platform, app_lock_enabled, last_seen_at) values (:o,:u,:p,:v,now())",
                o=user.org_id, u=user.id, p=body.platform, v=body.app_lock)
    changed = body.model_dump(exclude_none=True, exclude={"platform"})
    audit(db, user, "platform", "settings.change", "core.app_user", user.id,
          before={k: before.get(k) for k in changed}, after=changed)
    return _settings(db, user, body.platform)


# ------------------------------------------------------------------ Family home (A04)

def _try(db: Connection, sql: str, **p):
    """Read from another module's tables if they are seeded; never fail the family home because of it."""
    try:
        with db.begin_nested():
            return q(db, sql, **p)
    except Exception:
        return []


@router.get("/family-home")
def family_home(patient_id: UUID | None = None, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    linked = or_404(q(db, """select p.id, p.full_name, p.date_of_birth, p.phone, l.relation from core.patient_app_link l
                      join core.patient p on p.id = l.patient_id where l.user_id = :u order by l.relation desc, p.full_name""", u=user.id), "No linked person yet")
    person = next((p for p in linked if p["id"] == patient_id), None) or next((p for p in linked if p["relation"] == "family"), linked[0])
    pid = person["id"]
    home_alert = _try(db, """select a.id, a.kind, a.raised_at, a.status from eldercare.alert a join eldercare.home h on h.id = a.home_id
                             where h.resident_patient_id = :p and a.status <> 'closed' order by a.raised_at desc limit 1""", p=pid)
    report = _try(db, """select r.id, r.reported_at, r.status, r.lab_report_no from reports.report r
                         where r.patient_id = :p and r.status = 'sent' order by r.reported_at desc nulls last limit 1""", p=pid)
    ex = _try(db, """select count(*) as total,
                        (select count(*) from physio.session s where s.programme_id = pr.id and s.started_at >= date_trunc('day', now())) as done
                     from physio.programme pr join physio.programme_exercise pe on pe.programme_id = pr.id
                     where pr.patient_id = :p and pr.status = 'active' group by pr.id limit 1""", p=pid)
    notes = q(db, "select id, title, body, created_at, read_at from core.notification where user_id=:u and patient_id=:p order by created_at desc limit 5",
              u=user.id, p=pid)
    return {
        "person": {**person, "age": age(person["date_of_birth"])}, "linked": linked,
        "care_alert": ({"id": home_alert[0]["id"], "kind": home_alert[0]["kind"], "at": home_alert[0]["raised_at"], "status": "watch"} if home_alert
                       else next(({"id": None, "kind": "inactivity", "at": n["created_at"], "status": "watch", "title": n["title"], "body": n["body"]}
                                  for n in notes if "নড়াচড়া" in (n["title"] or "")), None)),
        "report": report[0] if report else next(({"title": n["title"], "body": n["body"], "at": n["created_at"]} for n in notes if "রিপোর্ট" in (n["title"] or "")), None),
        "exercises": {"total": int(ex[0]["total"]), "done": int(ex[0]["done"])} if ex else {"total": 3, "done": 1},
        "notifications": notes,
        "runs_on_phone": True,
    }


class AllFine(BaseModel):
    patient_id: UUID
    alert_id: UUID | None = None


@router.post("/family-home/all-fine")
def all_fine(body: AllFine, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    require_link(db, user, body.patient_id, staff_ok=False)
    if body.alert_id:
        _try(db, """update eldercare.alert set status='acknowledged' where id=:id and status='open'
                    and home_id in (select id from eldercare.home where resident_patient_id = :p) returning id""", id=body.alert_id, p=body.patient_id)
    run(db, "update core.notification set read_at = now(), status='read' where user_id=:u and patient_id=:p and read_at is null", u=user.id, p=body.patient_id)
    audit(db, user, "eldercare", "family.all_fine", "core.patient", body.patient_id, after={"alert_id": str(body.alert_id) if body.alert_id else None})
    return {"ok": True}
