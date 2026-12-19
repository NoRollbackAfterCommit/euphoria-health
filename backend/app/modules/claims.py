"""Claims: prepare and check insurance claim files from admission to settlement (web screens P01–P10).

The suite prepares and checks; staff still submit on the payer's own portal. Package codes, rates and amounts are
placeholders ([PACKAGE CODE], [RATE], [AMOUNT]) until the hospital enters official values.
Ward-nurse phone endpoints are in claims_app.py.
"""
import json
import re
import uuid
from collections import Counter
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy.engine import Connection

from ..ai import Ctx, gateway
from ..ai.documents import read_document, save_reading
from ..audit import audit
from ..auth import CurrentUser, staff_only, module_access, require
from ..db import get_db, q, q1, run, scalar

router = APIRouter(prefix="/claims", tags=["claims"], dependencies=[Depends(module_access("claims"))])
MODULE = "claims"

# doc_type -> label, who provides it, when it is needed
DOCS = {
    "card": ("Insurance card copy", "Insurance desk", "At admission"),
    "id_proof": ("Photo identity proof", "Insurance desk", "At admission"),
    "preauth": ("Pre-authorisation approval", "Insurance desk", "Before surgery"),
    "admission_note": ("Admission note", "Treating doctor", "Day of admission"),
    "xray_pre": ("X-ray before surgery, with report", "Radiology", "Before surgery"),
    "xray_knee": ("Knee X-ray with report", "Radiology", "Before surgery"),
    "usg": ("Ultrasound report", "Radiology", "Before surgery"),
    "blood_test": ("Blood test reports", "Laboratory", "Before surgery"),
    "consent": ("Signed consent form", "Ward nurse", "Before surgery"),
    "op_note": ("Operation note", "Surgeon", "Day of surgery"),
    "anaesthesia": ("Anaesthesia record", "Anaesthetist", "Day of surgery"),
    "implant_invoice": ("Implant invoice and sticker", "Ward nurse", "Day of surgery"),
    "lens_sticker": ("Lens invoice and sticker", "Ward nurse", "Day of surgery"),
    "stent_sticker": ("Stent invoice and sticker", "Cath lab", "Day of procedure"),
    "angiogram": ("Angiogram report", "Cath lab", "Before procedure"),
    "eye_exam": ("Eye examination with lens power", "Eye OPD", "Before surgery"),
    "anc_card": ("Antenatal card", "Ward nurse", "At admission"),
    "birth_note": ("Delivery and birth note", "Treating doctor", "Day of delivery"),
    "biopsy": ("Biopsy report", "Pathology", "Before discharge"),
    "xray_post": ("X-ray after surgery, with report", "Radiology", "Before discharge"),
    "nursing_chart": ("Nursing chart", "Ward nurse", "During stay"),
    "progress_note": ("Progress notes", "Treating doctor", "During stay"),
    "discharge_summary": ("Discharge summary", "Treating doctor", "Day of discharge"),
    "final_bill": ("Final bill with break-up", "Billing", "Day of discharge"),
}
FIELD_LABEL = {"admission_date": "admission date", "side": "side of the operation", "patient_name": "name", "age": "age"}
READINESS_WORD = {"not_ready": "Not ready", "needs_fixes": "Needs fixes", "ready": "Ready"}
STEPS = ["Claim file", "Readiness check", "Bill check", "Approve", "Submitted", "Settled"]
PAYER_KIND = {"government": "Government scheme", "tpa": "Private insurer", "insurer": "Private insurer"}


def doc_meta(doc_type: str, item: dict | None = None) -> dict:
    lab, who, when = DOCS.get(doc_type, (doc_type.replace("_", " ").capitalize(), "Insurance desk", "Before discharge"))
    item = item or {}
    return {"label": item.get("label", lab), "who": item.get("who", who), "when": item.get("when", when)}


def page_label(doc_type: str | None, page_no: int | None) -> str:
    lab = doc_meta(doc_type or "document")["label"]
    short = {"Insurance card copy": "Card", "Final bill with break-up": "Final bill", "Signed consent form": "Consent form",
             "Implant invoice and sticker": "Implant invoice"}.get(lab, lab.split(",")[0])
    return f"{short}, p. {page_no or 1}"


def get_claim(db: Connection, user: CurrentUser, claim_id) -> dict:
    c = q1(db, """select c.*, p.full_name as patient_name, p.sex, p.mrn, date_part('year', age(p.date_of_birth))::int as age,
                         s.name as scheme_name, s.key as scheme_key, s.payer_kind, pk.name as package_name, pk.specialty,
                         e.bed, e.admitted_at, e.discharged_at, w.name as ward_name, w.code as ward_code, w.id as ward_id,
                         du.full_name as doctor, ou.full_name as owner, au.full_name as approved_by
                  from claims.claim c join core.patient p on p.id = c.patient_id join claims.scheme s on s.id = c.scheme_id
                  left join claims.package pk on pk.id = c.package_id left join core.encounter e on e.id = c.encounter_id
                  left join core.ward w on w.id = e.ward_id left join core.app_user du on du.id = e.attending_user_id
                  left join core.app_user ou on ou.id = c.owner_user_id left join core.app_user au on au.id = c.approved_by_user_id
                  where c.id = :id and c.org_id = :o""", id=str(claim_id), o=user.org_id)
    if not c:
        raise HTTPException(404, "Claim not found")
    return c


def step_of(c: dict) -> int:
    st = c["status"]
    if st in ("settled", "rejected"):
        return 5
    if st in ("submitted", "queried"):
        return 4
    if st == "approved" or (st == "ready" and c["readiness"] == "ready"):
        return 3
    if c.get("has_check"):
        return 2 if c["readiness"] != "not_ready" else 1
    return 0


def header(db: Connection, c: dict) -> dict:
    c["has_check"] = bool(scalar(db, "select 1 from claims.readiness_check where claim_id = :c limit 1", c=c["id"]))
    today = date.today()
    return {"id": c["id"], "status": c["status"], "readiness": c["readiness"], "readiness_word": READINESS_WORD[c["readiness"]],
            "patient": {"id": c["patient_id"], "name": c["patient_name"], "age": c["age"], "sex": c["sex"], "mrn": c["mrn"]},
            "ward": c["ward_name"], "ward_code": c["ward_code"], "bed": c["bed"], "doctor": c["doctor"],
            "scheme": {"id": c["scheme_id"], "name": c["scheme_name"], "kind": PAYER_KIND.get(c["payer_kind"], c["payer_kind"]), "payer_kind": c["payer_kind"]},
            "package": {"id": c["package_id"], "name": c["package_name"], "code": "[PACKAGE CODE]", "rate": "[RATE]", "specialty": c["specialty"]},
            "card_or_policy_no": c["card_or_policy_no"], "expected_discharge_on": c["expected_discharge_on"],
            "discharge_today": c["expected_discharge_on"] == today, "owner": c["owner"], "approved_by": c["approved_by"],
            "approved_at": c["approved_at"], "payer_reference": c["payer_reference"], "submitted_at": c["submitted_at"],
            "admitted_at": c["admitted_at"], "step": step_of(c), "steps": STEPS}


def checklist_items(db: Connection, package_id) -> tuple[dict | None, list[dict]]:
    """Items of the latest approved rule pack version for a package."""
    v = q1(db, """select rv.*, rp.name as pack_name, rp.key from core.rule_pack rp join core.rule_pack_version rv on rv.id = rp.current_version_id
                  where rp.module = 'claims' and rv.id in (select rule_pack_version_id from claims.checklist_item where package_id = :p)
                  order by rv.version_no desc limit 1""", p=str(package_id))
    if not v:
        return None, []
    items = (v["definition"] or {}).get("items", [])
    return v, items


def item_map(db: Connection, claim_id) -> dict:
    rows = q(db, """select cd.doc_type, rv.definition from claims.claim_document cd join claims.checklist_item ci on ci.id = cd.checklist_item_id
                    join core.rule_pack_version rv on rv.id = ci.rule_pack_version_id where cd.claim_id = :c""", c=str(claim_id))
    out = {}
    for r in rows:
        for it in (r["definition"] or {}).get("items", []):
            out.setdefault(it["doc_type"], it)
    return out


# ----------------------------------------------------------------------------- P01 queue

@router.get("/summary")
def summary(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    rows = q(db, """select readiness, status, expected_discharge_on from claims.claim where org_id = :o
                    and status in ('open','checking','needs_fixes','ready','approved')""", o=user.org_id)
    today = date.today()
    nxt = q1(db, """select c.id from claims.claim c where c.org_id = :o and c.status in ('open','checking','needs_fixes','ready')
                    and c.readiness <> 'ready' and c.expected_discharge_on >= current_date
                    order by c.expected_discharge_on, case c.readiness when 'not_ready' then 0 else 1 end, c.created_at limit 1""", o=user.org_id)
    next_claim = None
    if nxt:
        c = get_claim(db, user, nxt["id"])
        f = latest_findings(db, nxt["id"])
        k = Counter(x["kind"] for x in f if x["status"] == "open")
        next_claim = {**header(db, c), "fix_count": sum(k.values()), "by_kind": dict(k)}
    queries = scalar(db, """select count(*) from claims.payer_query pq join claims.claim c on c.id = pq.claim_id
                            where c.org_id = :o and pq.status = 'open'""", o=user.org_id)
    return {"open": len(rows), "not_ready": sum(r["readiness"] == "not_ready" for r in rows),
            "needs_fixes": sum(r["readiness"] == "needs_fixes" for r in rows), "ready": sum(r["readiness"] == "ready" for r in rows),
            "discharge_today": sum(r["expected_discharge_on"] == today for r in rows), "open_queries": queries, "next": next_claim}


def fix_text(db: Connection, c: dict) -> str:
    if c["status"] == "approved":
        return "Reference not recorded" if not c["payer_reference"] else "Reference recorded"
    if c["readiness"] == "ready":
        return "Waiting for approval"
    f = [x for x in latest_findings(db, c["id"]) if x["status"] == "open"]
    if not f:
        miss = scalar(db, "select count(*) from claims.claim_document where claim_id = :c and state in ('missing','unreadable')", c=c["id"])
        return f"{miss} document{'s' if miss != 1 else ''} missing" if miss else "Run the readiness check"
    k = Counter(x["kind"] for x in f)
    if len(k) == 1:
        kind, n = next(iter(k.items()))
        return {"missing_document": f"{n} document{'s' if n > 1 else ''} missing", "mismatch": f"{n} value{'s do' if n > 1 else ' does'} not match",
                "bill_outside_package": f"{n} bill line{'s' if n > 1 else ''} outside package", "unreadable": f"{n} page{'s' if n > 1 else ''} cannot be read"}.get(kind, f"{n} to fix")
    return f"{len(f)} things to fix"


@router.get("/queue")
def queue(readiness: str | None = None, scheme: str | None = None, discharge_today: bool = False,
          user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    ids = q(db, """select c.id from claims.claim c join claims.scheme s on s.id = c.scheme_id where c.org_id = :o
                   and c.status in ('open','checking','needs_fixes','ready','approved')
                   and (cast(:r as text) is null or c.readiness = :r)
                   and (cast(:s as text) is null or (:s = 'government' and s.payer_kind = 'government') or (:s = 'private' and s.payer_kind <> 'government'))
                   and (not :dt or c.expected_discharge_on = current_date)
                   order by case c.readiness when 'not_ready' then 0 when 'needs_fixes' then 1 else 2 end, c.status = 'approved',
                            c.expected_discharge_on nulls last""", o=user.org_id, r=readiness, s=scheme, dt=discharge_today)
    out = []
    for x in ids:
        c = get_claim(db, user, x["id"])
        h = header(db, c)
        docs = q1(db, "select count(*)::int total, count(*) filter (where state = 'present')::int present from claims.claim_document where claim_id = :c", c=c["id"])
        out.append({**h, "next_step": fix_text(db, c), "documents": docs})
    return out


# ----------------------------------------------------------------------------- P02 start a claim

@router.get("/schemes")
def schemes(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    ss = q(db, "select id, key, name, payer_kind from claims.scheme where org_id = :o order by payer_kind = 'government' desc, name", o=user.org_id)
    for s in ss:
        s["kind"] = PAYER_KIND.get(s["payer_kind"], s["payer_kind"])
        s["packages"] = [{**p, "code": "[PACKAGE CODE]", "rate": "[RATE]"} for p in
                         q(db, "select id, name, specialty from claims.package where scheme_id = :s and is_active order by name", s=s["id"])]
    owners = q(db, """select distinct u.id, u.full_name from core.app_user u join core.user_role ur on ur.user_id = u.id join core.role r on r.id = ur.role_id
                      where u.org_id = :o and r.key = 'insurance_desk' order by u.full_name""", o=user.org_id)
    return {"schemes": ss, "owners": owners}


@router.get("/patients")
def find_patients(q_: str | None = Query(None, alias="q"), user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    return q(db, """select p.id, p.full_name as name, p.mrn, p.sex, date_part('year', age(p.date_of_birth))::int as age,
                           e.id as encounter_id, e.bed, w.name as ward, e.admitted_at, u.full_name as doctor,
                           exists(select 1 from claims.claim c where c.encounter_id = e.id) as has_claim
                    from core.patient p join core.encounter e on e.patient_id = p.id and e.discharged_at is null
                    left join core.ward w on w.id = e.ward_id left join core.app_user u on u.id = e.attending_user_id
                    where p.org_id = :o and (cast(:q as text) is null or p.full_name ilike '%' || :q || '%' or p.mrn ilike '%' || :q || '%'
                          or e.bed = :q) order by has_claim, e.admitted_at desc limit 20""", o=user.org_id, q=q_)


class Preview(BaseModel):
    package_id: uuid.UUID


@router.post("/checklist-preview")
def checklist_preview(body: Preview, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    if not scalar(db, "select 1 from claims.package pk join claims.scheme s on s.id = pk.scheme_id where pk.id = :p and s.org_id = :o",
                  p=str(body.package_id), o=user.org_id):
        raise HTTPException(404, "Package not found")
    v, items = checklist_items(db, body.package_id)
    if not v:
        raise HTTPException(409, "This package has no approved checklist yet")
    return {"rule_pack": v["pack_name"], "version": v["version_no"],
            "items": [{**it, **doc_meta(it["doc_type"], it)} for it in items]}


class NewClaim(BaseModel):
    patient_id: uuid.UUID
    encounter_id: uuid.UUID | None = None
    scheme_id: uuid.UUID
    package_id: uuid.UUID
    card_or_policy_no: str | None = None
    owner_user_id: uuid.UUID | None = None
    expected_discharge_on: date | None = None


@router.post("")
def create_claim(body: NewClaim, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    if not scalar(db, "select 1 from core.patient where id = :p and org_id = :o", p=str(body.patient_id), o=user.org_id):
        raise HTTPException(404, "Patient not found")
    v, items = checklist_items(db, body.package_id)
    if not v:
        raise HTTPException(409, "This package has no approved checklist yet")
    cid = scalar(db, """insert into claims.claim (org_id, patient_id, encounter_id, scheme_id, package_id, card_or_policy_no, owner_user_id,
                                                  expected_discharge_on, status, readiness)
                        values (:o,:p,:e,:s,:pk,:card,:own,:d,'open','not_ready') returning id""",
                 o=user.org_id, p=str(body.patient_id), e=str(body.encounter_id) if body.encounter_id else None, s=str(body.scheme_id),
                 pk=str(body.package_id), card=body.card_or_policy_no, own=str(body.owner_user_id or user.id), d=body.expected_discharge_on)
    for it in items:
        ci = scalar(db, "select id from claims.checklist_item where rule_pack_version_id = :v and doc_type = :t limit 1", v=v["id"], t=it["doc_type"])
        run(db, "insert into claims.claim_document (claim_id, checklist_item_id, doc_type, state) values (:c,:ci,:t,'missing')", c=cid, ci=ci, t=it["doc_type"])
    ward_docs = [it for it in items if doc_meta(it["doc_type"], it)["who"] == "Ward nurse"]
    if ward_docs and body.encounter_id:
        run(db, """insert into core.task (org_id, module, kind, title, priority, patient_id, encounter_id, subject_table, subject_id, assigned_role_id)
                   values (:o,'claims','ward_checklist',:t,'normal',:p,:e,'claims.claim',:c,(select id from core.role where key = 'ward_nurse'))""",
            o=user.org_id, t=f"Collect {len(ward_docs)} claim documents", p=str(body.patient_id), e=str(body.encounter_id), c=cid)
    audit(db, user, MODULE, "claim.started", "claims.claim", cid, after={"rule_pack_version": v["version_no"], "documents": len(items)})
    return {"id": cid, "documents": len(items)}


# ----------------------------------------------------------------------------- P03 claim file

@router.get("/documents/{document_id}")
def view_document(document_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    d = q1(db, """select d.*, u.full_name as uploaded_by from core.document d left join core.app_user u on u.id = d.uploaded_by_user_id
                  where d.id = :id and d.org_id = :o""", id=str(document_id), o=user.org_id)
    if not d:
        raise HTTPException(404, "Document not found")
    fields = q(db, """select ef.field_key, ef.value_text, ef.confidence, ef.needs_check, dp.page_no, ef.bbox from core.extracted_field ef
                      join core.extraction ex on ex.id = ef.extraction_id left join core.document_page dp on dp.id = ef.page_id
                      where ex.document_id = :d order by dp.page_no""", d=str(document_id))
    return {"id": d["id"], "doc_type": d["doc_type"], "label": doc_meta(d["doc_type"] or "")["label"], "quality": d["quality"],
            "pages": d["page_count"] or 1, "source": d["source"], "uploaded_by": d["uploaded_by"], "received_at": d["received_at"],
            "fields": [{**f, "label": FIELD_LABEL.get(f["field_key"], f["field_key"]).capitalize(), "line": (f["bbox"] or {}).get("line")} for f in fields]}


@router.get("/{claim_id}")
def claim_file(claim_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    c = get_claim(db, user, claim_id)
    items = item_map(db, claim_id)
    fnd = {f["field_key"]: f for f in latest_findings(db, claim_id) if f["kind"] in ("missing_document", "unreadable")}
    docs = q(db, """select cd.*, d.page_count, d.received_at, d.source, u.full_name as added_by,
                           (select cr.status from claims.capture_request cr where cr.claim_document_id = cd.id order by cr.created_at desc limit 1) as request
                    from claims.claim_document cd left join core.document d on d.id = cd.document_id
                    left join core.app_user u on u.id = d.uploaded_by_user_id where cd.claim_id = :c
                    order by case cd.state when 'missing' then 0 when 'unreadable' then 1 else 2 end, cd.created_at""", c=str(claim_id))
    out = []
    for d in docs:
        m = doc_meta(d["doc_type"], items.get(d["doc_type"]))
        out.append({"id": d["id"], "doc_type": d["doc_type"], **m, "state": d["state"], "document_id": d["document_id"],
                    "pages": d["page_count"], "added_by": d["added_by"] or (m["who"] if d["document_id"] else None),
                    "added_at": d["provided_at"] or d["received_at"], "note": (fnd.get(d["doc_type"]) or {}).get("detail"),
                    "with_ward": d["request"] == "open"})
    counts = Counter(d["state"] for d in out)
    return {**header(db, c), "documents": out, "counts": {"all": len(out), **counts},
            "with_ward": sum(d["with_ward"] for d in out)}


@router.post("/{claim_id}/documents/{cd_id}/upload")
async def upload_document(claim_id: uuid.UUID, cd_id: uuid.UUID, file: UploadFile = File(...), user: CurrentUser = Depends(staff_only),
                          db: Connection = Depends(get_db)):
    c = get_claim(db, user, claim_id)
    cd = q1(db, "select * from claims.claim_document where id = :id and claim_id = :c", id=str(cd_id), c=str(claim_id))
    if not cd:
        raise HTTPException(404, "Checklist line not found")
    data = await file.read()
    doc = scalar(db, """insert into core.document (org_id, patient_id, encounter_id, source, doc_type, file_uri, mime_type, page_count, quality, uploaded_by_user_id)
                        values (:o,:p,:e,'upload',:t,:u,:m,1,'ok',:by) returning id""", o=user.org_id, p=c["patient_id"], e=c["encounter_id"],
                 t=cd["doc_type"], u=f"sample://claims/{uuid.uuid4()}-{file.filename}", m=file.content_type, by=user.id)
    ctx = Ctx(db, user.org_id, MODULE, "core.document", doc)
    res = read_document(data, file.content_type, cd["doc_type"], ctx=ctx)
    fields = save_reading(ctx, doc, res)
    state = "unreadable" if res.value.quality == "unreadable" else "present"
    run(db, "update claims.claim_document set document_id = :d, state = :s, provided_at = now(), updated_at = now() where id = :id",
        d=doc, s=state, id=str(cd_id))
    run(db, "update claims.capture_request set status = 'cancelled' where claim_document_id = :id and status = 'open'", id=str(cd_id))
    audit(db, user, MODULE, "document.added", "claims.claim_document", cd_id, after={"file": file.filename, "bytes": len(data), "fields": len(fields)})
    return {"id": cd_id, "state": state, "document_id": doc,
            "fields": [{"key": f.key, "value": f.value, "page": f.page, "confidence": f.confidence, "needs_check": f.needs_check} for f, _ in fields]}


class WardRequest(BaseModel):
    note: str | None = None


@router.post("/{claim_id}/documents/{cd_id}/request")
def request_ward(claim_id: uuid.UUID, cd_id: uuid.UUID, body: WardRequest | None = None, user: CurrentUser = Depends(staff_only),
                 db: Connection = Depends(get_db)):
    c = get_claim(db, user, claim_id)
    cd = q1(db, "select * from claims.claim_document where id = :id and claim_id = :c", id=str(cd_id), c=str(claim_id))
    if not cd:
        raise HTTPException(404, "Checklist line not found")
    existing = scalar(db, "select id from claims.capture_request where claim_document_id = :id and status = 'open'", id=str(cd_id))
    if existing:
        return {"id": existing, "status": "open", "already": True}
    nurse = scalar(db, """select u.id from core.app_user u join core.user_role ur on ur.user_id = u.id join core.role r on r.id = ur.role_id
                          where u.org_id = :o and r.key = 'ward_nurse' and u.full_name not like 'Demo%' limit 1""", o=user.org_id)
    cr = scalar(db, """insert into claims.capture_request (claim_document_id, ward_id, requested_by_user_id, assigned_to_user_id, status)
                       values (:cd,:w,:u,:n,'open') returning id""", cd=str(cd_id), w=c["ward_id"], u=user.id, n=nurse)
    label = doc_meta(cd["doc_type"])["label"]
    urgent = c["expected_discharge_on"] == date.today()
    run(db, """insert into core.task (org_id, module, kind, title, detail, priority, patient_id, encounter_id, subject_table, subject_id,
                                      assigned_to_user_id, assigned_role_id)
               values (:o,'claims','photograph_document',:t,:d,:pr,:p,:e,'claims.capture_request',:s,:n,(select id from core.role where key = 'ward_nurse'))""",
        o=user.org_id, t=f"Photograph: {label}" + (" (take again)" if cd["state"] == "unreadable" else ""), d=body.note if body else None,
        pr="urgent" if urgent else "high", p=c["patient_id"], e=c["encounter_id"], s=cr, n=nurse)
    audit(db, user, MODULE, "ward.photo_requested", "claims.capture_request", cr, after={"doc_type": cd["doc_type"]})
    return {"id": cr, "status": "open"}


# ----------------------------------------------------------------------------- P04 readiness check

def latest_check(db: Connection, claim_id) -> dict | None:
    return q1(db, """select rc.*, u.full_name as run_by, rv.version_no from claims.readiness_check rc left join core.app_user u on u.id = rc.run_by_user_id
                     left join core.rule_pack_version rv on rv.id = rc.rule_pack_version_id
                     where rc.claim_id = :c order by rc.started_at desc limit 1""", c=str(claim_id))


def latest_findings(db: Connection, claim_id) -> list[dict]:
    chk = latest_check(db, claim_id)
    if not chk:
        return []
    return q(db, "select * from claims.finding where readiness_check_id = :r order by case severity when 'blocker' then 0 when 'fix' then 1 else 2 end, title",
             r=chk["id"])


def fmt_val(key: str, v: str) -> str:
    if key == "admission_date":
        try:
            return datetime.strptime(v, "%Y-%m-%d").strftime("%-d %b %Y")
        except ValueError:
            return v
    return v


def run_check(db: Connection, org, claim_id, user_id=None) -> dict:
    """Fixed readiness rules over the claim file. Same input, same verdict."""
    c = q1(db, "select * from claims.claim where id = :c", c=str(claim_id))
    items = item_map(db, claim_id)
    prev = {(f["kind"], f["field_key"]): f for f in latest_findings(db, claim_id)}
    rv = scalar(db, """select ci.rule_pack_version_id from claims.claim_document cd join claims.checklist_item ci on ci.id = cd.checklist_item_id
                       where cd.claim_id = :c limit 1""", c=str(claim_id))
    chk = scalar(db, """insert into claims.readiness_check (claim_id, rule_pack_version_id, run_by_user_id) values (:c,:v,:u) returning id""",
                 c=str(claim_id), v=rv, u=user_id)
    found = []

    def add(kind, sev, title, detail, key, how, sources=()):
        p = prev.get((kind, key))
        status = p["status"] if p and p["status"] == "accepted" else "open"
        fid = scalar(db, """insert into claims.finding (readiness_check_id, kind, severity, title, detail, field_key, how_to_fix, status)
                            values (:r,:k,:s,:t,:d,:f,:h,:st) returning id""", r=chk, k=kind, s=sev, t=title, d=detail, f=key, h=how, st=status)
        for s in sources:
            run(db, """insert into claims.finding_source (finding_id, document_id, page_id, extracted_field_id, quote)
                       values (:f,:d,:p,:e,:q)""", f=fid, d=s.get("document_id"), p=s.get("page_id"), e=s.get("field_id"), q=s.get("quote"))
        found.append((kind, sev, status))

    for cd in q(db, "select * from claims.claim_document where claim_id = :c", c=str(claim_id)):
        m = doc_meta(cd["doc_type"], items.get(cd["doc_type"]))
        mandatory = items.get(cd["doc_type"], {}).get("mandatory", True)
        if cd["state"] == "missing" and mandatory:
            add("missing_document", "blocker", f"The {m['label'][0].lower() + m['label'][1:]} {'are' if ' and ' in m['label'] else 'is'} missing",
                items.get(cd["doc_type"], {}).get("why") or f"Needed {m['when'].lower()}.", cd["doc_type"],
                f"Ask {m['who'].lower() if m['who'] != 'Ward nurse' else 'the ward'} to {'photograph' if m['who'] == 'Ward nurse' else 'add'} it.")
        elif cd["state"] == "unreadable":
            add("unreadable", "blocker", f"The {m['label'][0].lower() + m['label'][1:]} cannot be read",
                "A page is blurred, so its signature and date cannot be confirmed.", cd["doc_type"],
                "Take the photo again in good light, with all four corners in view.",
                [{"document_id": cd["document_id"], "quote": "Blurred page"}] if cd["document_id"] else [])

    fields = q(db, """select ef.id, ef.field_key, coalesce(ef.corrected_value_text, ef.value_text) as v, dp.page_no, dp.id as page_id, d.id as document_id,
                             d.doc_type from claims.claim_document cd join core.document d on d.id = cd.document_id
                      join core.extraction ex on ex.document_id = d.id join core.extracted_field ef on ef.extraction_id = ex.id
                      left join core.document_page dp on dp.id = ef.page_id
                      where cd.claim_id = :c and cd.state = 'present' and ef.field_key in ('admission_date','side','patient_name','age')""", c=str(claim_id))
    by_key: dict[str, list] = {}
    for f in fields:
        by_key.setdefault(f["field_key"], []).append(f)
    for key, fs in by_key.items():
        vals = Counter(f["v"] for f in fs)
        if len(vals) < 2:
            continue
        common = vals.most_common(1)[0][0]
        odd = [f for f in fs if f["v"] != common]
        agree = [f for f in fs if f["v"] == common]
        a, b = agree[0], odd[0]
        title = "The name is spelled two ways" if key == "patient_name" else f"The {FIELD_LABEL[key]} differs"
        detail = f"{doc_meta(a['doc_type'])['label']} says {fmt_val(key, a['v'])}. {doc_meta(b['doc_type'])['label']} says {fmt_val(key, b['v'])}."
        who = doc_meta(b["doc_type"])["who"]
        how = {"Billing": "Check the admission register, then ask Billing to correct the bill.",
               "Treating doctor": "The treating doctor must correct the page and sign it again."}.get(who, f"Ask {who.lower()} to correct the page.")
        add("mismatch", "fix", title, detail, key, how,
            [{"document_id": f["document_id"], "page_id": f["page_id"], "field_id": f["id"], "quote": f["v"]} for f in agree + odd])

    lines = q(db, "select * from claims.bill_line where claim_id = :c and covered = 'outside_package' order by line_no", c=str(claim_id))
    if lines:
        add("bill_outside_package", "fix", f"{len(lines)} bill line{'s are' if len(lines) > 1 else ' is'} outside the package",
            ", ".join(x["description"] for x in lines) + ".", "bill", "Ask Billing to take the lines off, or record a payer approval.",
            [{"document_id": lines[0]["document_id"], "quote": x["description"]} for x in lines])

    open_ = [f for f in found if f[2] == "open"]
    verdict = "not_ready" if any(s == "blocker" for _, s, _ in open_) else ("needs_fixes" if open_ else "ready")
    run(db, "update claims.readiness_check set finished_at = now(), verdict = :v where id = :id", v=verdict, id=chk)
    if c["status"] not in ("approved", "submitted", "queried", "settled", "rejected"):
        run(db, "update claims.claim set readiness = :v, status = :s, updated_at = now() where id = :c", v=verdict,
            s="ready" if verdict == "ready" else "needs_fixes", c=str(claim_id))
    return {"id": chk, "verdict": verdict}


@router.post("/{claim_id}/check")
def run_readiness(claim_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    get_claim(db, user, claim_id)
    r = run_check(db, user.org_id, claim_id, user.id)
    audit(db, user, MODULE, "claim.checked", "claims.claim", claim_id, after=r)
    return check_result(claim_id, user, db)


@router.get("/{claim_id}/check")
def check_result(claim_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    c = get_claim(db, user, claim_id)
    chk = latest_check(db, claim_id)
    items = item_map(db, claim_id)
    out = []
    for i, f in enumerate(latest_findings(db, claim_id), 1):
        srcs = q(db, """select fs.*, d.doc_type, dp.page_no from claims.finding_source fs left join core.document d on d.id = fs.document_id
                        left join core.document_page dp on dp.id = fs.page_id where fs.finding_id = :f""", f=f["id"])
        who = doc_meta(f["field_key"], items.get(f["field_key"]))["who"] if f["kind"] in ("missing_document", "unreadable") else \
            ("Billing" if f["kind"] == "bill_outside_package" else None)
        if f["kind"] == "mismatch" and srcs:
            who = doc_meta(srcs[-1]["doc_type"] or "")["who"]
        seen, chips, quotes = set(), [], set()
        for s in srcs:
            if f["kind"] == "mismatch":
                if s["quote"] in quotes:
                    continue
                quotes.add(s["quote"])
            lab = page_label(s["doc_type"], s["page_no"])
            if s["doc_type"] and lab not in seen:
                seen.add(lab)
                chips.append({"label": lab, "document_id": s["document_id"]})
        if f["kind"] == "missing_document" and f["field_key"] in ("implant_invoice", "lens_sticker", "stent_sticker"):
            bill = scalar(db, "select document_id from claims.claim_document where claim_id = :c and doc_type = 'final_bill'", c=str(claim_id))
            if bill:
                chips.append({"label": "Final bill, p. 2", "document_id": bill})
        if f["kind"] == "bill_outside_package":  # point at the pages the outside lines are printed on
            lines = q(db, "select line_no, document_id from claims.bill_line where claim_id = :c and covered = 'outside_package' order by line_no", c=str(claim_id))
            chips = []
            for ln in lines:
                lab = f"Final bill, p. {(ln['line_no'] - 1) // 3 + 1}"
                if lab not in [c_["label"] for c_ in chips]:
                    chips.append({"label": lab, "document_id": ln["document_id"]})
        cd = scalar(db, "select id from claims.claim_document where claim_id = :c and doc_type = :t", c=str(claim_id), t=f["field_key"])
        out.append({"id": f["id"], "n": i, "kind": f["kind"], "severity": f["severity"], "title": f["title"], "detail": f["detail"],
                    "how_to_fix": f["how_to_fix"], "who": who, "status": f["status"], "sources": chips, "claim_document_id": cd})
    fixed = sum(f["status"] != "open" for f in out)
    docs = q1(db, "select count(*)::int n, coalesce(sum(d.page_count),0)::int pages from claims.claim_document cd join core.document d on d.id = cd.document_id where cd.claim_id = :c",
              c=str(claim_id))
    return {**header(db, c), "check": None if not chk else {"id": chk["id"], "verdict": chk["verdict"], "verdict_word": READINESS_WORD.get(chk["verdict"] or "", "Checking"),
                                                             "at": chk["finished_at"] or chk["started_at"], "rule_version": chk["version_no"],
                                                             "documents": docs["n"], "pages": docs["pages"]},
            "findings": out, "fixed": fixed, "total": len(out)}


class FindingStatus(BaseModel):
    status: str  # open | fixed | accepted


@router.patch("/findings/{finding_id}")
def set_finding(finding_id: uuid.UUID, body: FindingStatus, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    f = _finding(db, user, finding_id)
    if body.status not in ("open", "fixed", "accepted"):
        raise HTTPException(422, "Unknown status")
    run(db, "update claims.finding set status = :s, resolved_by_user_id = :u, resolved_at = case when :s = 'open' then null else now() end where id = :id",
        s=body.status, u=user.id, id=str(finding_id))
    audit(db, user, MODULE, "finding.status", "claims.finding", finding_id, before={"status": f["status"]}, after={"status": body.status})
    return {"id": finding_id, "status": body.status}


def _finding(db, user, finding_id) -> dict:
    f = q1(db, """select f.*, rc.claim_id from claims.finding f join claims.readiness_check rc on rc.id = f.readiness_check_id
                  join claims.claim c on c.id = rc.claim_id where f.id = :id and c.org_id = :o""", id=str(finding_id), o=user.org_id)
    if not f:
        raise HTTPException(404, "Finding not found")
    return f


# ----------------------------------------------------------------------------- P05 compare

@router.get("/findings/{finding_id}/compare")
def compare(finding_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    f = _finding(db, user, finding_id)
    c = get_claim(db, user, f["claim_id"])
    srcs = q(db, """select fs.*, d.doc_type, d.page_count, d.received_at, dp.page_no, ef.value_text, ef.confidence, ef.needs_check, ef.bbox
                    from claims.finding_source fs left join core.document d on d.id = fs.document_id
                    left join core.document_page dp on dp.id = fs.page_id left join core.extracted_field ef on ef.id = fs.extracted_field_id
                    where fs.finding_id = :f""", f=str(finding_id))
    vals = Counter(s["quote"] for s in srcs)
    sides = []
    for s in srcs:
        sides.append({"document_id": s["document_id"], "label": doc_meta(s["doc_type"] or "")["label"], "page_no": s["page_no"], "pages": s["page_count"],
                      "value": fmt_val(f["field_key"] or "", s["quote"] or ""), "raw": s["quote"], "agrees_with": vals[s["quote"]] - 1,
                      "check_this": vals[s["quote"]] == min(vals.values()) and len(vals) > 1, "added_at": s["received_at"],
                      "line": (s["bbox"] or {}).get("line", 6), "source": page_label(s["doc_type"], s["page_no"])})
    common = vals.most_common(1)[0][0] if vals else None
    main = [next((x for x in sides if x["raw"] == common), None), next((x for x in sides if x["raw"] != common), None)]
    main = [m for m in main if m]
    others = [x for x in sides if x not in main]
    all_f = latest_findings(db, f["claim_id"])
    ids = [str(x["id"]) for x in all_f]
    pos = ids.index(str(finding_id)) if str(finding_id) in ids else 0
    choices = [{"value": fmt_val(f["field_key"] or "", v), "raw": v, "fix": f"Ask {doc_meta(next(s['doc_type'] for s in srcs if s['quote'] != v))['who'].lower()} to correct "
                f"the {doc_meta(next(s['doc_type'] for s in srcs if s['quote'] != v))['label'].lower()}."} for v in vals]
    return {"finding": {"id": f["id"], "title": f["title"], "detail": f["detail"], "field": FIELD_LABEL.get(f["field_key"], f["field_key"]),
                        "status": f["status"], "kind": f["kind"]},
            "claim": header(db, c), "sides": main, "others": others, "choices": choices,
            "position": pos + 1, "total": len(ids), "prev_id": ids[pos - 1] if pos > 0 else None, "next_id": ids[pos + 1] if pos + 1 < len(ids) else None}


class Decision(BaseModel):
    value: str | None = None
    send_to: str | None = None  # Billing | Treating doctor | ...
    later: bool = False


@router.post("/findings/{finding_id}/decide")
def decide(finding_id: uuid.UUID, body: Decision, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    f = _finding(db, user, finding_id)
    if body.later:
        audit(db, user, MODULE, "finding.decide_later", "claims.finding", finding_id)
        return {"id": finding_id, "status": f["status"]}
    if not body.value:
        raise HTTPException(422, "Choose which value is right")
    to = body.send_to or "Billing"
    run(db, "update claims.finding set how_to_fix = :h where id = :id", h=f"{body.value} is right. Correction sent to {to}.", id=str(finding_id))
    c = q1(db, "select patient_id, encounter_id from claims.claim where id = :c", c=f["claim_id"])
    role = {"Billing": "billing_manager", "Treating doctor": "doctor"}.get(to, "billing_manager")
    run(db, """insert into core.task (org_id, module, kind, title, detail, priority, patient_id, encounter_id, subject_table, subject_id, assigned_role_id)
               values (:o,'claims','correct_document',:t,:d,'high',:p,:e,'claims.finding',:f,(select id from core.role where key = :r))""",
        o=user.org_id, t=f"Correct {FIELD_LABEL.get(f['field_key'], 'value')}: {body.value} is right", d=f["detail"], p=c["patient_id"],
        e=c["encounter_id"], f=str(finding_id), r=role)
    audit(db, user, MODULE, "finding.decided", "claims.finding", finding_id, after={"value": body.value, "send_to": to})
    return {"id": finding_id, "decided": body.value, "sent_to": to}


# ----------------------------------------------------------------------------- P06 bill check

@router.get("/{claim_id}/bill")
def bill(claim_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    c = get_claim(db, user, claim_id)
    lines = q(db, "select * from claims.bill_line where claim_id = :c order by case covered when 'outside_package' then 0 when 'unclear' then 1 else 2 end, line_no",
              c=str(claim_id))
    rv = q1(db, """select rv.version_no from claims.claim_document cd join claims.checklist_item ci on ci.id = cd.checklist_item_id
                   join core.rule_pack_version rv on rv.id = ci.rule_pack_version_id where cd.claim_id = :c limit 1""", c=str(claim_id))
    out = [{"id": x["id"], "line_no": x["line_no"], "description": x["description"], "amount": "[AMOUNT]", "covered": x["covered"],
            "covered_word": {"in_package": "Covered", "outside_package": "Outside package", "unclear": "Needs a document"}[x["covered"]],
            "note": x["note"], "source": f"Final bill, p. {(x['line_no'] - 1) // 3 + 1}", "document_id": x["document_id"]} for x in lines]
    k = Counter(x["covered"] for x in out)
    return {**header(db, c), "lines": out, "counts": {"all": len(out), **k},
            "totals": {"bill": "[AMOUNT]", "bill_lines": len(out), "outside": "[AMOUNT]", "outside_lines": k.get("outside_package", 0),
                       "package_rate": "[RATE]", "rule_version": rv["version_no"] if rv else None}}


class LineIds(BaseModel):
    line_ids: list[uuid.UUID] | None = None
    note: str | None = None


@router.post("/{claim_id}/bill/remove-request")
def bill_remove(claim_id: uuid.UUID, body: LineIds, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    c = get_claim(db, user, claim_id)
    ids = [str(i) for i in body.line_ids or []] or [x["id"] for x in q(db, "select id::text as id from claims.bill_line where claim_id = :c and covered = 'outside_package'", c=str(claim_id))]
    run(db, """insert into core.task (org_id, module, kind, title, priority, patient_id, subject_table, subject_id, assigned_role_id)
               values (:o,'claims','bill_correction',:t,'high',:p,'claims.claim',:c,(select id from core.role where key = 'billing_manager'))""",
        o=user.org_id, t=f"Remove {len(ids)} bill line{'s' if len(ids) != 1 else ''} from the claim bill", p=c["patient_id"], c=str(claim_id))
    audit(db, user, MODULE, "bill.remove_requested", "claims.claim", claim_id, after={"lines": ids})
    return {"requested": len(ids)}


@router.post("/bill-lines/{line_id}/payer-approval")
def payer_approval(line_id: uuid.UUID, body: LineIds, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    x = q1(db, "select bl.* from claims.bill_line bl join claims.claim c on c.id = bl.claim_id where bl.id = :id and c.org_id = :o", id=str(line_id), o=user.org_id)
    if not x:
        raise HTTPException(404, "Bill line not found")
    run(db, "update claims.bill_line set covered = 'in_package', note = :n where id = :id", n=body.note or f"Payer approval recorded by {user.full_name}", id=str(line_id))
    audit(db, user, MODULE, "bill.payer_approval", "claims.bill_line", line_id, before={"covered": x["covered"]}, after={"covered": "in_package"})
    return {"id": line_id, "covered": "in_package"}


# ----------------------------------------------------------------------------- P07 approve

@router.get("/approvals/list")
def approvals_list(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    rows = q(db, """select c.id from claims.claim c where c.org_id = :o and (c.status = 'ready' or (c.status = 'approved' and c.payer_reference is null))
                    order by c.status, c.expected_discharge_on""", o=user.org_id)
    return [header(db, get_claim(db, user, r["id"])) for r in rows]


@router.get("/{claim_id}/pack")
def pack(claim_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    c = get_claim(db, user, claim_id)
    items = item_map(db, claim_id)
    chk = latest_check(db, claim_id)
    docs = q(db, """select cd.doc_type, cd.state, cd.provided_at, d.page_count from claims.claim_document cd left join core.document d on d.id = cd.document_id
                    where cd.claim_id = :c and cd.state <> 'not_needed' order by cd.created_at""", c=str(claim_id))
    first_check = scalar(db, "select min(started_at) from claims.readiness_check where claim_id = :c", c=str(claim_id))
    out = [{"n": i, "doc_type": d["doc_type"], "label": doc_meta(d["doc_type"], items.get(d["doc_type"]))["label"], "state": d["state"],
            "pages": d["page_count"] or 0, "changed": bool(first_check and d["provided_at"] and d["provided_at"] > first_check)} for i, d in enumerate(docs, 1)]
    fixed = q(db, """select distinct on (f.title) f.title, f.kind, f.resolved_at, u.full_name as by from claims.finding f
                     join claims.readiness_check rc on rc.id = f.readiness_check_id left join core.app_user u on u.id = f.resolved_by_user_id
                     where rc.claim_id = :c and f.status in ('fixed','accepted') order by f.title, f.resolved_at desc""", c=str(claim_id))
    total_found = scalar(db, """select count(distinct f.title) from claims.finding f join claims.readiness_check rc on rc.id = f.readiness_check_id
                                where rc.claim_id = :c""", c=str(claim_id))
    appr = q1(db, """select a.*, u.full_name as by from core.approval a join core.app_user u on u.id = a.decided_by_user_id
                     where a.subject_table = 'claims.claim' and a.subject_id = :c order by a.decided_at desc limit 1""", c=str(claim_id))
    return {**header(db, c), "documents": out, "pages": sum(d["pages"] for d in out), "changed": sum(d["changed"] for d in out),
            "check": None if not chk else {"verdict": chk["verdict"], "at": chk["finished_at"] or chk["started_at"]},
            "fixed": sorted(fixed, key=lambda x: x["resolved_at"] or datetime.min.replace(tzinfo=timezone.utc)), "found": total_found,
            "last_decision": None if not appr else {"decision": appr["decision"], "by": appr["by"], "at": appr["decided_at"], "reason": appr["reason"]},
            "can_approve": c["status"] == "ready" and c["readiness"] == "ready"}


class Reason(BaseModel):
    reason: str | None = None


@router.post("/{claim_id}/approve", dependencies=[Depends(require("claims", "approve"))])
def approve(claim_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    if not user.has_role("billing_manager"):
        raise HTTPException(403, "Only a billing manager can approve a claim file")
    c = get_claim(db, user, claim_id)
    if c["status"] != "ready" or c["readiness"] != "ready":
        raise HTTPException(409, "The file must be Ready before it can be approved")
    pages = scalar(db, "select coalesce(sum(d.page_count),0) from claims.claim_document cd join core.document d on d.id = cd.document_id where cd.claim_id = :c", c=str(claim_id))
    run(db, "update claims.claim set status = 'approved', approved_by_user_id = :u, approved_at = now(), updated_at = now() where id = :c", u=user.id, c=str(claim_id))
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, decided_by_user_id, decided_as_role)
               values (:o,'claims','claims.claim',:c,'approved',:u,'billing_manager')""", o=user.org_id, c=str(claim_id), u=user.id)
    audit(db, user, MODULE, "claim.approved", "claims.claim", claim_id, before={"status": c["status"]}, after={"status": "approved", "pages": pages})
    run(db, "update core.task set status = 'done', closed_at = now(), closed_by_user_id = :u where subject_id = :c and kind = 'approve_claim' and status <> 'done'",
        u=user.id, c=str(claim_id))
    return {"id": claim_id, "status": "approved", "approved_by": user.full_name}


@router.post("/{claim_id}/send-back", dependencies=[Depends(require("claims", "approve"))])
def send_back(claim_id: uuid.UUID, body: Reason, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    c = get_claim(db, user, claim_id)
    run(db, "update claims.claim set status = 'needs_fixes', readiness = 'needs_fixes', updated_at = now() where id = :c", c=str(claim_id))
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, reason, decided_by_user_id, decided_as_role)
               values (:o,'claims','claims.claim',:c,'sent_back',:r,:u,'billing_manager')""", o=user.org_id, c=str(claim_id), r=body.reason, u=user.id)
    audit(db, user, MODULE, "claim.sent_back", "claims.claim", claim_id, before={"status": c["status"]}, after={"reason": body.reason})
    return {"id": claim_id, "status": "needs_fixes"}


class Reference(BaseModel):
    reference: str


@router.post("/{claim_id}/reference")
def record_reference(claim_id: uuid.UUID, body: Reference, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    c = get_claim(db, user, claim_id)
    if c["status"] != "approved":
        raise HTTPException(409, "Record the portal reference after the file is approved")
    run(db, "update claims.claim set payer_reference = :r, submitted_at = now(), status = 'submitted', updated_at = now() where id = :c",
        r=body.reference.strip(), c=str(claim_id))
    audit(db, user, MODULE, "claim.reference_recorded", "claims.claim", claim_id, after={"reference": body.reference})
    return {"id": claim_id, "status": "submitted", "payer_reference": body.reference.strip()}


# ----------------------------------------------------------------------------- P08 queries

REPLY_TEMPLATES = {"query.longer_stay": "Stay longer than approved", "query.document_again": "Document sent again", "query.bill_line": "Bill line explained"}
SRC_RE = re.compile(r"\[\[(\??)([^\]]+)\]\]")


def parse_reply(body: str) -> list[dict]:
    """Body text with [[Source, p. N]] chips; [[?Source]] marks a value to check."""
    out, last = [], 0
    for m in SRC_RE.finditer(body):
        if m.start() > last:
            out.append({"type": "text", "text": body[last:m.start()]})
        out.append({"type": "source", "label": m.group(2), "check": m.group(1) == "?"})
        last = m.end()
    if last < len(body):
        out.append({"type": "text", "text": body[last:]})
    return out


@router.get("/queries/list")
def queries(user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    rows = q(db, """select pq.*, c.id as claim_id, p.full_name as patient_name, date_part('year', age(p.date_of_birth))::int as age, s.name as scheme,
                           pk.name as package_name, (select qr.status from claims.query_reply qr where qr.payer_query_id = pq.id order by qr.created_at desc limit 1) as reply_status
                    from claims.payer_query pq join claims.claim c on c.id = pq.claim_id join core.patient p on p.id = c.patient_id
                    join claims.scheme s on s.id = c.scheme_id left join claims.package pk on pk.id = c.package_id
                    where c.org_id = :o order by pq.status = 'open' desc, pq.due_on""", o=user.org_id)
    today = date.today()
    for r in rows:
        r["days_left"] = (r["due_on"] - today).days if r["due_on"] else None
        r["due_soon"] = r["days_left"] is not None and r["days_left"] <= 2
    return rows


@router.get("/queries/{query_id}")
def query_detail(query_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    pq = _query(db, user, query_id)
    c = get_claim(db, user, pq["claim_id"])
    rep = q1(db, """select qr.*, u.full_name as approved_by, t.key as template_key from claims.query_reply qr
                    left join core.app_user u on u.id = qr.approved_by_user_id left join core.template_version tv on tv.id = qr.template_version_id
                    left join core.template t on t.id = tv.template_id where qr.payer_query_id = :q order by qr.created_at desc limit 1""", q=str(query_id))
    att = []
    if rep:
        att = q(db, """select dp.id as page_id, dp.page_no, d.doc_type, d.id as document_id from claims.query_reply_attachment a
                       join core.document_page dp on dp.id = a.page_id join core.document d on d.id = dp.document_id where a.query_reply_id = :r""", r=rep["id"])
        for a in att:
            a["label"] = page_label(a["doc_type"], a["page_no"])
    pages = q(db, """select dp.id as page_id, dp.page_no, d.doc_type from claims.claim_document cd join core.document d on d.id = cd.document_id
                     join core.document_page dp on dp.document_id = d.id
                     where cd.claim_id = :c and d.org_id = :o order by d.doc_type, dp.page_no""", c=str(c["id"]), o=user.org_id)
    for p in pages:
        p["label"] = page_label(p["doc_type"], p["page_no"])
    reply = None
    if rep:
        segs = parse_reply(rep["body"])
        reply = {"id": rep["id"], "status": rep["status"], "body": rep["body"], "segments": segs, "template_key": rep["template_key"],
                 "checks": sum(1 for s in segs if s.get("check")), "approved_by": rep["approved_by"], "approved_at": rep["approved_at"]}
    return {"query": {**pq, "days_left": (pq["due_on"] - date.today()).days if pq["due_on"] else None}, "claim": header(db, c), "reply": reply,
            "attachments": att, "available_pages": pages,
            "templates": [{"key": k, "name": v} for k, v in REPLY_TEMPLATES.items()]}


def _query(db, user, query_id) -> dict:
    pq = q1(db, """select pq.* from claims.payer_query pq join claims.claim c on c.id = pq.claim_id where pq.id = :id and c.org_id = :o""",
            id=str(query_id), o=user.org_id)
    if not pq:
        raise HTTPException(404, "Query not found")
    return pq


class DraftBody(BaseModel):
    template_key: str = "query.longer_stay"


@router.post("/queries/{query_id}/draft")
def draft_reply(query_id: uuid.UUID, body: DraftBody, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    pq = _query(db, user, query_id)
    c = get_claim(db, user, pq["claim_id"])
    tv = q1(db, """select tv.id, tv.body from core.template t join core.template_version tv on tv.template_id = t.id
                   where t.org_id = :o and t.module = 'claims' and t.key = :k and tv.language = 'en' and tv.approved_at is not null
                   order by tv.version_no desc limit 1""", o=user.org_id, k=body.template_key)
    if not tv:
        raise HTTPException(404, "Template not found")
    filled = tv["body"].replace("{patient}", c["patient_name"]).replace("{doctor}", c["doctor"] or "the treating doctor") \
        .replace("{package}", c["package_name"] or "the package")
    text = gateway.draft(f"Payer query: {pq['query_text']}\nTemplate:\n{filled}", filled, system="Fill the approved template. Do not add facts.",
                         ctx=Ctx(db, user.org_id, MODULE, "claims.payer_query", query_id))
    run(db, "delete from claims.query_reply where payer_query_id = :q and status = 'draft'", q=str(query_id))
    rid = scalar(db, """insert into claims.query_reply (payer_query_id, template_version_id, body, status) values (:q,:t,:b,'draft') returning id""",
                 q=str(query_id), t=tv["id"], b=text)
    audit(db, user, MODULE, "query.reply_drafted", "claims.query_reply", rid, after={"template": body.template_key})
    return query_detail(query_id, user, db)


class ReplyEdit(BaseModel):
    body: str | None = None
    add_page_ids: list[uuid.UUID] = []
    remove_page_ids: list[uuid.UUID] = []


@router.put("/replies/{reply_id}")
def edit_reply(reply_id: uuid.UUID, body: ReplyEdit, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    r = _reply(db, user, reply_id)
    if r["status"] != "draft":
        raise HTTPException(409, "Only a draft can be changed")
    if body.body is not None:
        run(db, "update claims.query_reply set body = :b, updated_at = now() where id = :id", b=body.body, id=str(reply_id))
    for p in body.add_page_ids:
        run(db, "insert into claims.query_reply_attachment (query_reply_id, page_id) values (:r,:p) on conflict do nothing", r=str(reply_id), p=str(p))
    for p in body.remove_page_ids:
        run(db, "delete from claims.query_reply_attachment where query_reply_id = :r and page_id = :p", r=str(reply_id), p=str(p))
    audit(db, user, MODULE, "query.reply_edited", "claims.query_reply", reply_id)
    return query_detail(r["payer_query_id"], user, db)


def _reply(db, user, reply_id) -> dict:
    r = q1(db, """select qr.*, pq.claim_id from claims.query_reply qr join claims.payer_query pq on pq.id = qr.payer_query_id
                  join claims.claim c on c.id = pq.claim_id where qr.id = :id and c.org_id = :o""", id=str(reply_id), o=user.org_id)
    if not r:
        raise HTTPException(404, "Reply not found")
    return r


@router.post("/replies/{reply_id}/approve")
def approve_reply(reply_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    r = _reply(db, user, reply_id)
    if r["status"] != "draft":
        raise HTTPException(409, "This reply is already approved")
    body = r["body"].replace("[[?", "[[")  # approving confirms the marked values
    run(db, "update claims.query_reply set status = 'approved', body = :b, approved_by_user_id = :u, approved_at = now(), updated_at = now() where id = :id",
        b=body, u=user.id, id=str(reply_id))
    run(db, "update claims.payer_query set status = 'replied', updated_at = now() where id = :q", q=r["payer_query_id"])
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, decided_by_user_id, decided_as_role)
               values (:o,'claims','claims.query_reply',:r,'approved',:u,:role)""", o=user.org_id, r=str(reply_id), u=user.id,
        role="insurance_desk" if user.has_role("insurance_desk") else (user.roles[0] if user.roles else None))
    audit(db, user, MODULE, "query.reply_approved", "claims.query_reply", reply_id)
    return query_detail(r["payer_query_id"], user, db)


@router.post("/replies/{reply_id}/send-back")
def send_back_reply(reply_id: uuid.UUID, body: Reason, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    r = _reply(db, user, reply_id)
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, reason, decided_by_user_id)
               values (:o,'claims','claims.query_reply',:r,'sent_back',:n,:u)""", o=user.org_id, r=str(reply_id), n=body.reason, u=user.id)
    audit(db, user, MODULE, "query.reply_sent_back", "claims.query_reply", reply_id, after={"reason": body.reason})
    return {"id": reply_id, "status": r["status"]}


class NewQuery(BaseModel):
    claim_id: uuid.UUID
    query_text: str
    due_on: date | None = None


@router.post("/queries")
def add_query(body: NewQuery, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    get_claim(db, user, body.claim_id)
    qid = scalar(db, "insert into claims.payer_query (claim_id, query_text, due_on) values (:c,:t,:d) returning id", c=str(body.claim_id), t=body.query_text, d=body.due_on)
    run(db, "update claims.claim set status = 'queried', updated_at = now() where id = :c", c=str(body.claim_id))
    audit(db, user, MODULE, "query.added", "claims.payer_query", qid, after=body.model_dump(mode="json"))
    return {"id": qid}


# ----------------------------------------------------------------------------- P09 outcomes

REASONS = {"missing_doc": "Document missing when sent", "mismatch": "Dates or names do not match", "outside_package": "Bill line outside the package",
           "signature": "Signature or stamp missing", "late_query": "Query not answered in time"}


@router.get("/outcomes/summary")
def outcomes(period: int = 90, payer: str = "all", user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    rows = q(db, """select co.*, s.payer_kind from claims.claim_outcome co join claims.claim c on c.id = co.claim_id join claims.scheme s on s.id = c.scheme_id
                    where c.org_id = :o and co.decided_on >= current_date - :n
                      and (:pay = 'all' or (:pay = 'government' and s.payer_kind = 'government') or (:pay = 'private' and s.payer_kind <> 'government'))""",
             o=user.org_id, n=period, pay=payer)
    back = [r for r in rows if r["outcome"] in ("deducted", "rejected")]
    reasons = Counter(r["reason_code"] for r in back)
    depts: dict[str, dict] = {}
    for r in rows:
        d = depts.setdefault(r["department"] or "Other", {"department": r["department"] or "Other", "sent": 0, "came_back": 0, "reasons": Counter()})
        d["sent"] += 1
        if r["outcome"] in ("deducted", "rejected"):
            d["came_back"] += 1
            d["reasons"][r["reason_code"]] += 1
    table = []
    for d in sorted(depts.values(), key=lambda x: -x["came_back"]):
        top = d["reasons"].most_common(1)
        table.append({"department": d["department"], "sent": d["sent"], "came_back": d["came_back"], "rate": round(100 * d["came_back"] / d["sent"]) if d["sent"] else 0,
                      "main_reason": REASONS.get(top[0][0], top[0][0]) if top else "—", "amount_at_risk": "[AMOUNT]"})
    focus = max(table, key=lambda x: (x["rate"], x["came_back"])) if table else None
    appeal = sum(1 for r in back if r["outcome"] == "rejected" and r["decided_on"] >= date.today().replace(day=1))
    return {"period": period, "payer": payer, "sent": len(rows), "came_back": len(back),
            "reasons": [{"code": k, "label": REASONS.get(k, k), "count": v} for k, v in reasons.most_common()],
            "departments": table, "focus": focus, "amount_at_risk": "[AMOUNT]", "open_to_appeal": appeal,
            "split": {"settled": sum(r["outcome"] == "settled" for r in rows), "deducted": sum(r["outcome"] == "deducted" for r in rows),
                      "rejected": sum(r["outcome"] == "rejected" for r in rows)}}


# ----------------------------------------------------------------------------- P10 checklist rules

def pack_versions(db: Connection, pack_id) -> list[dict]:
    return q(db, """select rv.*, cu.full_name as changed_by, au.full_name as approved_by from core.rule_pack_version rv
                    left join core.app_user cu on cu.id = rv.changed_by_user_id left join core.app_user au on au.id = rv.approved_by_user_id
                    where rv.rule_pack_id = :p order by rv.version_no desc""", p=str(pack_id))


def pack_state(rp: dict, latest: dict) -> str:
    if latest["approved_at"]:
        return "in_use"
    return "waiting" if rp["status"] == "in_review" else "draft"


@router.get("/rules/list")
def rules(scheme: str | None = None, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    packs = q(db, """select rp.*, s.name as scheme_name, s.payer_kind from core.rule_pack rp
                     left join claims.scheme s on s.org_id = rp.org_id and s.key = split_part(rp.key, '.', 1)
                     where rp.org_id = :o and rp.module = 'claims' order by rp.updated_at desc""", o=user.org_id)
    out = []
    for rp in packs:
        vs = pack_versions(db, rp["id"])
        if not vs:
            continue
        latest = vs[0]
        st = pack_state(rp, latest)
        if scheme == "government" and rp["payer_kind"] != "government" or scheme == "private" and rp["payer_kind"] == "government" or scheme == "draft" and st == "in_use":
            continue
        out.append({"id": rp["id"], "name": rp["name"], "scheme": rp["scheme_name"], "payer_kind": rp["payer_kind"],
                    "documents": len((latest["definition"] or {}).get("items", [])), "version": latest["version_no"], "state": st,
                    "changed_by": latest["changed_by"], "changed_at": latest["created_at"]})
    return out


@router.get("/rules/{pack_id}")
def rule_detail(pack_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    rp = q1(db, "select * from core.rule_pack where id = :id and org_id = :o and module = 'claims'", id=str(pack_id), o=user.org_id)
    if not rp:
        raise HTTPException(404, "Rule pack not found")
    vs = pack_versions(db, pack_id)
    latest = vs[0]
    in_use = next((v for v in vs if v["approved_at"]), None)
    items = (latest["definition"] or {}).get("items", [])
    base = {i["doc_type"]: i for i in ((in_use or {}).get("definition") or {}).get("items", [])} if in_use and in_use["id"] != latest["id"] else {}
    out = []
    for it in items:
        m = {**doc_meta(it["doc_type"]), **it}
        b = base.get(it["doc_type"])
        changed = {k: b.get(k, doc_meta(it["doc_type"]).get(k)) for k in ("who", "when", "ask_at", "if_missing", "trigger", "mandatory", "readable")
                   if b is not None and k in it and it.get(k) != b.get(k, doc_meta(it["doc_type"]).get(k))} if base else {}
        out.append({**m, "changed": changed, "new": bool(base) and b is None})
    listed = {it["doc_type"] for it in items}
    catalogue = [{"doc_type": k, "label": lab, "who": who, "when": when} for k, (lab, who, when) in DOCS.items() if k not in listed]
    others = q(db, """select rp.id, rp.name, s.name as scheme from core.rule_pack rp
                      left join claims.scheme s on s.org_id = rp.org_id and s.key = split_part(rp.key, '.', 1)
                      where rp.org_id = :o and rp.module = 'claims' and rp.id <> :id order by s.name, rp.name""", o=user.org_id, id=str(pack_id))
    return {"id": rp["id"], "name": rp["name"], "key": rp["key"], "status": rp["status"], "state": pack_state(rp, latest),
            "catalogue": catalogue, "other_packs": others,
            "version": latest["version_no"], "in_use_version": in_use["version_no"] if in_use else None, "items": out,
            "change_note": latest["change_note"], "changed_by": latest["changed_by"], "changed_at": latest["created_at"],
            "versions": [{"version": v["version_no"], "approved_by": v["approved_by"], "approved_at": v["approved_at"], "changed_by": v["changed_by"],
                          "at": v["created_at"], "note": v["change_note"]} for v in vs]}


class RuleItems(BaseModel):
    items: list[dict]
    change_note: str | None = None


def _write_items(db, version_id, items, package_id):
    run(db, "delete from claims.checklist_item where rule_pack_version_id = :v", v=version_id)
    for it in items:
        run(db, """insert into claims.checklist_item (rule_pack_version_id, package_id, doc_type, stage, is_mandatory, note)
                   values (:v,:p,:t,:s,:m,:n)""", v=version_id, p=package_id, t=it["doc_type"], s=it.get("stage", "claim"),
            m=it.get("mandatory", True), n=it.get("why"))


def _norm_item(it: dict) -> dict:
    """Drop a label that only repeats the catalogue label, so standard documents keep following DOCS."""
    it = {k: v for k, v in it.items() if v is not None}
    if it.get("label") and it["doc_type"] in DOCS and it["label"] == DOCS[it["doc_type"]][0]:
        it.pop("label")
    return it


def _save_draft(db: Connection, user: CurrentUser, pack_id, items: list[dict], note: str | None) -> uuid.UUID:
    """Write `items` into the pack's draft version (creating the next version if the latest is approved)."""
    vs = pack_versions(db, pack_id)
    pkg = scalar(db, "select package_id from claims.checklist_item where rule_pack_version_id = :v and package_id is not null limit 1", v=vs[0]["id"]) if vs else None
    items = [_norm_item(it) for it in items]
    defin = json.dumps({"items": items}, ensure_ascii=False)
    if vs and not vs[0]["approved_at"]:
        vid = vs[0]["id"]
        run(db, "update core.rule_pack_version set definition = cast(:d as jsonb), change_note = coalesce(:n, change_note), changed_by_user_id = :u where id = :id",
            d=defin, n=note, u=user.id, id=vid)
    else:
        vid = scalar(db, """insert into core.rule_pack_version (rule_pack_id, version_no, definition, change_note, changed_by_user_id)
                            values (:p,:v,cast(:d as jsonb),:n,:u) returning id""", p=str(pack_id), v=(vs[0]["version_no"] + 1) if vs else 1,
                     d=defin, n=note, u=user.id)
    _write_items(db, vid, items, pkg)
    run(db, "update core.rule_pack set status = 'draft', updated_at = now() where id = :id", id=str(pack_id))
    return vid


@router.put("/rules/{pack_id}/draft")
def save_rule_draft(pack_id: uuid.UUID, body: RuleItems, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    rp = q1(db, "select * from core.rule_pack where id = :id and org_id = :o and module = 'claims'", id=str(pack_id), o=user.org_id)
    if not rp:
        raise HTTPException(404, "Rule pack not found")
    _save_draft(db, user, pack_id, body.items, body.change_note)
    audit(db, user, MODULE, "rules.draft_saved", "core.rule_pack", pack_id, after={"items": len(body.items)})
    return rule_detail(pack_id, user, db)


class NewDocument(BaseModel):
    label: str
    doc_type: str | None = None  # a catalogue key; derived from the label when left out
    stage: str = "claim"  # preauth | claim: which claim step needs it
    mandatory: bool = True
    who: str = "Insurance desk"
    ask_at: str = "Before discharge"
    if_missing: str = "not_ready"  # not_ready | needs_fixes
    trigger: str | None = None  # "only if" condition, e.g. "The bill has an implant line"
    readable: str | None = None
    why: str | None = None
    also_pack_ids: list[uuid.UUID] = []  # other packages (any scheme) whose drafts get the same document
    change_note: str | None = None


def _doc_key(label: str) -> str:
    for k, (lab, _, _) in DOCS.items():
        if lab.lower() == label.strip().lower():
            return k
    return re.sub(r"[^a-z0-9]+", "_", label.strip().lower()).strip("_")[:48] or "document"


@router.post("/rules/{pack_id}/documents")
def add_rule_document(pack_id: uuid.UUID, body: NewDocument, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    """Add a required (or optional) document to the draft of this pack and, optionally, of other packs."""
    label = body.label.strip()
    if not label:
        raise HTTPException(422, "Give the document a name")
    if body.stage not in ("preauth", "claim"):
        raise HTTPException(422, "Needed for must be pre-authorisation or the claim")
    if body.if_missing not in ("not_ready", "needs_fixes"):
        raise HTTPException(422, "If missing must be 'not ready' or 'needs fix'")
    doc_type = (body.doc_type or "").strip() or _doc_key(label)
    item = {"doc_type": doc_type, "label": label, "stage": body.stage, "mandatory": body.mandatory, "who": body.who.strip() or "Insurance desk",
            "ask_at": body.ask_at.strip() or "Before discharge", "if_missing": body.if_missing,
            "trigger": (body.trigger or "").strip() or None, "readable": (body.readable or "").strip() or None, "why": (body.why or "").strip() or None}
    targets = [pack_id] + [p for p in dict.fromkeys(body.also_pack_ids) if p != pack_id]
    added, skipped = [], []
    for pid in targets:
        rp = q1(db, "select * from core.rule_pack where id = :id and org_id = :o and module = 'claims'", id=str(pid), o=user.org_id)
        if not rp:
            raise HTTPException(404, "Rule pack not found")
        vs = pack_versions(db, pid)
        latest = vs[0] if vs else None
        if rp["status"] == "in_review" and latest and not latest["approved_at"]:
            if pid == pack_id:
                raise HTTPException(409, "This version is waiting for approval. Approve or send it back before adding documents.")
            skipped.append({"id": pid, "name": rp["name"], "reason": "waiting for approval"})
            continue
        items = list(((latest or {}).get("definition") or {}).get("items", []))
        if any(i["doc_type"] == doc_type for i in items):
            if pid == pack_id:
                raise HTTPException(409, f"{label} is already on this checklist")
            skipped.append({"id": pid, "name": rp["name"], "reason": "already listed"})
            continue
        # an open draft keeps its change note unless one is given; a new draft version is noted with what was added
        starts_draft = not latest or bool(latest["approved_at"])
        vid = _save_draft(db, user, pid, items + [item], body.change_note or (f"Added: {label}" if starts_draft else None))
        added.append({"id": pid, "name": rp["name"], "version_id": vid})
        audit(db, user, MODULE, "rules.document_added", "core.rule_pack", pid, after={**_norm_item(item), "version_id": str(vid)})
    d = rule_detail(pack_id, user, db)
    return {**d, "added_to": [{"id": a["id"], "name": a["name"]} for a in added], "skipped": skipped}


@router.post("/rules/{pack_id}/submit")
def submit_rules(pack_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    d = rule_detail(pack_id, user, db)
    if d["state"] == "in_use":
        raise HTTPException(409, "There is no draft to send")
    run(db, "update core.rule_pack set status = 'in_review', updated_at = now() where id = :id", id=str(pack_id))
    run(db, """insert into core.task (org_id, module, kind, title, priority, subject_table, subject_id, assigned_role_id)
               values (:o,'claims','approve_rules',:t,'normal','core.rule_pack',:p,(select id from core.role where key = 'billing_manager'))""",
        o=user.org_id, t=f"Approve checklist version {d['version']}: {d['name']}", p=str(pack_id))
    audit(db, user, MODULE, "rules.submitted", "core.rule_pack", pack_id, after={"version": d["version"]})
    return {"id": pack_id, "state": "waiting"}


@router.post("/rules/{pack_id}/approve", dependencies=[Depends(require("claims", "approve"))])
def approve_rules(pack_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    if not user.has_role("billing_manager"):
        raise HTTPException(403, "Only a billing manager can approve checklist rules")
    vs = pack_versions(db, pack_id)
    if not vs or vs[0]["approved_at"]:
        raise HTTPException(409, "There is no draft to approve")
    run(db, "update core.rule_pack_version set approved_by_user_id = :u, approved_at = now() where id = :v", u=user.id, v=vs[0]["id"])
    run(db, "update core.rule_pack set status = 'approved', current_version_id = :v, updated_at = now() where id = :p", v=vs[0]["id"], p=str(pack_id))
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, decided_by_user_id, decided_as_role)
               values (:o,'claims','core.rule_pack_version',:v,'approved',:u,'billing_manager')""", o=user.org_id, v=vs[0]["id"], u=user.id)
    audit(db, user, MODULE, "rules.approved", "core.rule_pack", pack_id, after={"version": vs[0]["version_no"]})
    return {"id": pack_id, "state": "in_use", "version": vs[0]["version_no"]}


@router.delete("/rules/{pack_id}/draft")
def discard_rules(pack_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    d = rule_detail(pack_id, user, db)
    vs = pack_versions(db, pack_id)
    if vs[0]["approved_at"]:
        raise HTTPException(409, "There is no draft to discard")
    run(db, "delete from core.rule_pack_version where id = :v", v=vs[0]["id"])
    run(db, "update core.rule_pack set status = 'approved', updated_at = now() where id = :p", p=str(pack_id))
    audit(db, user, MODULE, "rules.draft_discarded", "core.rule_pack", pack_id, after={"version": d["version"]})
    return {"id": pack_id, "state": "in_use"}


class NewPack(BaseModel):
    package_id: uuid.UUID


@router.post("/rules")
def new_pack(body: NewPack, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    pk = q1(db, """select pk.*, s.key as skey from claims.package pk join claims.scheme s on s.id = pk.scheme_id where pk.id = :p and s.org_id = :o""",
            p=str(body.package_id), o=user.org_id)
    if not pk:
        raise HTTPException(404, "Package not found")
    key = f"{pk['skey']}.{pk['code'].lower()}"
    if scalar(db, "select 1 from core.rule_pack where org_id = :o and module = 'claims' and key = :k", o=user.org_id, k=key):
        raise HTTPException(409, "This package already has a rule pack")
    rp = scalar(db, "insert into core.rule_pack (org_id, module, key, name, status) values (:o,'claims',:k,:n,'draft') returning id",
                o=user.org_id, k=key, n=pk["name"])
    items = [{"doc_type": d, "stage": "claim", "mandatory": True} for d in ("card", "id_proof", "preauth", "admission_note", "discharge_summary", "final_bill")]
    vid = scalar(db, """insert into core.rule_pack_version (rule_pack_id, version_no, definition, change_note, changed_by_user_id)
                        values (:p,1,cast(:d as jsonb),'New rule pack',:u) returning id""", p=rp, d=json.dumps({"items": items}), u=user.id)
    _write_items(db, vid, items, str(body.package_id))
    audit(db, user, MODULE, "rules.created", "core.rule_pack", rp)
    return {"id": rp}
