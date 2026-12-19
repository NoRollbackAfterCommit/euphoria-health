"""Small helpers shared by every module router: time, patient cards, 404s, approvals, tasks, CSV and patient links.

Keep this file short and generic; anything that only one module needs stays in that module.
"""
import csv
import io
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from typing import Any, TypeVar
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.engine import Connection

from .auth import CurrentUser
from .db import run, scalar

IST = ZoneInfo("Asia/Kolkata")
T = TypeVar("T")

# ----------------------------------------------------------------------------- time


def now() -> datetime:
    return datetime.now(UTC)


def today_bounds() -> tuple[datetime, datetime]:
    """Start and end of today in India time."""
    t0 = datetime.now(IST).replace(hour=0, minute=0, second=0, microsecond=0)
    return t0, t0 + timedelta(days=1)


def age(dob: date | None) -> int | None:
    if not dob:
        return None
    today = datetime.now(IST).date()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def minutes_since(ts: datetime | None) -> int | None:
    return int((now() - ts).total_seconds() // 60) if ts else None


def week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())


# ----------------------------------------------------------------------------- patients

# Select list for a patient card; pair with `patient_obj(row)`. Needs `core.patient p` in the query.
PATIENT_COLS = """p.id as patient_id, p.full_name as patient_name, p.mrn, p.phone as patient_phone,
                  date_part('year', age(p.date_of_birth))::int as age, p.sex"""


def patient_obj(r: dict) -> dict:
    return {"id": r["patient_id"], "name": r["patient_name"], "age": r.get("age"), "mrn": r.get("mrn"), "sex": r.get("sex")}


def require_link(db: Connection, user: CurrentUser, patient_id: Any, denied: str = "This person is not linked to you",
                 staff_ok: bool = True) -> None:
    """Patients and family reach only patients linked to them in core.patient_app_link (403 otherwise).
    Staff (when `staff_ok`) reach any patient of their organisation (404 otherwise)."""
    if staff_ok and user.kind == "staff":
        or_404(scalar(db, "select 1 from core.patient where id = :p and org_id = :o", p=str(patient_id), o=user.org_id), "Patient not found")
    elif not scalar(db, "select 1 from core.patient_app_link where user_id = :u and patient_id = :p", u=user.id, p=str(patient_id)):
        raise HTTPException(403, denied)


# ----------------------------------------------------------------------------- lookups


def or_404(row: T, detail: str = "Not found") -> T:
    """`row = or_404(q1(db, ...), "Claim not found")`: the row, or a 404 when the lookup found nothing."""
    if not row:
        raise HTTPException(404, detail)
    return row


# ----------------------------------------------------------------------------- approvals and tasks


def record_approval(db: Connection, user: CurrentUser, module: str, table: str, subject_id: Any, decision: str,
                    reason: str | None = None, role: str | None = None) -> None:
    """One row in core.approval: who decided what, as which role (default: the user's first role).
    Pair it with `audit(...)`; both run in the request's single transaction (get_db), so they commit together."""
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, reason, decided_by_user_id, decided_as_role)
               values (:o, :m, :t, :s, :d, :r, :u, :role)""", o=user.org_id, m=module, t=table, s=str(subject_id), d=decision,
        r=reason, u=user.id, role=role if role is not None else (user.roles[0] if user.roles else None))


def add_task(db: Connection, org_id: Any, module: str, kind: str, title: str, *, detail: str | None = None, priority: str = "normal",
             patient_id: Any = None, encounter_id: Any = None, subject_table: str | None = None, subject_id: Any = None,
             assigned_to_user_id: Any = None, role: str | None = None, role_id: Any = None, due_in: str | None = None,
             due_at: datetime | None = None) -> Any:
    """Open a core.task and return its id. Assign by `role` (a core.role key; the shared role is preferred) or `role_id`.
    Due at `due_at`, or `due_in` from now (a Postgres interval such as '4 hours')."""
    return scalar(db, """insert into core.task (org_id, module, kind, title, detail, priority, patient_id, encounter_id, subject_table,
                                                subject_id, assigned_to_user_id, assigned_role_id, due_at)
                         values (:o, :m, :k, :t, :d, :p, :pt, :e, :st, :s, :au,
                                 coalesce(cast(:rid as uuid), (select id from core.role where key = :role and (org_id is null or org_id = :o) order by org_id nulls first limit 1)),
                                 coalesce(cast(:due_at as timestamptz), now() + cast(:due as interval))) returning id""",
                  o=org_id, m=module, k=kind, t=title, d=detail, p=priority, pt=_s(patient_id), e=_s(encounter_id), st=subject_table,
                  s=_s(subject_id), au=_s(assigned_to_user_id), role=role, rid=_s(role_id), due=due_in, due_at=due_at)


def _s(v: Any) -> str | None:
    return None if v is None else str(v)


# ----------------------------------------------------------------------------- CSV


def csv_response(header: list[str], rows: Iterable[Iterable[Any]], filename: str) -> StreamingResponse:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    w.writerows(rows)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{filename}"'})


def close_tasks(db: Connection, user: CurrentUser, where: str, *, status: str = "done", outcome: str | None = None, **params: Any) -> int:
    """Close the core.task rows matching `where` (SQL over core.task, named params) as done or dismissed by `user`.
    `outcome` replaces the stored outcome when given. Returns the number of tasks closed."""
    return run(db, f"""update core.task set status = :close_status, outcome = coalesce(:close_outcome, outcome), closed_at = now(),
                       closed_by_user_id = :close_user, updated_at = now() where {where}""",
               close_status=status, close_outcome=outcome, close_user=user.id, **params)
