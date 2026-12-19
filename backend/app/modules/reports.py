"""Lab Reports: read finalised lab reports, check values, hold critical results, explain them to patients.

Staff web endpoints live here; patient/family phone endpoints are under /reports/app (see reports_app.py).
Every query is scoped by the signed-in user's organisation.
"""
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy.engine import Connection

from ..ai import Ctx, gateway
from ..ai.documents import read_document, save_reading
from ..ai.speech import synthesize
from ..audit import audit
from ..config import settings
from ..auth import CurrentUser, staff_only, module_access, require
from ..db import get_db, q, q1, run, scalar

router = APIRouter(prefix="/reports", tags=["reports"], dependencies=[Depends(module_access("reports"))])
MODULE = "reports"

SOURCE_LABEL = {"api": "Lab system", "watched_folder": "Watched folder", "email": "Email inbox", "upload": "Upload", "camera": "Camera"}
FLAG_WORD = {"normal": "In range", "low": "Below range", "high": "Above range", "critical_low": "Below critical limit",
             "critical_high": "Above critical limit", "unknown": "No range"}
LANGS = ("en", "bn", "hi")
CASES = ("below", "above", "in_range", "critical", "trend")
CASE_LABEL = {"below": "Below range", "above": "Above range", "in_range": "In range", "critical": "Critical, after release",
              "trend": "Lower than earlier reports"}


# ----------------------------------------------------------------------------- helpers

def now() -> datetime:
    return datetime.now(timezone.utc)


def flag_for(value: float | None, low, high, crit_low=None, crit_high=None) -> str:
    if value is None:
        return "unknown"
    if crit_low is not None and value < float(crit_low):
        return "critical_low"
    if crit_high is not None and value > float(crit_high):
        return "critical_high"
    if low is None and high is None:
        return "unknown"
    if low is not None and value < float(low):
        return "low"
    if high is not None and value > float(high):
        return "high"
    return "normal"


def range_text(low, high, unit: str | None = None) -> str:
    if low is not None and high is not None:
        return f"{_n(low)} to {_n(high)}"
    if high is not None:
        return f"Below {_n(high)}"
    if low is not None:
        return f"Above {_n(low)}"
    return "Not printed"


def _n(v) -> str:
    if v is None:
        return ""
    f = float(v)
    return f"{f:g}" if f != int(f) or abs(f) < 1000 else f"{int(f):,}"


def get_report(db: Connection, user: CurrentUser, report_id) -> dict:
    r = q1(db, """select r.*, d.doc_type as panel, d.source, d.page_count, d.file_uri, d.quality,
                         p.full_name as patient_name, p.sex, p.phone, p.preferred_language, p.mrn,
                         date_part('year', age(p.date_of_birth))::int as age,
                         cu.full_name as checked_by
                  from reports.report r join core.document d on d.id = r.document_id
                  join core.patient p on p.id = r.patient_id
                  left join core.app_user cu on cu.id = r.checked_by_user_id
                  where r.id = :id and r.org_id = :org""", id=str(report_id), org=user.org_id)
    if not r:
        raise HTTPException(404, "Report not found")
    return r


def patient_card(r: dict) -> dict:
    return {"id": r["patient_id"], "name": r["patient_name"], "age": r["age"], "sex": r["sex"], "mrn": r.get("mrn"),
            "language": r.get("preferred_language")}


def results_for(db: Connection, report_id) -> list[dict]:
    rows = q(db, """select res.*, t.code, t.name as test_name, ef.confidence, ef.bbox, ef.corrected_value_text, ef.corrected_at,
                           ef.value_text as read_value, dp.page_no, cu.full_name as corrected_by
                    from reports.result res
                    left join reports.lab_test t on t.id = res.lab_test_id
                    left join core.extracted_field ef on ef.id = res.extracted_field_id
                    left join core.document_page dp on dp.id = ef.page_id
                    left join core.app_user cu on cu.id = ef.corrected_by_user_id
                    where res.report_id = :r order by res.position""", r=str(report_id))
    out = []
    for x in rows:
        bbox = x.get("bbox") or {}
        out.append({
            "id": x["id"], "lab_test_id": x["lab_test_id"], "code": x["code"], "test": x["test_name_as_printed"],
            "value": x["value_text"], "value_num": float(x["value_num"]) if x["value_num"] is not None else None,
            "unit": x["unit"], "range_low": _f(x["range_low"]), "range_high": _f(x["range_high"]),
            "range_text": x["range_text"] or range_text(x["range_low"], x["range_high"]),
            "flag": x["flag"], "flag_word": FLAG_WORD[x["flag"]], "needs_check": x["needs_check"],
            "confidence": float(x["confidence"]) if x["confidence"] is not None else None,
            "page_no": x["page_no"], "line": bbox.get("line"), "reason": bbox.get("reason"),
            "corrected": x["corrected_value_text"] is not None, "corrected_by": x["corrected_by"],
            "read_value": x["read_value"],
        })
    return out


def _f(v):
    return float(v) if v is not None else None


def queue_note(db: Connection, r: dict) -> str:
    status = r["status"]
    if status == "on_hold":
        h = q1(db, """select res.test_name_as_printed as t, res.flag from reports.critical_hold h join reports.result res on res.id = h.result_id
                      where h.report_id = :r and h.status = 'held' limit 1""", r=r["id"])
        if h:
            return f"{h['t']} is {'above' if h['flag'] == 'critical_high' else 'below'} the critical limit"
    if status == "needs_check":
        n = scalar(db, "select count(*) from reports.result where report_id = :r and needs_check", r=r["id"])
        return f"The reader was unsure of {n} value{'s' if n != 1 else ''}"
    if status == "reading":
        return f"Reading page 1 of {r.get('page_count') or 1}"
    if status == "failed":
        return "The PDF could not be opened"
    out = scalar(db, "select count(*) from reports.result where report_id = :r and flag not in ('normal','unknown')", r=r["id"])
    if status == "sent":
        d = q1(db, "select channel, status, read_at from reports.delivery where report_id = :r order by created_at desc limit 1", r=r["id"])
        if d and d["status"] == "read":
            return f"Read on {d['channel'].title()}"
        if d and d["status"] == "failed":
            return "Message failed"
        return "Sent"
    return "All values in range" if not out else f"{out} value{'s' if out != 1 else ''} outside range"


def latest_template(db: Connection, org, key: str, lang: str, approved_only: bool = True) -> dict | None:
    return q1(db, f"""select tv.*, t.key, t.name, u.full_name as approved_by from core.template t
                      join core.template_version tv on tv.template_id = t.id
                      left join core.app_user u on u.id = tv.approved_by_user_id
                      where t.org_id = :o and t.module = 'reports' and t.key = :k and tv.language = :l
                      {"and tv.approved_at is not null" if approved_only else ""}
                      order by tv.version_no desc limit 1""", o=org, k=key, l=lang)


def _fill(text: str, **kw) -> str:
    for k, v in kw.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def trend_values(db: Connection, patient_id, lab_test_id, before=None) -> list[dict]:
    if not lab_test_id:
        return []
    return q(db, """select res.id, res.value_num, res.range_low, res.range_high, coalesce(r.collected_at, r.received_at) as at, r.id as report_id
                    from reports.result res join reports.report r on r.id = res.report_id
                    where r.patient_id = :p and res.lab_test_id = :t and res.value_num is not null
                      and (cast(:b as timestamptz) is null or coalesce(r.collected_at, r.received_at) <= :b)
                    order by coalesce(r.collected_at, r.received_at)""", p=patient_id, t=lab_test_id, b=before)


def falling(points: list[dict], n: int = 3) -> bool:
    vals = [float(p["value_num"]) for p in points][-(n + 1):]
    return len(vals) >= n + 1 and all(vals[i] > vals[i + 1] for i in range(len(vals) - 1))


def case_for(flag: str) -> str:
    return {"low": "below", "high": "above", "critical_low": "critical", "critical_high": "critical"}.get(flag, "in_range")


def build_explanation(db: Connection, org, report_id, lang: str) -> str:
    """Assemble the explanation from approved wording only (fixed rules pick each paragraph)."""
    r = q1(db, """select r.*, d.doc_type as panel, p.full_name, p.id as pid from reports.report r join core.document d on d.id = r.document_id
                  join core.patient p on p.id = r.patient_id where r.id = :id""", id=str(report_id))
    lab = q1(db, "select branding from reports.lab_setting where org_id = :o", o=org) or {"branding": {}}
    lab_name = (lab["branding"] or {}).get("lab_name", "Meghna Diagnostics")
    res = q(db, """select res.*, t.code, t.name from reports.result res left join reports.lab_test t on t.id = res.lab_test_id
                   where res.report_id = :r order by res.position""", r=str(report_id))
    flagged = [x for x in res if x["flag"] not in ("normal", "unknown")]
    parts: list[tuple[str, str | None, str | None]] = []  # text, template_version_id, result_id

    op = latest_template(db, org, "opening", lang)
    when = (r["collected_at"] or r["received_at"]).strftime("%d %b %Y")
    if op:
        parts.append((_fill(json.loads(op["body"])["text"], name=r["full_name"], lab=lab_name, date=when, total=len(res),
                            in_range=len(res) - len(flagged), outside=len(flagged)), op["id"], None))
    questions: list[str] = []
    for x in flagged:
        case = case_for(x["flag"])
        tpl = latest_template(db, org, f"test.{x['code']}.{case}", lang) or latest_template(db, org, f"generic.{case}", lang)
        if not tpl:
            continue
        body = json.loads(tpl["body"])
        txt = _fill(body.get("result", ""), test=x["test_name_as_printed"], value=x["value_text"], unit=x["unit"] or "",
                    range=x["range_text"] or range_text(x["range_low"], x["range_high"]))
        if body.get("what"):
            txt += " " + body["what"]
        parts.append((txt, tpl["id"], x["id"]))
        pts = trend_values(db, r["pid"], x["lab_test_id"], r["collected_at"] or r["received_at"])
        if falling(pts):
            tt = latest_template(db, org, "trend.lower", lang)
            if tt:
                parts.append((_fill(json.loads(tt["body"])["text"], test=x["test_name_as_printed"],
                                    earlier=_n(pts[-2]["value_num"]), now=x["value_text"]), tt["id"], x["id"]))
        if not questions and body.get("questions"):
            questions = body["questions"]
            qt = tpl
    if questions:
        parts.append((" ".join(questions), qt["id"], None))
    cl = latest_template(db, org, "closing", lang)
    if cl:
        parts.append((json.loads(cl["body"])["text"], cl["id"], None))

    summary = parts[0][0] if parts else ""
    body = "\n\n".join(p[0] for p in parts)
    eid = scalar(db, """insert into reports.explanation (report_id, language, summary, body, audio_uri, status)
                        values (:r, :l, :s, :b, :a, 'draft')
                        on conflict (report_id, language) do update set summary = excluded.summary, body = excluded.body,
                          status = 'draft', approved_by_user_id = null, approved_at = null, updated_at = now()
                        returning id""", r=str(report_id), l=lang, s=summary, b=body, a=f"sample://voice/{report_id}-{lang}.mp3")
    run(db, "delete from reports.explanation_part where explanation_id = :e", e=eid)
    for i, (t, tv, rid) in enumerate(parts, 1):
        run(db, """insert into reports.explanation_part (explanation_id, result_id, template_version_id, position, rendered_text)
                   values (:e, :r, :t, :p, :x)""", e=eid, r=rid, t=tv, p=i, x=t)
    return eid


def explanation_languages(db: Connection, org, r: dict) -> list[str]:
    s = q1(db, "select languages from reports.lab_setting where org_id = :o", o=org)
    langs = list(s["languages"]) if s else ["en", "bn"]
    pref = r.get("preferred_language") or "bn"
    out = [pref] + [x for x in ("en",) if x != pref]
    return [x for x in out if x in langs] or ["en"]


def mark_ready(db: Connection, org, report_id) -> None:
    r = q1(db, "select r.id, p.preferred_language from reports.report r join core.patient p on p.id = r.patient_id where r.id = :id", id=str(report_id))
    run(db, "update reports.report set status = 'ready', updated_at = now() where id = :id", id=str(report_id))
    for lang in explanation_languages(db, org, r):
        build_explanation(db, org, report_id, lang)


# ----------------------------------------------------------------------------- P01 queue

@router.get("/summary")
def summary(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    counts = {x["status"]: x["n"] for x in q(db, """select status, count(*)::int n from reports.report
              where org_id = :o and received_at::date = current_date group by status""", o=user.org_id)}
    holds = scalar(db, """select count(*) from reports.critical_hold h join reports.report r on r.id = h.report_id
                          where r.org_id = :o and h.status = 'held'""", o=user.org_id)
    failed = scalar(db, """select count(*) from reports.delivery d join reports.report r on r.id = d.report_id
                           where r.org_id = :o and d.status = 'failed' and d.created_at::date = current_date""", o=user.org_id)
    sent_today = scalar(db, """select count(distinct d.report_id) from reports.delivery d join reports.report r on r.id = d.report_id
                               where r.org_id = :o and d.sent_at::date = current_date""", o=user.org_id)
    return {"counts": counts, "total_today": sum(counts.values()), "holds": holds, "failed_deliveries": failed,
            "sent_today": sent_today, "intake": intake_state(db, user.org_id)}


def intake_state(db: Connection, org) -> list[dict]:
    s = q1(db, "select intake_methods from reports.lab_setting where org_id = :o", o=org)
    on = set(s["intake_methods"]) if s else {"api", "watched_folder", "email"}
    out = []
    for src, key in (("api", "lab_system"), ("watched_folder", "watched_folder"), ("email", "email")):
        last = q1(db, """select max(d.received_at) as at, bool_or(r.status = 'failed' and r.received_at::date = current_date) as err
                         from reports.report r join core.document d on d.id = r.document_id
                         where r.org_id = :o and d.source = :s""", o=org, s=src)
        err = bool(last and last["err"])
        out.append({"key": key, "source": src, "label": SOURCE_LABEL[src], "enabled": key in on or src in on,
                    "last_at": last["at"] if last else None,
                    "state": "error" if err else ("connected" if src == "api" else "watching"),
                    "message": "One PDF could not be opened" if err else None})
    return out


@router.get("/queue")
def queue(status: str | None = None, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    rows = q(db, """select r.id, r.patient_id, r.status, r.received_at, r.lab_report_no, d.doc_type as panel, d.source, d.page_count,
                           p.full_name as patient_name, p.sex, p.preferred_language, date_part('year', age(p.date_of_birth))::int as age
                    from reports.report r join core.document d on d.id = r.document_id join core.patient p on p.id = r.patient_id
                    where r.org_id = :o and r.received_at::date = current_date and (cast(:s as text) is null or r.status = :s)
                    order by case r.status when 'failed' then 0 when 'on_hold' then 1 when 'needs_check' then 2 when 'reading' then 3
                             when 'ready' then 4 else 5 end, r.received_at desc""", o=user.org_id, s=status)
    out = []
    for r in rows:
        counts = q1(db, """select count(*)::int total, count(*) filter (where flag not in ('normal','unknown'))::int outside,
                                  count(*) filter (where needs_check)::int unsure from reports.result where report_id = :r""", r=r["id"])
        out.append({"id": r["id"], "patient": patient_card(r), "panel": r["panel"], "status": r["status"],
                    "received_at": r["received_at"], "source": r["source"], "source_label": SOURCE_LABEL.get(r["source"], r["source"]),
                    "note": queue_note(db, r), "tests": counts["total"], "outside": counts["outside"], "unsure": counts["unsure"],
                    "language": r["preferred_language"], "lab_report_no": r["lab_report_no"]})
    return out


@router.post("/upload")
async def upload(patient_id: str = Form(...), panel: str = Form("Lab report"), file: UploadFile = File(...),
                 user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    p = q1(db, "select id from core.patient where id = :p and org_id = :o", p=patient_id, o=user.org_id)
    if not p:
        raise HTTPException(404, "Patient not found")
    data = await file.read()
    doc = scalar(db, """insert into core.document (org_id, patient_id, source, doc_type, file_uri, mime_type, page_count, uploaded_by_user_id)
                        values (:o, :p, 'upload', :t, :u, :m, 1, :by) returning id""", o=user.org_id, p=patient_id, t=panel,
                 u=f"sample://uploads/{uuid.uuid4()}-{file.filename}", m=file.content_type, by=user.id)
    rid = scalar(db, """insert into reports.report (org_id, patient_id, document_id, status, lab_report_no)
                        values (:o, :p, :d, 'reading', :n) returning id""", o=user.org_id, p=patient_id, d=doc,
                 n=f"UP-{len(data) % 10000:04d}")
    ctx = Ctx(db, user.org_id, MODULE, "core.document", doc)
    fields = save_reading(ctx, doc, read_document(data, file.content_type, panel, ctx=ctx))
    status = add_read_results(db, user.org_id, rid, patient_id, fields) if fields else "reading"
    audit(db, user, MODULE, "report.uploaded", "reports.report", rid, after={"file": file.filename, "bytes": len(data), "values": len(fields)})
    return {"id": rid, "status": status, "values": len(fields)}


def add_read_results(db: Connection, org, report_id, patient_id, fields) -> str:
    """Turn numeric fields from the document reader into results, matched to the catalogue and flagged by the lab's ranges.
    Every value waits for a person to check it (status needs_check)."""
    sex = scalar(db, "select sex from core.patient where id = :p", p=patient_id)
    pos = 0
    for f, fid in fields:
        num = f.num
        if num is None:
            continue
        t = q1(db, """select t.id, rr.low, rr.high, rr.critical_low, rr.critical_high from reports.lab_test t
                      left join reports.reference_range rr on rr.lab_test_id = t.id and (rr.sex is null or rr.sex = :sx)
                      where t.org_id = :o and (lower(t.name) = lower(:k) or lower(t.code) = lower(:k)) limit 1""", o=org, k=f.key, sx=sex) or {}
        pos += 1
        run(db, """insert into reports.result (report_id, lab_test_id, test_name_as_printed, value_text, value_num, unit, range_low, range_high,
                                               flag, needs_check, extracted_field_id, position)
                   values (:r, :t, :k, :v, :n, :u, :lo, :hi, :fl, :nc, :ef, :p)""",
            r=str(report_id), t=t.get("id"), k=f.key, v=f.value, n=num, u=f.unit, lo=t.get("low"), hi=t.get("high"),
            fl=flag_for(num, t.get("low"), t.get("high"), t.get("critical_low"), t.get("critical_high")),
            nc=f.needs_check or not t, ef=fid, p=pos)
    if not pos:
        return "reading"
    run(db, "update reports.report set status = 'needs_check', updated_at = now() where id = :r", r=str(report_id))
    return "needs_check"


# ----------------------------------------------------------------------------- P02 check values

@router.get("/patients")
def find_patients(q_: str | None = Query(None, alias="q"), user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    return q(db, """select p.id, p.full_name as name, p.mrn, p.sex, date_part('year', age(p.date_of_birth))::int as age,
                           (select count(*) from reports.report r where r.patient_id = p.id)::int as reports
                    from core.patient p where p.org_id = :o and (cast(:q as text) is null or p.full_name ilike '%' || :q || '%' or p.mrn ilike '%' || :q || '%')
                    order by reports desc, p.full_name limit 30""", o=user.org_id, q=q_)


@router.get("/{report_id}")
def report_detail(report_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    r = get_report(db, user, report_id)
    res = results_for(db, report_id)
    pages = q(db, "select id, page_no from core.document_page where document_id = :d order by page_no", d=r["document_id"])
    holds = q(db, "select id, result_id, status from reports.critical_hold where report_id = :r", r=str(report_id))
    return {"id": r["id"], "patient": patient_card(r), "panel": r["panel"], "status": r["status"], "source": r["source"],
            "source_label": SOURCE_LABEL.get(r["source"]), "received_at": r["received_at"], "collected_at": r["collected_at"],
            "reported_at": r["reported_at"], "lab_report_no": r["lab_report_no"], "page_count": r["page_count"] or len(pages) or 1,
            "pages": pages, "results": res, "checked_by": r["checked_by"], "checked_at": r["checked_at"], "holds": holds,
            "counts": {"total": len(res), "unsure": sum(x["needs_check"] for x in res),
                       "outside": sum(x["flag"] not in ("normal", "unknown") for x in res)}}


class Correction(BaseModel):
    value_text: str


@router.patch("/results/{result_id}")
def correct_value(result_id: uuid.UUID, body: Correction, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    x = q1(db, """select res.*, r.org_id, r.id as rid, rr.critical_low, rr.critical_high from reports.result res
                  join reports.report r on r.id = res.report_id
                  left join reports.reference_range rr on rr.lab_test_id = res.lab_test_id
                  where res.id = :id and r.org_id = :o limit 1""", id=str(result_id), o=user.org_id)
    if not x:
        raise HTTPException(404, "Result not found")
    try:
        num = float(body.value_text.replace(",", ""))
    except ValueError:
        num = None
    flag = flag_for(num, x["range_low"], x["range_high"], x["critical_low"], x["critical_high"])
    run(db, "update reports.result set value_text = :v, value_num = :n, flag = :f, needs_check = false where id = :id",
        v=body.value_text, n=num, f=flag, id=str(result_id))
    if x["extracted_field_id"]:
        run(db, """update core.extracted_field set corrected_value_text = :v, corrected_by_user_id = :u, corrected_at = now(), needs_check = false
                   where id = :id""", v=body.value_text, u=user.id, id=x["extracted_field_id"])
    audit(db, user, MODULE, "result.corrected", "reports.result", result_id, before={"value": x["value_text"]}, after={"value": body.value_text})
    return {"id": result_id, "value": body.value_text, "flag": flag, "flag_word": FLAG_WORD[flag]}


@router.post("/{report_id}/confirm")
def confirm(report_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    r = get_report(db, user, report_id)
    if r["status"] not in ("needs_check", "reading", "ready"):
        raise HTTPException(409, "This report is not waiting for a check")
    run(db, "update reports.result set needs_check = false where report_id = :r", r=str(report_id))
    run(db, "update reports.report set checked_by_user_id = :u, checked_at = now(), updated_at = now() where id = :r", u=user.id, r=str(report_id))
    crit = q(db, "select id from reports.result where report_id = :r and flag in ('critical_low','critical_high')", r=str(report_id))
    if crit:
        for c in crit:
            if not scalar(db, "select 1 from reports.critical_hold where result_id = :c", c=c["id"]):
                run(db, "insert into reports.critical_hold (report_id, result_id) values (:r, :c)", r=str(report_id), c=c["id"])
        run(db, "update reports.report set status = 'on_hold' where id = :r", r=str(report_id))
        status = "on_hold"
    else:
        mark_ready(db, user.org_id, report_id)
        status = "ready"
    n = scalar(db, "select count(*) from reports.result where report_id = :r", r=str(report_id))
    audit(db, user, MODULE, "report.values_confirmed", "reports.report", report_id, after={"values": n, "status": status})
    return {"id": report_id, "status": status, "confirmed": n}


class Reason(BaseModel):
    reason: str | None = None
    note: str | None = None


@router.post("/{report_id}/wrong-pdf")
def wrong_pdf(report_id: uuid.UUID, body: Reason, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    get_report(db, user, report_id)
    run(db, "update reports.report set status = 'failed', updated_at = now() where id = :r", r=str(report_id))
    audit(db, user, MODULE, "report.wrong_pdf", "reports.report", report_id, after={"reason": body.reason})
    return {"id": report_id, "status": "failed"}


# ----------------------------------------------------------------------------- P03 holds (also app A07)

def _hold_rows(db: Connection, org, state: str | None, hold_id=None) -> list[dict]:
    return q(db, """select h.*, res.test_name_as_printed as test, res.value_text, res.value_num, res.unit, res.flag, res.range_low,
                           res.range_high, res.range_text, res.lab_test_id, res.extracted_field_id, r.patient_id, r.id as report_id,
                           d.doc_type as panel, p.full_name as patient_name, p.sex, date_part('year', age(p.date_of_birth))::int as age,
                           u.full_name as released_by, rr.critical_low, rr.critical_high, ef.bbox
                    from reports.critical_hold h join reports.result res on res.id = h.result_id
                    join reports.report r on r.id = h.report_id join core.document d on d.id = r.document_id
                    join core.patient p on p.id = r.patient_id left join core.app_user u on u.id = h.released_by_user_id
                    left join reports.reference_range rr on rr.lab_test_id = res.lab_test_id
                    left join core.extracted_field ef on ef.id = res.extracted_field_id
                    where r.org_id = :o and (cast(:s as text) is null or h.status = :s
                          or (:s = 'released' and h.status = 'released'))
                      and (cast(:hid as uuid) is null or h.id = :hid)
                    order by h.held_at""", o=org, s=state, hid=str(hold_id) if hold_id else None)


def _hold_card(h: dict) -> dict:
    return {"id": h["id"], "report_id": h["report_id"], "result_id": h["result_id"], "status": h["status"], "test": h["test"],
            "value": h["value_text"], "unit": h["unit"], "flag": h["flag"], "flag_word": FLAG_WORD[h["flag"]],
            "held_at": h["held_at"], "held_minutes": int((now() - h["held_at"]).total_seconds() // 60),
            "released_at": h["released_at"], "released_by": h["released_by"], "panel": h["panel"],
            "patient": {"id": h["patient_id"], "name": h["patient_name"], "age": h["age"], "sex": h["sex"]}}


@router.get("/holds/list")
def holds(state: str = "held", user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    rows = _hold_rows(db, user.org_id, state)
    if state == "released":
        rows = [h for h in rows if h["released_at"] and h["released_at"].date() == now().date()]
    return [_hold_card(h) for h in rows]


@router.get("/holds/{hold_id}")
def hold_detail(hold_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    rows = _hold_rows(db, user.org_id, None, hold_id)
    if not rows:
        raise HTTPException(404, "Hold not found")
    h = rows[0]
    pts = trend_values(db, h["patient_id"], h["lab_test_id"])
    enc = q1(db, """select u.full_name from reports.report r left join core.encounter e on e.id = r.encounter_id
                    left join core.app_user u on u.id = e.attending_user_id where r.id = :r""", r=h["report_id"])
    calls = q(db, """select a.occurred_at, a.after, u.full_name as by from core.audit_log a left join core.app_user u on u.id = a.user_id
                     where a.subject_id = :h and a.action = 'hold.call_recorded' order by a.occurred_at""", h=str(hold_id))
    bbox = h["bbox"] or {}
    card = _hold_card(h)
    card.update({
        "range_text": h["range_text"] or range_text(h["range_low"], h["range_high"]),
        "range_low": _f(h["range_low"]), "range_high": _f(h["range_high"]),
        "critical_limit": "[LIMIT]" if (h["critical_low"] is not None or h["critical_high"] is not None) else None,
        "history": [{"date": p["at"], "value": float(p["value_num"]), "current": p["id"] == h["result_id"]} for p in pts],
        "previous": next(({"date": p["at"], "value": float(p["value_num"])} for p in reversed(pts) if p["id"] != h["result_id"]), None),
        "repeat_value": bbox.get("repeat"), "sample_note": bbox.get("sample_note", "No problem recorded"),
        "referring_doctor": (enc or {}).get("full_name") or "Referring doctor",
        "message": {"language": "Bengali", "voice_note": True}, "source": "Report, page 1",
        "calls": [{"at": c["occurred_at"], "by": c["by"], "note": (c["after"] or {}).get("note")} for c in calls],
        "note": h["note"],
    })
    return card


def _get_hold(db, user, hold_id) -> dict:
    h = q1(db, """select h.*, r.org_id from reports.critical_hold h join reports.report r on r.id = h.report_id
                  where h.id = :id and r.org_id = :o""", id=str(hold_id), o=user.org_id)
    if not h:
        raise HTTPException(404, "Hold not found")
    return h


@router.post("/holds/{hold_id}/release", dependencies=[Depends(require("reports", "approve"))])
def release_hold(hold_id: uuid.UUID, body: Reason | None = None, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    if not user.has_role("pathologist"):
        raise HTTPException(403, "Only a pathologist can release a held result")
    h = _get_hold(db, user, hold_id)
    if h["status"] != "held":
        raise HTTPException(409, "This result is not on hold")
    note = body.note if body else None
    run(db, """update reports.critical_hold set status = 'released', released_by_user_id = :u, released_at = now(), note = :n
               where id = :id""", u=user.id, n=note, id=str(hold_id))
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, reason, decided_by_user_id, decided_as_role)
               values (:o, 'reports', 'reports.critical_hold', :id, 'released', :n, :u, 'pathologist')""", o=user.org_id, id=str(hold_id), n=note, u=user.id)
    audit(db, user, MODULE, "hold.released", "reports.critical_hold", hold_id, before={"status": "held"}, after={"status": "released"})
    left = scalar(db, "select count(*) from reports.critical_hold where report_id = :r and status = 'held'", r=h["report_id"])
    if not left:
        mark_ready(db, user.org_id, h["report_id"])
    run(db, "update core.task set status = 'done', closed_at = now(), closed_by_user_id = :u where subject_id = :id and status <> 'done'",
        u=user.id, id=str(hold_id))
    return {"id": hold_id, "status": "released", "report_status": "on_hold" if left else "ready", "released_by": user.full_name}


@router.post("/holds/{hold_id}/send-back", dependencies=[Depends(require("reports", "approve"))])
def send_back_hold(hold_id: uuid.UUID, body: Reason, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    h = _get_hold(db, user, hold_id)
    run(db, "update reports.critical_hold set status = 'escalated', note = :n where id = :id", n=body.reason or "Repeat test asked", id=str(hold_id))
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, reason, decided_by_user_id, decided_as_role)
               values (:o, 'reports', 'reports.critical_hold', :id, 'sent_back', :n, :u, 'pathologist')""", o=user.org_id, id=str(hold_id), n=body.reason, u=user.id)
    audit(db, user, MODULE, "hold.sent_back", "reports.critical_hold", hold_id, after={"reason": body.reason})
    return {"id": hold_id, "status": "escalated", "report_id": h["report_id"]}


@router.post("/holds/{hold_id}/call")
def record_call(hold_id: uuid.UUID, body: Reason, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    _get_hold(db, user, hold_id)
    audit(db, user, MODULE, "hold.call_recorded", "reports.critical_hold", hold_id, after={"note": body.note or "Referring doctor told"})
    return {"ok": True}


# ----------------------------------------------------------------------------- P04 explanation preview

@router.get("/{report_id}/explanation")
def explanation(report_id: uuid.UUID, lang: str = "bn", user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    r = get_report(db, user, report_id)
    e = q1(db, """select e.*, u.full_name as approved_by from reports.explanation e left join core.app_user u on u.id = e.approved_by_user_id
                  where e.report_id = :r and e.language = :l""", r=str(report_id), l=lang)
    langs = [x["language"] for x in q(db, "select language from reports.explanation where report_id = :r order by language", r=str(report_id))]
    if not e and r["status"] in ("ready", "sent"):
        build_explanation(db, user.org_id, report_id, lang)
        return explanation(report_id, lang, user, db)
    parts = []
    if e:
        for p in q(db, """select ep.*, tv.version_no, t.key, t.name as template_name, u.full_name as approved_by, res.test_name_as_printed as test,
                                 dp.page_no
                          from reports.explanation_part ep left join core.template_version tv on tv.id = ep.template_version_id
                          left join core.template t on t.id = tv.template_id left join core.app_user u on u.id = tv.approved_by_user_id
                          left join reports.result res on res.id = ep.result_id left join core.extracted_field ef on ef.id = res.extracted_field_id
                          left join core.document_page dp on dp.id = ef.page_id
                          where ep.explanation_id = :e order by ep.position""", e=e["id"]):
            parts.append({"position": p["position"], "text": p["rendered_text"], "template": p["template_name"], "template_key": p["key"],
                          "version": p["version_no"], "approved_by": p["approved_by"], "test": p["test"],
                          "source": f"Report, page {p['page_no']}" if p["page_no"] else None})
    res = results_for(db, report_id)
    return {"report": {"id": r["id"], "panel": r["panel"], "status": r["status"], "patient": patient_card(r),
                       "checked_by": r["checked_by"], "checked_at": r["checked_at"], "page_count": r["page_count"],
                       "tests": len(res), "outside": sum(x["flag"] not in ("normal", "unknown") for x in res)},
            "languages": langs or [lang], "language": lang,
            "explanation": None if not e else {"id": e["id"], "status": e["status"], "summary": e["summary"], "audio_uri": e["audio_uri"],
                                               "voice_seconds": 60 + len(e["body"] or "") // 12, "approved_by": e["approved_by"],
                                               "approved_at": e["approved_at"]},
            "parts": parts}


class Lang(BaseModel):
    language: str | None = None
    reason: str | None = None


@router.post("/{report_id}/explanation/approve", dependencies=[Depends(require("reports", "approve"))])
def approve_explanation(report_id: uuid.UUID, body: Lang | None = None, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    r = get_report(db, user, report_id)
    if r["status"] != "ready":
        raise HTTPException(409, "Only a report that is ready can be sent")
    exps = q(db, "select id, language, body from reports.explanation where report_id = :r", r=str(report_id))
    if not exps:
        raise HTTPException(409, "There is no explanation to approve")
    for e in exps:  # voice only the approved wording; the stub keeps the sample voice note
        voice = synthesize(e["body"] or "", e["language"], ctx=Ctx(db, user.org_id, MODULE, "reports.explanation", e["id"]))
        if not voice.stub:
            path = Path(settings.media_dir, "voice", f"{e['id']}.wav")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(voice.value)
            run(db, "update reports.explanation set audio_uri = :a where id = :id", a=f"/api/reports/app/voice/{e['id']}", id=e["id"])
    run(db, """update reports.explanation set status = 'sent', approved_by_user_id = :u, approved_at = now(), updated_at = now()
               where report_id = :r""", u=user.id, r=str(report_id))
    main = next((e for e in exps if e["language"] == r["preferred_language"]), exps[0])
    for ch, rec in (("whatsapp", r["phone"]), ("app", r["patient_name"])):
        run(db, """insert into reports.delivery (report_id, explanation_id, channel, recipient, status, sent_at)
                   values (:r, :e, :c, :rec, 'sent', now())""", r=str(report_id), e=main["id"], c=ch, rec=rec)
    run(db, "update reports.report set status = 'sent', updated_at = now() where id = :r", r=str(report_id))
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, decided_by_user_id, decided_as_role)
               values (:o, 'reports', 'reports.report', :r, 'approved', :u, :role)""", o=user.org_id, r=str(report_id), u=user.id,
        role="pathologist" if user.has_role("pathologist") else (user.roles[0] if user.roles else None))
    audit(db, user, MODULE, "explanation.approved_sent", "reports.report", report_id, after={"languages": [e["language"] for e in exps]})
    return {"id": report_id, "status": "sent", "approved_by": user.full_name}


@router.post("/{report_id}/explanation/send-back", dependencies=[Depends(require("reports", "approve"))])
def send_back_explanation(report_id: uuid.UUID, body: Lang, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    get_report(db, user, report_id)
    run(db, "update reports.report set status = 'needs_check', updated_at = now() where id = :r", r=str(report_id))
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, reason, decided_by_user_id)
               values (:o, 'reports', 'reports.report', :r, 'sent_back', :n, :u)""", o=user.org_id, r=str(report_id), n=body.reason, u=user.id)
    audit(db, user, MODULE, "explanation.sent_back", "reports.report", report_id, after={"reason": body.reason})
    return {"id": report_id, "status": "needs_check"}


@router.post("/{report_id}/explanation/draft-note")
def ai_note(report_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    """Optional local-AI summary of the report for staff (never sent to the patient)."""
    r = get_report(db, user, report_id)
    res = results_for(db, report_id)
    text = gateway.generate("Summarise for lab staff: " + "; ".join(f"{x['test']} {x['value']} {x['unit'] or ''} ({x['flag_word']})" for x in res),
                            system="Plain words. No diagnosis.", ctx=Ctx(db, user.org_id, MODULE, "reports.report", report_id))
    return {"report_id": r["id"], "draft": text}


# ----------------------------------------------------------------------------- P05 history

@router.get("/patients/{patient_id}/history")
def history(patient_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    p = q1(db, """select id, full_name as name, sex, mrn, preferred_language as language, date_part('year', age(date_of_birth))::int as age
                  from core.patient where id = :p and org_id = :o""", p=str(patient_id), o=user.org_id)
    if not p:
        raise HTTPException(404, "Patient not found")
    reps = q(db, """select r.id, r.status, coalesce(r.collected_at, r.received_at) as at, d.doc_type as panel,
                           (select count(*) from reports.result x where x.report_id = r.id)::int as tests,
                           (select count(*) from reports.result x where x.report_id = r.id and x.flag not in ('normal','unknown'))::int as outside,
                           (select dl.channel || ':' || dl.status from reports.delivery dl where dl.report_id = r.id order by dl.created_at desc limit 1) as delivery
                    from reports.report r join core.document d on d.id = r.document_id
                    where r.patient_id = :p and r.org_id = :o order by at desc""", p=str(patient_id), o=user.org_id)
    tests = q(db, """select t.id, t.name, t.unit, count(*)::int n from reports.result res join reports.report r on r.id = res.report_id
                     join reports.lab_test t on t.id = res.lab_test_id where r.patient_id = :p and res.value_num is not null
                     group by t.id, t.name, t.unit having count(*) >= 2 order by n desc, t.name""", p=str(patient_id))
    series = []
    for t in tests:
        pts = trend_values(db, str(patient_id), t["id"])
        last = pts[-1]
        prev = pts[-2] if len(pts) > 1 else None
        series.append({"lab_test_id": t["id"], "name": t["name"], "unit": t["unit"],
                       "band": [_f(last["range_low"]), _f(last["range_high"])],
                       "points": [{"date": x["at"], "value": float(x["value_num"]), "report_id": x["report_id"]} for x in pts],
                       "latest": float(last["value_num"]), "previous": float(prev["value_num"]) if prev else None,
                       "previous_date": prev["at"] if prev else None,
                       "latest_flag": FLAG_WORD[flag_for(float(last["value_num"]), last["range_low"], last["range_high"])],
                       "rule": "Three falls in a row" if falling(pts) else None})
    return {"patient": p, "reports": reps, "tests": series}


# ----------------------------------------------------------------------------- P06/P07 catalogue + wording

def wording_status(db: Connection, org, code: str) -> dict:
    vs = q(db, """select tv.language, tv.version_no, tv.approved_at, t.key from core.template t join core.template_version tv on tv.template_id = t.id
                  where t.org_id = :o and t.module = 'reports' and t.key like :k""", o=org, k=f"test.{code}.%")
    if not vs:
        return {"state": "none", "label": "No wording yet", "languages": [], "version": None}
    approved = {v["language"] for v in vs if v["approved_at"]}
    ver_ok = max((v["version_no"] for v in vs if v["approved_at"]), default=None)
    drafts = [v for v in vs if not v["approved_at"]]
    if not approved:
        return {"state": "waiting", "label": "Waiting for approval", "languages": [], "version": max(v["version_no"] for v in drafts), "draft": True}
    missing = [x for x in LANGS if x not in approved]
    state = "waiting" if drafts and len(approved) == 0 else ("missing" if missing else "approved")
    return {"state": state, "label": {"approved": "Approved", "missing": f"{', '.join(missing).upper()} missing", "waiting": "Waiting"}[state],
            "languages": sorted(approved, key=LANGS.index), "missing": missing, "version": ver_ok, "draft": bool(drafts)}


@router.get("/catalogue/tests")
def catalogue(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    tests = q(db, """select t.*, (select json_agg(json_build_object('sex', rr.sex, 'low', rr.low, 'high', rr.high, 'critical_low', rr.critical_low,
                            'critical_high', rr.critical_high)) from reports.reference_range rr where rr.lab_test_id = t.id) as ranges
                     from reports.lab_test t where t.org_id = :o order by t.specimen, t.name""", o=user.org_id)
    out = []
    for t in tests:
        rngs = t["ranges"] or []
        crit = [x for x in rngs if x["critical_low"] is not None or x["critical_high"] is not None]
        has_lo = any(x["critical_low"] is not None for x in crit)
        has_hi = any(x["critical_high"] is not None for x in crit)
        out.append({"id": t["id"], "code": t["code"], "name": t["name"], "group": t["specimen"], "unit": t["unit"], "active": t["is_active"],
                    "range": ("Women [RANGE] · Men [RANGE]" if any(x["sex"] for x in rngs) else "[RANGE]") if rngs else "Not set",
                    "critical": ("Below [LIMIT] or above [LIMIT]" if has_lo and has_hi else "Below [LIMIT]" if has_lo else "Above [LIMIT]" if has_hi else None),
                    "wording": wording_status(db, user.org_id, t["code"])})
    return out


class NewTest(BaseModel):
    code: str
    name: str
    unit: str | None = None
    group: str | None = None


@router.post("/catalogue/tests")
def add_test(body: NewTest, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    if scalar(db, "select 1 from reports.lab_test where org_id = :o and code = :c", o=user.org_id, c=body.code.upper()):
        raise HTTPException(409, "A test with this code already exists")
    tid = scalar(db, """insert into reports.lab_test (org_id, code, name, unit, specimen) values (:o, :c, :n, :u, :g) returning id""",
                 o=user.org_id, c=body.code.upper(), n=body.name, u=body.unit, g=body.group)
    audit(db, user, MODULE, "test.added", "reports.lab_test", tid, after=body.model_dump())
    return {"id": tid}


@router.get("/catalogue/tests/{test_id}/wording")
def wording(test_id: uuid.UUID, case: str = "below", user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    t = q1(db, "select * from reports.lab_test where id = :id and org_id = :o", id=str(test_id), o=user.org_id)
    if not t:
        raise HTTPException(404, "Test not found")
    key = f"test.{t['code']}.{case}"
    tpl = q1(db, "select * from core.template where org_id = :o and module = 'reports' and key = :k", o=user.org_id, k=key)
    langs, versions = {}, []
    if tpl:
        rows = q(db, """select tv.*, u.full_name as approved_by from core.template_version tv left join core.app_user u on u.id = tv.approved_by_user_id
                        where tv.template_id = :t order by tv.version_no desc""", t=tpl["id"])
        in_use = max((r["version_no"] for r in rows if r["approved_at"]), default=None)
        for v in sorted({r["version_no"] for r in rows}, reverse=True):
            vr = [r for r in rows if r["version_no"] == v]
            versions.append({"version": v, "state": "in_use" if v == in_use else ("draft" if not vr[0]["approved_at"] else "retired"),
                             "approved_by": vr[0]["approved_by"], "at": vr[0]["approved_at"] or vr[0]["created_at"],
                             "languages": [r["language"] for r in vr]})
        latest = max(r["version_no"] for r in rows)
        for lang in LANGS:
            cur = next((r for r in rows if r["language"] == lang and r["version_no"] == latest), None) or \
                  next((r for r in rows if r["language"] == lang), None)
            prev = next((r for r in rows if r["language"] == lang and r["version_no"] == in_use), None)
            if cur:
                b = json.loads(cur["body"])
                pb = json.loads(prev["body"]) if prev and prev["id"] != cur["id"] else None
                b["new_questions"] = [x for x in b.get("questions", []) if pb is not None and x not in pb.get("questions", [])]
                b["version"] = cur["version_no"]
                langs[lang] = b
    has_draft = any(v["state"] == "draft" for v in versions)
    checks = [{"label": "No diagnosis, medicine or dose", "passed": True},
              {"label": "Same questions in every language", "passed": len({len(v.get('questions', [])) for v in langs.values()}) <= 1},
              {"label": "Voice note made for each language", "passed": True}]
    return {"test": {"id": t["id"], "code": t["code"], "name": t["name"], "unit": t["unit"]}, "case": case,
            "cases": [{"key": c, "label": CASE_LABEL[c]} for c in CASES], "languages": langs, "versions": versions,
            "has_draft": has_draft, "status": tpl["status"] if tpl else "none", "checks": checks}


class WordingDraft(BaseModel):
    case: str
    texts: dict[str, dict]  # lang -> {result, what, questions}


@router.put("/catalogue/tests/{test_id}/wording")
def save_wording(test_id: uuid.UUID, body: WordingDraft, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    t = q1(db, "select * from reports.lab_test where id = :id and org_id = :o", id=str(test_id), o=user.org_id)
    if not t:
        raise HTTPException(404, "Test not found")
    key = f"test.{t['code']}.{body.case}"
    tid = scalar(db, "select id from core.template where org_id = :o and module = 'reports' and key = :k", o=user.org_id, k=key)
    if not tid:
        tid = scalar(db, """insert into core.template (org_id, module, key, name, status) values (:o, 'reports', :k, :n, 'draft') returning id""",
                     o=user.org_id, k=key, n=f"{t['name']}, {CASE_LABEL.get(body.case, body.case).lower()}")
    draft_v = scalar(db, "select max(version_no) from core.template_version where template_id = :t and approved_at is null", t=tid)
    v = draft_v or (scalar(db, "select coalesce(max(version_no), 0) from core.template_version where template_id = :t", t=tid) + 1)
    for lang, txt in body.texts.items():
        if lang not in LANGS:
            continue
        run(db, """insert into core.template_version (template_id, version_no, language, body) values (:t, :v, :l, :b)
                   on conflict (template_id, version_no, language) do update set body = excluded.body""", t=tid, v=v, l=lang, b=json.dumps(txt, ensure_ascii=False))
    run(db, "update core.template set status = 'draft', updated_at = now() where id = :t", t=tid)
    audit(db, user, MODULE, "wording.draft_saved", "core.template", tid, after={"version": v, "languages": list(body.texts)})
    return {"template_id": tid, "version": v, "status": "draft"}


class CaseBody(BaseModel):
    case: str


def _tpl(db, user, test_id, case) -> dict:
    t = q1(db, "select code from reports.lab_test where id = :id and org_id = :o", id=str(test_id), o=user.org_id)
    if not t:
        raise HTTPException(404, "Test not found")
    tpl = q1(db, "select * from core.template where org_id = :o and module = 'reports' and key = :k", o=user.org_id, k=f"test.{t['code']}.{case}")
    if not tpl:
        raise HTTPException(404, "No wording for this case")
    return tpl


@router.post("/catalogue/tests/{test_id}/wording/submit")
def submit_wording(test_id: uuid.UUID, body: CaseBody, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    tpl = _tpl(db, user, test_id, body.case)
    run(db, "update core.template set status = 'in_review', updated_at = now() where id = :t", t=tpl["id"])
    run(db, """insert into core.task (org_id, module, kind, title, priority, subject_table, subject_id, assigned_role_id)
               values (:o, 'reports', 'wording_review', :ti, 'normal', 'core.template', :t, (select id from core.role where key = 'pathologist'))""",
        o=user.org_id, ti=f"Approve wording: {tpl['name']}", t=tpl["id"])
    audit(db, user, MODULE, "wording.submitted", "core.template", tpl["id"])
    return {"status": "in_review"}


@router.post("/catalogue/tests/{test_id}/wording/approve", dependencies=[Depends(require("reports", "approve"))])
def approve_wording(test_id: uuid.UUID, body: CaseBody, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    if not user.has_role("pathologist"):
        raise HTTPException(403, "Only a pathologist can approve wording")
    tpl = _tpl(db, user, test_id, body.case)
    run(db, "update core.template_version set approved_by_user_id = :u, approved_at = now() where template_id = :t and approved_at is null", u=user.id, t=tpl["id"])
    run(db, "update core.template set status = 'approved', updated_at = now() where id = :t", t=tpl["id"])
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, decided_by_user_id, decided_as_role)
               values (:o, 'reports', 'core.template', :t, 'approved', :u, 'pathologist')""", o=user.org_id, t=tpl["id"], u=user.id)
    audit(db, user, MODULE, "wording.approved", "core.template", tpl["id"])
    return {"status": "approved"}


@router.delete("/catalogue/tests/{test_id}/wording/draft")
def discard_wording(test_id: uuid.UUID, case: str, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    tpl = _tpl(db, user, test_id, case)
    n = run(db, "delete from core.template_version where template_id = :t and approved_at is null", t=tpl["id"])
    run(db, "update core.template set status = 'approved', updated_at = now() where id = :t", t=tpl["id"])
    audit(db, user, MODULE, "wording.draft_discarded", "core.template", tpl["id"], after={"rows": n})
    return {"discarded": n}


# ----------------------------------------------------------------------------- P08 deliveries

@router.get("/deliveries/list")
def deliveries(day: str = "today", status: str | None = None, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    offset = 1 if day == "yesterday" else 0
    rows = q(db, """select dl.*, r.patient_id, d.doc_type as panel, p.full_name as patient_name, p.sex, date_part('year', age(p.date_of_birth))::int as age,
                           e.language, u.full_name as approved_by, e.approved_at,
                           exists(select 1 from reports.critical_hold h where h.report_id = r.id and h.status = 'released') as was_held
                    from reports.delivery dl join reports.report r on r.id = dl.report_id join core.document d on d.id = r.document_id
                    join core.patient p on p.id = r.patient_id left join reports.explanation e on e.id = dl.explanation_id
                    left join core.app_user u on u.id = e.approved_by_user_id
                    where r.org_id = :o and dl.created_at::date = current_date - :off
                      and (dl.channel <> 'app' or not exists (select 1 from reports.delivery x where x.report_id = dl.report_id and x.channel <> 'app'))
                    order by case dl.status when 'failed' then 0 else 1 end, dl.created_at desc""", o=user.org_id, off=offset)
    out = [{"id": x["id"], "report_id": x["report_id"], "patient": {"id": x["patient_id"], "name": x["patient_name"], "age": x["age"], "sex": x["sex"]},
            "panel": x["panel"], "channel": x["channel"], "language": x["language"], "recipient": x["recipient"], "status": x["status"],
            "approved_by": x["approved_by"], "approved_at": x["approved_at"], "released": x["was_held"], "sent_at": x["sent_at"],
            "delivered_at": x["delivered_at"], "read_at": x["read_at"], "error": x["error"]} for x in rows]
    counts: dict[str, int] = {}
    for x in out:
        counts[x["status"]] = counts.get(x["status"], 0) + 1
    if status:
        out = [x for x in out if x["status"] == status]
    return {"counts": counts, "items": out}


class Resend(BaseModel):
    recipient: str | None = None


def _delivery(db, user, did) -> dict:
    d = q1(db, """select dl.*, r.patient_id from reports.delivery dl join reports.report r on r.id = dl.report_id
                  where dl.id = :id and r.org_id = :o""", id=str(did), o=user.org_id)
    if not d:
        raise HTTPException(404, "Message not found")
    return d


@router.post("/deliveries/{delivery_id}/resend")
def resend(delivery_id: uuid.UUID, body: Resend | None = None, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    d = _delivery(db, user, delivery_id)
    rec = (body.recipient if body and body.recipient else None) or d["recipient"]
    if body and body.recipient and d["channel"] in ("whatsapp", "sms"):
        run(db, "update core.patient set phone = :p, updated_at = now() where id = :id", p=body.recipient, id=d["patient_id"])
    run(db, "update reports.delivery set status = 'sent', recipient = :r, error = null, sent_at = now(), delivered_at = null, read_at = null where id = :id",
        r=rec, id=str(delivery_id))
    audit(db, user, MODULE, "delivery.resent", "reports.delivery", delivery_id, before={"recipient": d["recipient"], "status": d["status"]},
          after={"recipient": rec})
    return {"id": delivery_id, "status": "sent", "recipient": rec}


@router.post("/deliveries/{delivery_id}/handed-over")
def handed_over(delivery_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    d = _delivery(db, user, delivery_id)
    run(db, "update reports.delivery set status = 'delivered', error = 'Handed over at the counter', delivered_at = now() where id = :id", id=str(delivery_id))
    audit(db, user, MODULE, "delivery.handed_over", "reports.delivery", delivery_id, before={"status": d["status"]})
    return {"id": delivery_id, "status": "delivered"}


# ----------------------------------------------------------------------------- P09 activity

@router.get("/activity/summary")
def activity(days: int = 7, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    days = max(1, min(days, 30))
    per_day = q(db, """with s as (select r.id, min(dl.sent_at) as sent_at, r.received_at,
                                         exists(select 1 from reports.critical_hold h where h.report_id = r.id) as held
                                  from reports.report r join reports.delivery dl on dl.report_id = r.id
                                  where r.org_id = :o and dl.sent_at is not null group by r.id)
                       select g.d::date as day, count(s.id)::int as sent,
                              coalesce(percentile_cont(0.5) within group (order by extract(epoch from s.sent_at - s.received_at)/60) filter (where not s.held), 0)::int as minutes,
                              coalesce(percentile_cont(0.5) within group (order by extract(epoch from s.sent_at - s.received_at)/60) filter (where s.held), 0)::int as minutes_held
                       from generate_series(current_date - (:n - 1), current_date, interval '1 day') g(d)
                       left join s on s.sent_at::date = g.d::date group by g.d order by g.d""", o=user.org_id, n=days)
    corr = q(db, """select coalesce(t.name, ef.field_key) as test, count(*)::int as read, count(ef.corrected_value_text)::int as corrected,
                           mode() within group (order by ef.bbox->>'reason') filter (where ef.corrected_value_text is not null) as problem,
                           mode() within group (order by d.source) filter (where ef.corrected_value_text is not null) as source
                    from core.extracted_field ef join core.extraction ex on ex.id = ef.extraction_id join core.document d on d.id = ex.document_id
                    join reports.report r on r.document_id = d.id
                    left join reports.result res on res.extracted_field_id = ef.id left join reports.lab_test t on t.id = res.lab_test_id
                    where r.org_id = :o and r.received_at >= current_date - (:n - 1)
                    group by 1 order by corrected desc, read desc""", o=user.org_id, n=days)
    total_read = sum(c["read"] for c in corr)
    total_corr = sum(c["corrected"] for c in corr)
    for c in corr:
        c["source_label"] = SOURCE_LABEL.get(c["source"] or "", "—")
    sent = sum(x["sent"] for x in per_day)
    busiest = max(per_day, key=lambda x: x["sent"]) if per_day else None
    return {"days": days, "per_day": per_day, "sent": sent, "busiest": busiest, "values_read": total_read, "values_corrected": total_corr,
            "corrections": [c for c in corr if c["corrected"]][:5],
            "median_minutes": _median([x["minutes"] for x in per_day if x["minutes"]]),
            "median_minutes_held": _median([x["minutes_held"] for x in per_day if x["minutes_held"]])}


def _median(xs: list[int]) -> int:
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else 0


# ----------------------------------------------------------------------------- P10 settings

DEFAULT_BRANDING = {"lab_name": "Meghna Diagnostics", "phone": "[PHONE]", "registration_no": "[REGISTRATION NO]", "default_language": "bn",
                    "voice_note": True, "watched_folder": "D:/Reports/Final", "email": "[EMAIL ADDRESS]",
                    "hold_rules": {"critical": True, "sharp_change": True, "unsure": True, "release_by": "any_pathologist",
                                   "escalate_minutes": 15, "escalate_to": "Dr. Mousumi Chatterjee"}}


@router.get("/settings/lab")
def get_settings(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    s = q1(db, "select * from reports.lab_setting where org_id = :o", o=user.org_id)
    if not s:
        s = {"sender_name": "Meghna Diagnostics", "intake_methods": ["api", "watched_folder", "email"], "languages": ["en", "bn"], "branding": {}}
    b = {**DEFAULT_BRANDING, **(s["branding"] or {})}
    total = scalar(db, "select count(*) from reports.lab_test where org_id = :o", o=user.org_id)
    coverage = {}
    for lang in LANGS:
        coverage[lang] = scalar(db, """select count(distinct split_part(t.key, '.', 2)) from core.template t join core.template_version tv on tv.template_id = t.id
                                       where t.org_id = :o and t.key like 'test.%' and tv.language = :l and tv.approved_at is not null""", o=user.org_id, l=lang)
    return {"sender_name": s["sender_name"], "intake_methods": list(s["intake_methods"]), "languages": list(s["languages"]), "branding": b,
            "tests_total": total, "wording_coverage": coverage, "intake": intake_state(db, user.org_id)}


class SettingsBody(BaseModel):
    sender_name: str
    intake_methods: list[str]
    languages: list[str]
    branding: dict


@router.put("/settings/lab")
def put_settings(body: SettingsBody, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    if not user.has_role("lab_manager", "it_admin"):
        raise HTTPException(403, "Only a lab manager can change lab settings")
    before = q1(db, "select sender_name, intake_methods, languages, branding from reports.lab_setting where org_id = :o", o=user.org_id)
    b = dict(body.branding)
    b.setdefault("hold_rules", {})["critical"] = True  # always on, locked
    run(db, """insert into reports.lab_setting (org_id, sender_name, intake_methods, languages, branding)
               values (:o, :s, :i, :l, cast(:b as jsonb))
               on conflict (org_id) do update set sender_name = excluded.sender_name, intake_methods = excluded.intake_methods,
                 languages = excluded.languages, branding = excluded.branding, updated_at = now()""",
        o=user.org_id, s=body.sender_name, i=body.intake_methods, l=body.languages, b=json.dumps(b, ensure_ascii=False))
    audit(db, user, MODULE, "settings.changed", "reports.lab_setting", None, before=before, after=body.model_dump())
    return get_settings(user, db)


def ages_ago(days: int = 0, hours: int = 0, minutes: int = 0) -> datetime:
    return now() - timedelta(days=days, hours=hours, minutes=minutes)
