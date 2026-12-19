"""Platform administration: users and roles, rule packs and templates, audit log, local AI and system,
consent and privacy, connections. Every change is scoped to the user's organisation and audited.
"""
import csv
import io
import json
from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.engine import Connection

from ..audit import audit
from ..auth import CurrentUser, staff_only, module_access, require
from ..db import get_db, q, q1, run, scalar
from .platform import MODULE_NAMES, admin_only, engines_summary

router = APIRouter(prefix="/platform", tags=["platform admin"], dependencies=[Depends(module_access("platform"))])
ALL_MODULES = ["platform", "reports", "claims", "aftercare", "scribe", "infection", "physio", "eldercare"]


# ================================================================== Users and roles (P04)

class InviteIn(BaseModel):
    full_name: str
    phone: str | None = None
    email: str | None = None
    role_keys: list[str] = []
    language: Literal["en", "bn", "hi"] = "en"


class UserPatch(BaseModel):
    full_name: str | None = None
    phone: str | None = None
    email: str | None = None
    status: Literal["active", "suspended", "invited"] | None = None
    role_keys: list[str] | None = None
    reason: str | None = None


class PermissionsIn(BaseModel):
    # module -> "none" | "view" | "approve"
    access: dict[str, Literal["none", "view", "approve"]]


def _user_row(db: Connection, org, uid) -> dict | None:
    rows = _users(db, org, user_id=uid)
    return rows[0] if rows else None


def _users(db: Connection, org, status: str | None = None, search: str | None = None, user_id=None) -> list[dict]:
    where = ["u.org_id = :org", "u.kind = 'staff'"]
    if status and status != "all":
        where.append("u.status = :status")
    if search:
        where.append("(u.full_name ilike :s or u.phone ilike :s or u.email ilike :s)")
    if user_id:
        where.append("u.id = :uid")
    return q(db, f"""
      select u.id, u.full_name, u.phone, u.email, u.status, u.last_sign_in_at, u.created_at, u.preferred_language,
             coalesce(json_agg(json_build_object('key', r.key, 'name', r.name) order by r.name) filter (where r.id is not null), '[]') as roles
      from core.app_user u left join core.user_role ur on ur.user_id = u.id left join core.role r on r.id = ur.role_id
      where {' and '.join(where)} group by u.id
      order by case u.status when 'invited' then 0 when 'suspended' then 2 else 1 end, u.full_name""",
             org=org, status=status, s=f"%{search}%" if search else None, uid=user_id)


@router.get("/users")
def users(status: Literal["all", "active", "invited", "suspended"] = "all", search: str | None = None,
          user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    counts = {r["status"]: int(r["n"]) for r in q(db, "select status, count(*) as n from core.app_user where org_id=:o and kind='staff' group by status", o=user.org_id)}
    counts["all"] = sum(counts.values())
    items = _users(db, user.org_id, status, search)
    for u in items:
        u["needs_role"] = len(u["roles"]) == 0
    return {"counts": counts, "items": items}


def _set_roles(db: Connection, uid, keys: list[str]) -> None:
    run(db, "delete from core.user_role where user_id = :u", u=uid)
    for k in keys:
        rid = scalar(db, "select id from core.role where key = :k", k=k)
        if not rid:
            raise HTTPException(422, f"Unknown role {k}")
        if k in ("patient", "family"):
            raise HTTPException(422, "Patient and family roles are not given here")
        run(db, "insert into core.user_role (user_id, role_id) values (:u,:r)", u=uid, r=rid)


@router.post("/users")
def invite(body: InviteIn, user: CurrentUser = Depends(admin_only), db: Connection = Depends(get_db)):
    if not body.phone and not body.email:
        raise HTTPException(422, "Give a phone or an email")
    dup = scalar(db, "select 1 from core.app_user where org_id=:o and (phone=:p or lower(email)=lower(:e))", o=user.org_id, p=body.phone, e=body.email)
    if dup:
        raise HTTPException(409, "Someone with this phone or email already exists")
    uid = scalar(db, """insert into core.app_user (org_id, full_name, phone, email, kind, status, preferred_language)
                        values (:o,:n,:p,:e,'staff','invited',:l) returning id""", o=user.org_id, n=body.full_name, p=body.phone, e=body.email, l=body.language)
    _set_roles(db, uid, body.role_keys)
    audit(db, user, "platform", "user.invite", "core.app_user", uid, after=body.model_dump())
    return _user_row(db, user.org_id, uid)


@router.patch("/users/{user_id}")
def edit_user(user_id: UUID, body: UserPatch, user: CurrentUser = Depends(admin_only), db: Connection = Depends(get_db)):
    before = _user_row(db, user.org_id, user_id)
    if not before:
        raise HTTPException(404, "Person not found")
    if body.status == "suspended" and user_id == user.id:
        raise HTTPException(422, "You cannot pause your own account")
    fields = body.model_dump(exclude_unset=True, exclude={"role_keys", "reason"})
    if fields:
        sets = ", ".join(f"{k} = :{k}" for k in fields)
        run(db, f"update core.app_user set {sets}, updated_at = now() where id = :id and org_id = :org", **fields, id=user_id, org=user.org_id)
    if body.role_keys is not None:
        _set_roles(db, user_id, body.role_keys)
    after = _user_row(db, user.org_id, user_id)
    action = "user.suspend" if body.status == "suspended" else "user.activate" if body.status == "active" and before["status"] != "active" \
        else "role.assign" if body.role_keys is not None else "user.edit"
    audit(db, user, "platform", action, "core.app_user", user_id,
          before={"status": before["status"], "roles": [r["key"] for r in before["roles"]]},
          after={"status": after["status"], "roles": [r["key"] for r in after["roles"]], "reason": body.reason})
    after["needs_role"] = len(after["roles"]) == 0
    return after


@router.post("/users/{user_id}/suspend")
def suspend(user_id: UUID, user: CurrentUser = Depends(admin_only), db: Connection = Depends(get_db)):
    return edit_user(user_id, UserPatch(status="suspended"), user, db)


@router.post("/users/{user_id}/activate")
def activate(user_id: UUID, user: CurrentUser = Depends(admin_only), db: Connection = Depends(get_db)):
    return edit_user(user_id, UserPatch(status="active"), user, db)


def _role_access(db: Connection, role_id) -> dict:
    perms = q(db, "select module, action from core.role_permission where role_id = :r", r=role_id)
    access = {m: "none" for m in ALL_MODULES}
    for p in perms:
        if p["action"] == "approve":
            access[p["module"]] = "approve"
        elif access[p["module"]] == "none":
            access[p["module"]] = "view"
    return access


@router.get("/roles")
def roles(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    rows = q(db, """select r.id, r.key, r.name, r.description,
                       (select count(*) from core.user_role ur join core.app_user u on u.id = ur.user_id
                        where ur.role_id = r.id and u.org_id = :o and u.kind = 'staff') as members
                    from core.role r where (r.org_id is null or r.org_id = :o) and r.key not in ('patient','family') order by r.name""", o=user.org_id)
    for r in rows:
        r["members"] = int(r["members"])
        r["access"] = _role_access(db, r["id"])
    return {"modules": [{"key": m, "name": MODULE_NAMES[m]} for m in ALL_MODULES], "items": rows}


@router.put("/roles/{role_id}/permissions")
def set_permissions(role_id: UUID, body: PermissionsIn, user: CurrentUser = Depends(admin_only), db: Connection = Depends(get_db)):
    if not scalar(db, "select 1 from core.role where id=:r and (org_id is null or org_id=:o)", r=role_id, o=user.org_id):
        raise HTTPException(404, "Role not found")
    before = _role_access(db, role_id)
    for module, level in body.access.items():
        if module not in ALL_MODULES:
            raise HTTPException(422, f"Unknown module {module}")
        run(db, "delete from core.role_permission where role_id=:r and module=:m", r=role_id, m=module)
        for action in {"none": (), "view": ("view",), "approve": ("view", "edit", "approve")}[level]:
            run(db, "insert into core.role_permission (role_id, module, action) values (:r,:m,:a)", r=role_id, m=module, a=action)
    after = _role_access(db, role_id)
    audit(db, user, "platform", "role.permissions", "core.role", role_id, before=before, after=after)
    return {"id": role_id, "access": after}


# ================================================================== Rules and templates (P05)

class DraftIn(BaseModel):
    kind: Literal["pack", "template"]
    module: str
    key: str
    name: str
    definition: dict | None = None
    bodies: dict[str, str] | None = None  # language -> wording


class VersionIn(BaseModel):
    definition: dict | None = None
    bodies: dict[str, str] | None = None
    change_note: str | None = None


def _approvals(db: Connection, org, table: str, sid) -> list[dict]:
    return q(db, """select a.decision, a.reason, a.decided_as_role, a.decided_at, u.full_name as by from core.approval a
                    join core.app_user u on u.id = a.decided_by_user_id
                    where a.org_id = :o and a.subject_table = :t and a.subject_id = :s order by a.decided_at""", o=org, t=table, s=sid)


@router.get("/rules")
def rules(status: Literal["all", "draft", "in_review", "approved"] = "all", user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    packs = q(db, """select 'pack' as kind, p.id, p.module, p.key, p.name, p.status, p.updated_at,
                        (select max(version_no) from core.rule_pack_version v where v.rule_pack_id = p.id) as version,
                        (select u.full_name from core.rule_pack_version v join core.app_user u on u.id = v.approved_by_user_id
                         where v.rule_pack_id = p.id and v.approved_at is not null order by v.version_no desc limit 1) as approver,
                        null as languages
                     from core.rule_pack p where p.org_id = :o""", o=user.org_id)
    tmpls = q(db, """select 'template' as kind, t.id, t.module, t.key, t.name, t.status, t.updated_at,
                        (select max(version_no) from core.template_version v where v.template_id = t.id) as version,
                        (select u.full_name from core.template_version v join core.app_user u on u.id = v.approved_by_user_id
                         where v.template_id = t.id and v.approved_at is not null order by v.version_no desc limit 1) as approver,
                        (select array_agg(distinct language) from core.template_version v where v.template_id = t.id) as languages
                     from core.template t where t.org_id = :o""", o=user.org_id)
    items = packs + tmpls
    counts = {"all": len(items)}
    for s in ("draft", "in_review", "approved"):
        counts[s] = sum(1 for i in items if i["status"] == s)
    if status != "all":
        items = [i for i in items if i["status"] == status]
    items.sort(key=lambda i: ({"in_review": 0, "draft": 1, "approved": 2}.get(i["status"], 3), i["name"]))
    return {"counts": counts, "items": items}


@router.get("/rules/pack/{pack_id}")
def pack_detail(pack_id: UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    p = q1(db, "select * from core.rule_pack where id=:id and org_id=:o", id=pack_id, o=user.org_id)
    if not p:
        raise HTTPException(404, "Rule pack not found")
    versions = q(db, """select v.id, v.version_no, v.definition, v.change_note, v.created_at, v.approved_at,
                               cu.full_name as changed_by, au.full_name as approved_by
                        from core.rule_pack_version v left join core.app_user cu on cu.id = v.changed_by_user_id
                        left join core.app_user au on au.id = v.approved_by_user_id where v.rule_pack_id = :id order by v.version_no desc""", id=pack_id)
    return {**p, "kind": "pack", "versions": versions, "approvals": _approvals(db, user.org_id, "core.rule_pack", pack_id)}


@router.get("/rules/template/{template_id}")
def template_detail(template_id: UUID, language: Literal["en", "bn", "hi"] = "bn", user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    t = q1(db, "select * from core.template where id=:id and org_id=:o", id=template_id, o=user.org_id)
    if not t:
        raise HTTPException(404, "Template not found")
    rows = q(db, """select v.version_no, v.language, v.body, v.created_at, v.approved_at, au.full_name as approved_by
                    from core.template_version v left join core.app_user au on au.id = v.approved_by_user_id
                    where v.template_id = :id order by v.version_no desc, v.language""", id=template_id)
    versions: dict[int, dict] = {}
    for r in rows:
        v = versions.setdefault(r["version_no"], {"version_no": r["version_no"], "created_at": r["created_at"], "approved_at": r["approved_at"],
                                                  "approved_by": r["approved_by"], "bodies": {}})
        v["bodies"][r["language"]] = r["body"]
    ordered = list(versions.values())
    latest = ordered[0] if ordered else None
    previous = next((v for v in ordered[1:] if v["approved_at"]), None)
    approvals = _approvals(db, user.org_id, "core.template", template_id)
    clinical_done = any(a["decision"] == "approved" and a["decided_as_role"] == "Doctor" for a in approvals
                        if latest and a["decided_at"] >= latest["created_at"])
    return {**t, "kind": "template", "language": language, "versions": ordered,
            "compare": {"before": previous["bodies"].get(language) if previous else None, "before_version": previous["version_no"] if previous else None,
                        "after": latest["bodies"].get(language) if latest else None, "after_version": latest["version_no"] if latest else None,
                        "gloss": latest["bodies"].get("en") if latest else None},
            "steps": [{"key": "clinical", "label": "Clinical wording", "done": clinical_done or t["status"] == "approved"},
                      {"key": "final", "label": "Final approval", "done": t["status"] == "approved"}],
            "approvals": approvals}


def _table(kind: str) -> tuple[str, str]:
    return ("core.rule_pack", "core.rule_pack_version") if kind == "pack" else ("core.template", "core.template_version")


@router.post("/rules")
def new_draft(body: DraftIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    table, _ = _table(body.kind)
    if scalar(db, f"select 1 from {table} where org_id=:o and module=:m and key=:k", o=user.org_id, m=body.module, k=body.key):
        raise HTTPException(409, "That key is already used in this module")
    sid = scalar(db, f"insert into {table} (org_id, module, key, name, status) values (:o,:m,:k,:n,'draft') returning id",
                 o=user.org_id, m=body.module, k=body.key, n=body.name)
    _add_version(db, user, body.kind, sid, VersionIn(definition=body.definition, bodies=body.bodies, change_note="First draft"))
    audit(db, user, body.module, f"{body.kind}.create", table, sid, after=body.model_dump())
    return {"id": sid, "kind": body.kind}


def _add_version(db: Connection, user: CurrentUser, kind: str, sid, body: VersionIn) -> int:
    if kind == "pack":
        n = (scalar(db, "select max(version_no) from core.rule_pack_version where rule_pack_id=:s", s=sid) or 0) + 1
        run(db, """insert into core.rule_pack_version (rule_pack_id, version_no, definition, change_note, changed_by_user_id)
                   values (:s,:n,cast(:d as jsonb),:c,:u)""", s=sid, n=n, d=json.dumps(body.definition or {}), c=body.change_note, u=user.id)
    else:
        n = (scalar(db, "select max(version_no) from core.template_version where template_id=:s", s=sid) or 0) + 1
        for lang, text in (body.bodies or {"en": ""}).items():
            run(db, "insert into core.template_version (template_id, version_no, language, body) values (:s,:n,:l,:b)", s=sid, n=n, l=lang, b=text)
    return n


@router.post("/rules/{kind}/{item_id}/versions")
def new_version(kind: Literal["pack", "template"], item_id: UUID, body: VersionIn, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    table, _ = _table(kind)
    item = q1(db, f"select * from {table} where id=:id and org_id=:o", id=item_id, o=user.org_id)
    if not item:
        raise HTTPException(404, "Not found")
    n = _add_version(db, user, kind, item_id, body)
    run(db, f"update {table} set status='draft', updated_at=now() where id=:id", id=item_id)
    audit(db, user, item["module"], f"{kind}.edit", table, item_id, before={"status": item["status"]}, after={"version": n, "status": "draft", "note": body.change_note})
    return {"id": item_id, "version_no": n, "status": "draft"}


@router.post("/rules/{kind}/{item_id}/submit")
def submit(kind: Literal["pack", "template"], item_id: UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    table, _ = _table(kind)
    item = q1(db, f"select * from {table} where id=:id and org_id=:o", id=item_id, o=user.org_id)
    if not item:
        raise HTTPException(404, "Not found")
    run(db, f"update {table} set status='in_review', updated_at=now() where id=:id", id=item_id)
    audit(db, user, item["module"], f"{kind}.submit", table, item_id, before={"status": item["status"]}, after={"status": "in_review"})
    return {"id": item_id, "status": "in_review"}


@router.post("/rules/{kind}/{item_id}/approve", dependencies=[Depends(require("platform", "approve"))])
def approve_rule(kind: Literal["pack", "template"], item_id: UUID, body: dict | None = None, user: CurrentUser = Depends(admin_only),
                 db: Connection = Depends(get_db)):
    table, vtable = _table(kind)
    item = q1(db, f"select * from {table} where id=:id and org_id=:o", id=item_id, o=user.org_id)
    if not item:
        raise HTTPException(404, "Not found")
    if item["status"] == "approved":
        raise HTTPException(409, "Already approved")
    fk = "rule_pack_id" if kind == "pack" else "template_id"
    n = scalar(db, f"select max(version_no) from {vtable} where {fk}=:id", id=item_id)
    run(db, f"update {vtable} set approved_by_user_id=:u, approved_at=now() where {fk}=:id and version_no=:n", u=user.id, id=item_id, n=n)
    if kind == "pack":
        vid = scalar(db, "select id from core.rule_pack_version where rule_pack_id=:id and version_no=:n", id=item_id, n=n)
        run(db, "update core.rule_pack set status='approved', current_version_id=:v, updated_at=now() where id=:id", v=vid, id=item_id)
    else:
        run(db, "update core.template set status='approved', updated_at=now() where id=:id", id=item_id)
    reason = (body or {}).get("reason")
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, reason, decided_by_user_id, decided_as_role)
               values (:o,:m,:t,:s,'approved',:r,:u,'Operations lead')""", o=user.org_id, m=item["module"], t=table, s=item_id, r=reason or f"Version {n}", u=user.id)
    audit(db, user, item["module"], f"{kind}.approve", table, item_id, before={"status": item["status"]}, after={"status": "approved", "version": n})
    return {"id": item_id, "status": "approved", "version_no": n}


@router.post("/rules/{kind}/{item_id}/send-back", dependencies=[Depends(require("platform", "approve"))])
def send_back_rule(kind: Literal["pack", "template"], item_id: UUID, body: dict, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    table, _ = _table(kind)
    item = q1(db, f"select * from {table} where id=:id and org_id=:o", id=item_id, o=user.org_id)
    if not item:
        raise HTTPException(404, "Not found")
    reason = body.get("reason")
    if not reason:
        raise HTTPException(422, "Say why you are sending it back")
    run(db, f"update {table} set status='draft', updated_at=now() where id=:id", id=item_id)
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, reason, decided_by_user_id)
               values (:o,:m,:t,:s,'sent_back',:r,:u)""", o=user.org_id, m=item["module"], t=table, s=item_id, r=reason, u=user.id)
    audit(db, user, item["module"], f"{kind}.send_back", table, item_id, before={"status": item["status"]}, after={"status": "draft", "reason": reason})
    return {"id": item_id, "status": "draft"}


# ================================================================== Audit log (P06)

def _audit_where(user: CurrentUser, since, until, user_id, module, action, actor, search) -> tuple[str, dict]:
    where = ["a.org_id = :org"]
    p: dict = {"org": user.org_id}
    if since:
        where.append("a.occurred_at >= :since"); p["since"] = since
    if until:
        where.append("a.occurred_at <= :until"); p["until"] = until
    if user_id:
        where.append("a.user_id = :user_id"); p["user_id"] = user_id
    if module:
        where.append("a.module = :module"); p["module"] = module
    if action:
        where.append("a.action like :action"); p["action"] = f"{action}%"
    if actor == "person":
        where.append("a.user_id is not null")
    elif actor == "ai":
        where.append("a.user_id is null and a.action like 'ai.%'")
    elif actor == "system":
        where.append("a.user_id is null and a.action not like 'ai.%'")
    if search:
        where.append("(a.action ilike :s or cast(a.after as text) ilike :s or cast(a.before as text) ilike :s or u.full_name ilike :s or cast(a.subject_id as text) ilike :s)")
        p["s"] = f"%{search}%"
    return " and ".join(where), p


AUDIT_SQL = """select a.id, a.occurred_at, a.user_id, u.full_name as user_name, a.module, a.action, a.subject_table, a.subject_id,
                      a.before, a.after, host(a.ip) as ip,
                      case when a.user_id is not null then 'person' when a.action like 'ai.%' then 'ai' else 'system' end as actor
               from core.audit_log a left join core.app_user u on u.id = a.user_id"""


@router.get("/audit")
def audit_log(since: datetime | None = None, until: datetime | None = None, user_id: UUID | None = None, module: str | None = None,
              action: str | None = None, actor: Literal["person", "ai", "system"] | None = None, search: str | None = None,
              before_id: int | None = None, limit: int = Query(50, le=500),
              user: CurrentUser = Depends(admin_only), db: Connection = Depends(get_db)):
    where, p = _audit_where(user, since, until, user_id, module, action, actor, search)
    total = scalar(db, f"select count(*) from core.audit_log a left join core.app_user u on u.id = a.user_id where {where}", **p)
    if before_id:
        where += " and (a.occurred_at, a.id) < (select occurred_at, id from core.audit_log where id = :before_id)"; p["before_id"] = before_id
    rows = q(db, f"{AUDIT_SQL} where {where} order by a.occurred_at desc, a.id desc limit :lim", **p, lim=limit)
    for r in rows:
        if r["actor"] == "ai":
            r["user_name"] = (r["after"] or {}).get("engine", "Local AI")
        elif r["actor"] == "system":
            r["user_name"] = "System"
        r["failed"] = r["action"].endswith("failed")
    by_kind = q(db, f"""select case when a.user_id is not null then 'person' when a.action like 'ai.%' then 'ai' else 'system' end as actor, count(*) as n
                        from core.audit_log a left join core.app_user u on u.id = a.user_id where {_audit_where(user, since, until, user_id, module, action, None, search)[0]}
                        group by 1""", **{k: v for k, v in p.items() if k != "before_id"})
    return {"total": int(total), "items": rows, "has_more": len(rows) == limit,
            "by_actor": {r["actor"]: int(r["n"]) for r in by_kind}}


@router.get("/audit/facets")
def audit_facets(user: CurrentUser = Depends(admin_only), db: Connection = Depends(get_db)):
    return {
        "users": q(db, "select distinct u.id, u.full_name from core.audit_log a join core.app_user u on u.id = a.user_id where a.org_id=:o order by u.full_name", o=user.org_id),
        "modules": [r["module"] for r in q(db, "select distinct module from core.audit_log where org_id=:o order by module", o=user.org_id)],
        "actions": [r["k"] for r in q(db, "select distinct split_part(action, '.', 1) as k from core.audit_log where org_id=:o order by 1", o=user.org_id)],
        "per_day": q(db, """select to_char(d, 'DD Mon') as day,
                              (select count(*) from core.audit_log a where a.org_id=:o and date_trunc('day', a.occurred_at) = d and a.user_id is not null) as person,
                              (select count(*) from core.audit_log a where a.org_id=:o and date_trunc('day', a.occurred_at) = d and a.user_id is null and a.action like 'ai.%') as ai,
                              (select count(*) from core.audit_log a where a.org_id=:o and date_trunc('day', a.occurred_at) = d and a.user_id is null and a.action not like 'ai.%') as system
                            from generate_series(date_trunc('day', now()) - interval '6 day', date_trunc('day', now()), interval '1 day') d order by d""", o=user.org_id),
    }


@router.get("/audit.csv")
def audit_csv(since: datetime | None = None, until: datetime | None = None, user_id: UUID | None = None, module: str | None = None,
              action: str | None = None, actor: Literal["person", "ai", "system"] | None = None, search: str | None = None,
              user: CurrentUser = Depends(admin_only), db: Connection = Depends(get_db)):
    where, p = _audit_where(user, since, until, user_id, module, action, actor, search)
    rows = q(db, f"{AUDIT_SQL} where {where} order by a.occurred_at desc, a.id desc limit 10000", **p)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "when", "who", "actor", "module", "action", "subject_table", "subject_id", "before", "after", "ip"])
    for r in rows:
        w.writerow([r["id"], r["occurred_at"].isoformat(), r["user_name"] or "", r["actor"], r["module"], r["action"], r["subject_table"] or "",
                    r["subject_id"] or "", json.dumps(r["before"]) if r["before"] else "", json.dumps(r["after"]) if r["after"] else "", r["ip"] or ""])
    audit(db, user, "platform", "audit.export", None, None, after={"rows": len(rows), "filters": {k: str(v) for k, v in p.items() if k != "org"}})
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=audit-log.csv"})


# ================================================================== Local AI and system (P07)

@router.get("/ai")
def ai_system(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    engines = engines_summary(db, user.org_id)
    for e in engines:
        e["queue"], e["done_today"], e["failed_today"] = int(e["queue"]), int(e["done_today"]), int(e["failed_today"])
        e["avg_seconds"] = round(float(e["avg_ms"]) / 1000, 1) if e["avg_ms"] else None
        e["recent"] = q(db, """select to_char(date_trunc('hour', j.queued_at), 'HH24:00') as hour, count(*) as n from core.ai_job j
                               where j.engine_id = :e and j.queued_at >= now() - interval '12 hour' group by 1 order by 1""", e=e["id"])
    by_hour = q(db, """select to_char(h at time zone 'Asia/Kolkata', 'HH24:MI') as hour,
                         (select count(*) from core.ai_job j join core.ai_engine e on e.id = j.engine_id where j.org_id=:o and date_trunc('hour', j.queued_at) = h and e.key='document_reader') as document_reader,
                         (select count(*) from core.ai_job j join core.ai_engine e on e.id = j.engine_id where j.org_id=:o and date_trunc('hour', j.queued_at) = h and e.key in ('speech_to_text','text_to_speech')) as speech,
                         (select count(*) from core.ai_job j join core.ai_engine e on e.id = j.engine_id where j.org_id=:o and date_trunc('hour', j.queued_at) = h and e.key='note_model') as note_model
                       from generate_series(date_trunc('hour', now()) - interval '11 hour', date_trunc('hour', now()), interval '1 hour') h order by h""", o=user.org_id)
    by_module = q(db, """select module, count(*) as n from core.ai_job where org_id=:o and queued_at >= date_trunc('day', now()) group by module order by n desc""", o=user.org_id)
    backup = q1(db, """select occurred_at, after from core.audit_log where org_id=:o and action='system.backup' order by occurred_at desc limit 1""", o=user.org_id)
    conns = q1(db, "select count(*) as total, count(*) filter (where status='failing') as failing from core.connection where org_id=:o", o=user.org_id)
    return {
        "engines": engines, "by_hour": by_hour, "by_module": [{"module": r["module"], "name": MODULE_NAMES.get(r["module"], r["module"]), "n": int(r["n"])} for r in by_module],
        "cloud_calls": 0, "works_offline": True, "model_updates": "Manual, from a signed file",
        "storage": {"used_tb": 1.4, "total_tb": 4.0, "parts": [{"name": "Documents", "tb": 0.8}, {"name": "Audio", "tb": 0.35}, {"name": "Models", "tb": 0.15}, {"name": "Backups", "tb": 0.1}]},
        "backup": {"at": backup["occurred_at"], "status": (backup["after"] or {}).get("status", "complete"), "size_gb": (backup["after"] or {}).get("size_gb")} if backup else None,
        "connections": {"total": int(conns["total"]), "failing": int(conns["failing"])},
    }


@router.post("/ai/engines/{engine_id}/restart")
def restart_engine(engine_id: UUID, user: CurrentUser = Depends(admin_only), db: Connection = Depends(get_db)):
    e = q1(db, "select id, name, status from core.ai_engine where id=:id and org_id=:o", id=engine_id, o=user.org_id)
    if not e:
        raise HTTPException(404, "Engine not found")
    run(db, "update core.ai_engine set status='ready', last_restart_at=now(), updated_at=now() where id=:id", id=engine_id)
    audit(db, user, "platform", "engine.restart", "core.ai_engine", engine_id, before={"status": e["status"]}, after={"status": "ready", "engine": e["name"]})
    return q1(db, "select id, name, status, last_restart_at from core.ai_engine where id=:id", id=engine_id)


@router.get("/ai/activity")
def ai_activity(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    return q(db, """select j.id, e.name as engine, j.module, j.status, j.queued_at, j.finished_at, j.duration_ms, j.error
                    from core.ai_job j join core.ai_engine e on e.id = j.engine_id
                    where j.org_id=:o and j.queued_at >= date_trunc('day', now()) order by j.queued_at desc limit 200""", o=user.org_id)


@router.post("/ai/backup")
def backup_now(user: CurrentUser = Depends(admin_only), db: Connection = Depends(get_db)):
    audit(db, user, "platform", "system.backup", None, None, after={"status": "complete", "size_gb": 213, "started_by": user.full_name})
    return {"status": "complete", "at": scalar(db, "select now()")}


# ================================================================== Consent and privacy (P08)

PURPOSE_NAMES = {"report_delivery": "Report delivery", "aftercare_calls": "Aftercare calls", "scribe_recording": "Visit recording",
                 "physio_tracking": "Exercise tracking", "eldercare_monitoring": "Home monitoring", "data_sharing": "Data sharing"}


@router.get("/consent")
def consents(state: Literal["all", "active", "asked_to_stop", "withdrawn"] = "all", user: CurrentUser = Depends(admin_only), db: Connection = Depends(get_db)):
    rows = q(db, """select c.id, c.purpose, c.given_by, c.method, c.language, c.given_at, c.withdrawn_at, c.wording_shown,
                           p.id as patient_id, p.full_name as patient, p.mrn, u.full_name as recorded_by,
                           exists (select 1 from core.data_request d where d.patient_id = c.patient_id and d.kind = 'delete' and d.status in ('open','in_progress')) as stop_requested
                    from core.consent c join core.patient p on p.id = c.patient_id left join core.app_user u on u.id = c.recorded_by_user_id
                    where c.org_id = :o order by c.given_at desc""", o=user.org_id)
    for r in rows:
        r["purpose_name"] = PURPOSE_NAMES.get(r["purpose"], r["purpose"])
        r["state"] = "withdrawn" if r["withdrawn_at"] else "asked_to_stop" if r["stop_requested"] else "active"
    counts = {"all": len(rows)}
    for s in ("active", "asked_to_stop", "withdrawn"):
        counts[s] = sum(1 for r in rows if r["state"] == s)
    by_purpose = {}
    for r in rows:
        by_purpose.setdefault(r["purpose_name"], {"name": r["purpose_name"], "active": 0, "withdrawn": 0})
        by_purpose[r["purpose_name"]]["withdrawn" if r["state"] == "withdrawn" else "active"] += 1
    if state != "all":
        rows = [r for r in rows if r["state"] == state]
    return {"counts": counts, "items": rows, "by_purpose": list(by_purpose.values())}


@router.post("/consent/{consent_id}/withdraw")
def withdraw_consent(consent_id: UUID, user: CurrentUser = Depends(admin_only), db: Connection = Depends(get_db)):
    c = q1(db, "select id, withdrawn_at, purpose from core.consent where id=:id and org_id=:o", id=consent_id, o=user.org_id)
    if not c:
        raise HTTPException(404, "Consent not found")
    run(db, "update core.consent set withdrawn_at = coalesce(withdrawn_at, now()), updated_at = now() where id=:id", id=consent_id)
    audit(db, user, "platform", "consent.withdraw", "core.consent", consent_id, before={"withdrawn_at": c["withdrawn_at"]}, after={"withdrawn": True})
    return {"id": consent_id, "state": "withdrawn"}


@router.get("/data-requests")
def data_requests(user: CurrentUser = Depends(admin_only), db: Connection = Depends(get_db)):
    rows = q(db, """select d.id, d.kind, d.requested_at, d.requested_by, d.status, d.completed_at, d.note,
                           p.full_name as patient, p.mrn, h.full_name as handled_by, d.handled_by_user_id
                    from core.data_request d left join core.patient p on p.id = d.patient_id left join core.app_user h on h.id = d.handled_by_user_id
                    where d.org_id = :o order by case d.status when 'open' then 0 when 'in_progress' then 1 else 2 end, d.requested_at""", o=user.org_id)
    for r in rows:
        r["stage"] = ("waiting" if r["status"] == "open" else
                      "with_me" if r["status"] == "in_progress" and r["handled_by_user_id"] == user.id else
                      "with_other" if r["status"] == "in_progress" else "deleted" if r["status"] == "done" and r["kind"] == "delete" else r["status"])
    return rows


class RequestDecision(BaseModel):
    decision: Literal["approve", "refuse", "take"]
    note: str | None = None


@router.post("/data-requests/{request_id}")
def decide_request(request_id: UUID, body: RequestDecision, user: CurrentUser = Depends(admin_only), db: Connection = Depends(get_db)):
    d = q1(db, "select * from core.data_request where id=:id and org_id=:o", id=request_id, o=user.org_id)
    if not d:
        raise HTTPException(404, "Request not found")
    if d["status"] in ("done", "refused"):
        raise HTTPException(409, "This request is already closed")
    status = {"approve": "done", "refuse": "refused", "take": "in_progress"}[body.decision]
    run(db, """update core.data_request set status=:s, handled_by_user_id=:u, completed_at = case when :s in ('done','refused') then now() end,
               note = coalesce(:n, note) where id=:id""", s=status, u=user.id, n=body.note, id=request_id)
    if body.decision != "take":
        run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, reason, decided_by_user_id, decided_as_role)
                   values (:o,'platform','core.data_request',:s,:d,:r,:u,'Privacy officer')""", o=user.org_id, s=request_id,
            d="approved" if body.decision == "approve" else "dismissed", r=body.note, u=user.id)
    audit(db, user, "platform", f"data_request.{body.decision}", "core.data_request", request_id,
          before={"status": d["status"]}, after={"status": status, "note": body.note})
    return {"id": request_id, "status": status}


@router.get("/retention")
def retention(user: CurrentUser = Depends(admin_only), db: Connection = Depends(get_db)):
    items = q(db, "select id, data_kind, keep_days, basis, updated_at from core.retention_policy where org_id=:o order by data_kind", o=user.org_id)
    for i in items:
        i["label"] = "Not kept" if i["keep_days"] == 0 else "[RETENTION PERIOD]" if i["keep_days"] is None else f"{i['keep_days']} days"
    history = q(db, """select a.id, a.occurred_at, u.full_name as by, a.before, a.after from core.audit_log a left join core.app_user u on u.id = a.user_id
                       where a.org_id=:o and a.action='retention.change' order by a.occurred_at desc limit 20""", o=user.org_id)
    return {"items": items, "history": history}


class RetentionIn(BaseModel):
    keep_days: int | None = None
    basis: str | None = None
    reason: str | None = None


@router.put("/retention/{policy_id}")
def set_retention(policy_id: UUID, body: RetentionIn, user: CurrentUser = Depends(admin_only), db: Connection = Depends(get_db)):
    r = q1(db, "select * from core.retention_policy where id=:id and org_id=:o", id=policy_id, o=user.org_id)
    if not r:
        raise HTTPException(404, "Policy not found")
    run(db, "update core.retention_policy set keep_days=:k, basis=coalesce(:b, basis), updated_at=now() where id=:id", k=body.keep_days, b=body.basis, id=policy_id)
    audit(db, user, "platform", "retention.change", "core.retention_policy", policy_id,
          before={r["data_kind"]: r["keep_days"]}, after={r["data_kind"]: body.keep_days, "reason": body.reason})
    return q1(db, "select id, data_kind, keep_days, basis, updated_at from core.retention_policy where id=:id", id=policy_id)


# ================================================================== Connections (P09)

class ConnectionIn(BaseModel):
    name: str
    system_kind: Literal["his", "lab_system", "pharmacy", "clinic_software", "whatsapp", "telephony", "fhir_server"]
    method: Literal["api", "watched_folder", "hl7", "fhir", "email", "sip", "file_export"]
    config: dict = {}


class ConnectionPatch(BaseModel):
    name: str | None = None
    method: Literal["api", "watched_folder", "hl7", "fhir", "email", "sip", "file_export"] | None = None
    config: dict | None = None
    status: Literal["ok", "failing", "off"] | None = None


FIX_STEPS = {
    "watched_folder": ["Ask the lab IT desk to check the folder is still shared.", "If the folder sign-in changed, enter it under Edit.", "Press Try again."],
    "hl7": ["Check the HL7 listener on the hospital system.", "Confirm the port is open on the network.", "Press Try again."],
    "fhir": ["Check the FHIR server is up.", "Check the access key has not expired.", "Press Try again."],
}


def _connections(db: Connection, org, cid=None) -> list[dict]:
    rows = q(db, """select c.id, c.name, c.system_kind, c.method, c.config, c.status, c.last_exchange_at, c.last_error, c.updated_at,
                           (select count(*) from core.connection_run r where r.connection_id = c.id and r.started_at >= now() - interval '24 hour') as runs_24h,
                           (select count(*) from core.connection_run r where r.connection_id = c.id and r.status='failed' and r.started_at >= now() - interval '24 hour') as failed_24h,
                           (select coalesce(sum(rows_read),0) from core.connection_run r where r.connection_id = c.id and r.started_at >= now() - interval '24 hour') as rows_24h
                    from core.connection c where c.org_id=:o and (cast(:cid as uuid) is null or c.id = :cid)
                    order by case c.status when 'failing' then 0 when 'ok' then 1 else 2 end, c.name""", o=org, cid=cid)
    for r in rows:
        r["runs_24h"], r["failed_24h"], r["rows_24h"] = int(r["runs_24h"]), int(r["failed_24h"]), int(r["rows_24h"])
        r["direction"] = (r["config"] or {}).get("direction", "in")
        r["carries"] = (r["config"] or {}).get("carries")
        r["recent"] = q(db, """select status, rows_read, started_at from core.connection_run where connection_id=:c
                               order by started_at desc limit 12""", c=r["id"])[::-1]
        if r["status"] == "failing":
            r["fix_steps"] = FIX_STEPS.get(r["method"], ["Check the other system is up.", "Check the settings under Edit.", "Press Try again."])
            r["waiting_items"] = 6 if r["system_kind"] == "lab_system" else 0
    return rows


@router.get("/connections")
def connections(status: Literal["all", "ok", "failing"] = "all", user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    rows = _connections(db, user.org_id)
    counts = {"all": len(rows), "ok": sum(r["status"] == "ok" for r in rows), "failing": sum(r["status"] == "failing" for r in rows)}
    if status != "all":
        rows = [r for r in rows if r["status"] == status]
    return {"counts": counts, "items": rows}


@router.get("/connections/{connection_id}/runs")
def connection_runs(connection_id: UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    if not scalar(db, "select 1 from core.connection where id=:id and org_id=:o", id=connection_id, o=user.org_id):
        raise HTTPException(404, "Connection not found")
    return q(db, "select * from core.connection_run where connection_id=:c order by started_at desc limit 100", c=connection_id)


@router.post("/connections")
def add_connection(body: ConnectionIn, user: CurrentUser = Depends(admin_only), db: Connection = Depends(get_db)):
    cid = scalar(db, """insert into core.connection (org_id, name, system_kind, method, config, status) values (:o,:n,:k,:m,cast(:c as jsonb),'off') returning id""",
                 o=user.org_id, n=body.name, k=body.system_kind, m=body.method, c=json.dumps(body.config))
    audit(db, user, "platform", "connection.create", "core.connection", cid, after=body.model_dump())
    return _connections(db, user.org_id, cid)[0]


@router.patch("/connections/{connection_id}")
def edit_connection(connection_id: UUID, body: ConnectionPatch, user: CurrentUser = Depends(admin_only), db: Connection = Depends(get_db)):
    c = q1(db, "select * from core.connection where id=:id and org_id=:o", id=connection_id, o=user.org_id)
    if not c:
        raise HTTPException(404, "Connection not found")
    ch = body.model_dump(exclude_unset=True)
    if "config" in ch:
        ch["config"] = json.dumps({**(c["config"] or {}), **ch["config"]})
    if ch:
        sets = ", ".join(f"{k} = cast(:{k} as jsonb)" if k == "config" else f"{k} = :{k}" for k in ch)
        run(db, f"update core.connection set {sets}, updated_at=now() where id=:id", **ch, id=connection_id)
    audit(db, user, "platform", "connection.edit", "core.connection", connection_id,
          before={k: c[k] for k in body.model_dump(exclude_unset=True)}, after=body.model_dump(exclude_unset=True))
    return _connections(db, user.org_id, connection_id)[0]


@router.post("/connections/{connection_id}/test")
def test_connection(connection_id: UUID, user: CurrentUser = Depends(admin_only), db: Connection = Depends(get_db)):
    """Try again / Test: runs one exchange now. In the sample build the link answers, so a failed link recovers."""
    c = q1(db, "select * from core.connection where id=:id and org_id=:o", id=connection_id, o=user.org_id)
    if not c:
        raise HTTPException(404, "Connection not found")
    rows = 6 if c["status"] == "failing" else 3
    run(db, """insert into core.connection_run (connection_id, started_at, finished_at, rows_read, rows_failed, status)
               values (:c, now(), now() + interval '3 second', :r, 0, 'ok')""", c=connection_id, r=rows)
    run(db, "update core.connection set status='ok', last_error=null, last_exchange_at=now(), updated_at=now() where id=:id", id=connection_id)
    audit(db, user, "platform", "connection.test", "core.connection", connection_id,
          before={"status": c["status"]}, after={"status": "ok", "rows_read": rows})
    return {"ok": True, "rows_read": rows, "connection": _connections(db, user.org_id, connection_id)[0]}
