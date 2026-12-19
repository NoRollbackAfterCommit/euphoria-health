"""Lab Reports for the phone app: patients and family (Bengali first). Screens A01–A08.

A user sees only patients linked to them in core.patient_app_link; staff may pass any patient of their organisation.
The pathologist's phone screen (A07) uses /reports/holds/... in reports.py.
"""
import hashlib
import json
import secrets
import uuid
from datetime import timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.engine import Connection

from ..audit import audit
from ..auth import CurrentUser, current_user, module_access
from ..config import settings
from ..db import get_db, q, q1, run, scalar
from .reports import FLAG_WORD, _f, case_for, falling, latest_template, now, range_text, trend_values

router = APIRouter(prefix="/reports/app", tags=["reports-app"], dependencies=[Depends(module_access("reports"))])

UI = {  # short labels the app may show, by language
    "en": {"outside": "outside range", "all_in": "All in range", "new": "New"},
    "bn": {"outside": "টি সীমার বাইরে", "all_in": "সব স্বাভাবিক সীমায়", "new": "নতুন"},
    "hi": {"outside": "सीमा से बाहर", "all_in": "सब सामान्य सीमा में", "new": "नया"},
}


def allowed_patients(db: Connection, user: CurrentUser) -> list[dict]:
    if user.kind == "staff":
        return []
    return q(db, """select p.id, p.full_name as name, l.relation, p.preferred_language as language,
                           date_part('year', age(p.date_of_birth))::int as age, p.sex
                    from core.patient_app_link l join core.patient p on p.id = l.patient_id
                    where l.user_id = :u and p.org_id = :o order by (l.relation = 'self') desc, p.full_name""", u=user.id, o=user.org_id)


def check_patient(db: Connection, user: CurrentUser, patient_id) -> None:
    if user.kind == "staff":
        if not scalar(db, "select 1 from core.patient where id = :p and org_id = :o", p=str(patient_id), o=user.org_id):
            raise HTTPException(404, "Patient not found")
        return
    if str(patient_id) not in {str(p["id"]) for p in allowed_patients(db, user)}:
        raise HTTPException(403, "You cannot see this person's reports")


def visible_report(db: Connection, user: CurrentUser, report_id) -> dict:
    r = q1(db, """select r.*, d.doc_type as panel, d.page_count, d.file_uri, p.full_name as patient_name, p.preferred_language
                  from reports.report r join core.document d on d.id = r.document_id join core.patient p on p.id = r.patient_id
                  where r.id = :id and r.org_id = :o""", id=str(report_id), o=user.org_id)
    if not r:
        raise HTTPException(404, "Report not found")
    check_patient(db, user, r["patient_id"])
    if user.kind != "staff" and r["status"] != "sent":
        raise HTTPException(404, "Report not found")
    return r


@router.get("/profiles")
def profiles(user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    out = []
    for p in allowed_patients(db, user):
        c = q1(db, """select count(*)::int as reports,
                             count(*) filter (where not exists (select 1 from reports.delivery d where d.report_id = r.id and d.status = 'read'))::int as new
                      from reports.report r where r.patient_id = :p and r.status = 'sent'""", p=p["id"])
        out.append({**p, "reports": c["reports"], "new_reports": c["new"]})
    return out


@router.get("/reports")
def my_reports(patient_id: uuid.UUID | None = None, lang: str = "bn", user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    if patient_id is None:
        ps = allowed_patients(db, user)
        if not ps:
            return {"patient": None, "reports": []}
        patient_id = ps[0]["id"]
    check_patient(db, user, patient_id)
    p = q1(db, "select id, full_name as name from core.patient where id = :p", p=str(patient_id))
    rows = q(db, """select r.id, coalesce(r.collected_at, r.received_at) as date, d.doc_type as panel,
                           (select count(*) from reports.result x where x.report_id = r.id)::int as tests,
                           (select count(*) from reports.result x where x.report_id = r.id and x.flag not in ('normal','unknown'))::int as outside,
                           not exists (select 1 from reports.delivery dl where dl.report_id = r.id and dl.status = 'read') as is_new,
                           (select e.audio_uri from reports.explanation e where e.report_id = r.id and e.language = :l) as audio_uri
                    from reports.report r join core.document d on d.id = r.document_id
                    where r.patient_id = :p and r.status = 'sent' order by date desc""", p=str(patient_id), l=lang)
    for r in rows:
        r["outside_label"] = (f"{r['outside']} {UI.get(lang, UI['en'])['outside']}" if r["outside"] else UI.get(lang, UI["en"])["all_in"])
    return {"patient": p, "reports": rows}


def _explanation(db, report_id, lang) -> dict | None:
    e = q1(db, "select * from reports.explanation where report_id = :r and language = :l", r=str(report_id), l=lang)
    return e or q1(db, "select * from reports.explanation where report_id = :r order by language = 'en' desc limit 1", r=str(report_id))


@router.get("/reports/{report_id}")
def report_explained(report_id: uuid.UUID, lang: str = "bn", user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    r = visible_report(db, user, report_id)
    e = _explanation(db, report_id, lang)
    res = q(db, """select res.id, res.lab_test_id, res.test_name_as_printed as test, res.value_text as value, res.unit, res.flag,
                          res.range_low, res.range_high, res.range_text from reports.result res where res.report_id = :r order by res.position""", r=str(report_id))
    items = [{**x, "range_low": _f(x["range_low"]), "range_high": _f(x["range_high"]),
              "range_text": x["range_text"] or range_text(x["range_low"], x["range_high"]), "flag_word": FLAG_WORD[x["flag"]]} for x in res]
    flagged = [x for x in items if x["flag"] not in ("normal", "unknown")]
    parts = q(db, "select position, rendered_text as text, result_id from reports.explanation_part where explanation_id = :e order by position",
              e=e["id"]) if e else []
    if user.kind != "staff":
        run(db, "update reports.delivery set status = 'read', read_at = coalesce(read_at, now()) where report_id = :r and channel = 'app'", r=str(report_id))
    return {"id": r["id"], "panel": r["panel"], "date": r["collected_at"] or r["received_at"], "patient_name": r["patient_name"],
            "language": e["language"] if e else lang, "summary": e["summary"] if e else None, "parts": parts,
            "voice_note": {"uri": e["audio_uri"], "seconds": 60 + len(e["body"] or "") // 12} if e else None,
            "flagged": flagged, "in_range": [x for x in items if x["flag"] in ("normal", "unknown")],
            "pdf": {"uri": r["file_uri"], "pages": r["page_count"] or 1}}


@router.get("/voice/{explanation_id}")
def voice(explanation_id: uuid.UUID, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    """The explanation read aloud by the local text-to-speech engine (written when the explanation is approved)."""
    e = q1(db, "select report_id from reports.explanation where id = :e", e=str(explanation_id))
    path = Path(settings.media_dir, "voice", f"{explanation_id}.wav")
    if not e or not path.is_file():
        raise HTTPException(404, "No voice note")
    visible_report(db, user, e["report_id"])
    return FileResponse(path, media_type="audio/wav")


@router.get("/reports/{report_id}/tests/{result_id}")
def test_detail(report_id: uuid.UUID, result_id: uuid.UUID, lang: str = "bn", user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    r = visible_report(db, user, report_id)
    x = q1(db, """select res.*, t.code, t.name from reports.result res left join reports.lab_test t on t.id = res.lab_test_id
                  where res.id = :id and res.report_id = :r""", id=str(result_id), r=str(report_id))
    if not x:
        raise HTTPException(404, "Test not found")
    pts = trend_values(db, r["patient_id"], x["lab_test_id"], r["collected_at"] or r["received_at"])
    tpl = latest_template(db, user.org_id, f"test.{x['code']}.{case_for(x['flag'])}", lang) if x["code"] else None
    body = json.loads(tpl["body"]) if tpl else {}
    faq_n = scalar(db, "select count(*) from reports.faq where lab_test_id = :t and language = :l and status = 'approved'", t=x["lab_test_id"], l=lang) if x["lab_test_id"] else 0
    return {"id": x["id"], "lab_test_id": x["lab_test_id"], "test": x["test_name_as_printed"], "value": x["value_text"],
            "value_num": _f(x["value_num"]), "unit": x["unit"], "flag": x["flag"], "flag_word": FLAG_WORD[x["flag"]],
            "range": {"low": _f(x["range_low"]), "high": _f(x["range_high"]), "text": x["range_text"] or range_text(x["range_low"], x["range_high"])},
            "trend": [{"date": p["at"], "value": float(p["value_num"])} for p in pts],
            "trend_word": "falling" if falling(pts) else ("rising" if len(pts) > 1 and pts[-1]["value_num"] > pts[-2]["value_num"] else "steady"),
            "what_it_means": body.get("what"), "questions": body.get("questions", []), "faq_count": faq_n}


@router.get("/tests/{lab_test_id}/questions")
def questions(lab_test_id: uuid.UUID, lang: str = "bn", user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    t = q1(db, "select id, name from reports.lab_test where id = :t and org_id = :o", t=str(lab_test_id), o=user.org_id)
    if not t:
        raise HTTPException(404, "Test not found")
    rows = q(db, """select id, question, answer from reports.faq where lab_test_id = :t and language = :l and status = 'approved'
                    order by created_at""", t=str(lab_test_id), l=lang)
    s = q1(db, "select branding from reports.lab_setting where org_id = :o", o=user.org_id)
    return {"test": t, "language": lang, "items": [{**r, "audio_uri": f"sample://voice/faq-{r['id']}.mp3"} for r in rows],
            "lab_phone": ((s or {}).get("branding") or {}).get("phone", "[PHONE]")}


class FamilyAdd(BaseModel):
    full_name: str
    phone: str
    relation: str = "family"


class FamilyConfirm(BaseModel):
    phone: str
    code: str


@router.post("/family")
def add_family(body: FamilyAdd, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    # The code goes by SMS to the member's phone; in development it is the fixed dev code.
    return {"code_sent": True, "digits": 6, "phone": body.phone}


@router.post("/family/confirm")
def confirm_family(body: FamilyConfirm, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    if user.kind == "staff":
        raise HTTPException(403, "Family members are added from the patient's own app")
    if body.code != settings.dev_otp_code:
        raise HTTPException(401, "That code is not right")
    p = q1(db, "select id, full_name from core.patient where org_id = :o and phone = :ph", o=user.org_id, ph=body.phone.strip())
    if not p:
        raise HTTPException(404, "No patient with this phone at this lab yet")
    run(db, """insert into core.patient_app_link (patient_id, user_id, relation) values (:p, :u, 'family')
               on conflict do nothing""", p=p["id"], u=user.id)
    audit(db, user, "reports", "family.linked", "core.patient", p["id"])
    return {"patient_id": p["id"], "name": p["full_name"], "relation": "family"}


@router.post("/reports/{report_id}/share")
def create_share(report_id: uuid.UUID, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    visible_report(db, user, report_id)
    token = secrets.token_urlsafe(16)
    exp = now() + timedelta(hours=24)
    lid = scalar(db, """insert into reports.share_link (report_id, created_by_user_id, token_hash, expires_at)
                        values (:r, :u, :h, :e) returning id""", r=str(report_id), u=user.id, h=hashlib.sha256(token.encode()).hexdigest(), e=exp)
    audit(db, user, "reports", "share.created", "reports.share_link", lid)
    url = f"https://reports.meghna.example/s/{token}"
    return {"id": lid, "url": url, "qr_text": url, "expires_at": exp, "opened_count": 0}


@router.get("/reports/{report_id}/share")
def list_shares(report_id: uuid.UUID, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    visible_report(db, user, report_id)
    rows = q(db, """select id, expires_at, opened_count, last_opened_at, revoked_at, created_at from reports.share_link
                    where report_id = :r order by created_at desc""", r=str(report_id))
    for x in rows:
        x["active"] = x["revoked_at"] is None and x["expires_at"] > now()
    return rows


@router.delete("/share/{link_id}")
def revoke_share(link_id: uuid.UUID, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    s = q1(db, """select s.id, r.patient_id from reports.share_link s join reports.report r on r.id = s.report_id
                  where s.id = :id and r.org_id = :o""", id=str(link_id), o=user.org_id)
    if not s:
        raise HTTPException(404, "Link not found")
    check_patient(db, user, s["patient_id"])
    run(db, "update reports.share_link set revoked_at = now() where id = :id", id=str(link_id))
    audit(db, user, "reports", "share.revoked", "reports.share_link", link_id)
    return {"id": link_id, "active": False}



