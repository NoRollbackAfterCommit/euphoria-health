"""Claims for the ward nurse's phone (app screens A01–A07): photograph missing claim documents.

The phone runs its own edge/blur/light checks; the server repeats them (size, then the local document reader's
quality verdict) and stores the reading. A photo that fails is not filed.
"""
import uuid
from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.engine import Connection

from ..ai import Ctx
from ..ai.documents import read_document, save_reading
from ..audit import audit
from ..auth import CurrentUser, staff_only, module_access
from ..db import get_db, q, q1, run, scalar
from .claims import READINESS_WORD, doc_meta

router = APIRouter(prefix="/claims/app", tags=["claims-app"], dependencies=[Depends(module_access("claims"))])

WHERE = {"implant_invoice": "Kept with the operation record, or ask the OT store for the sticker sheet.",
         "consent": "In the patient's file at the nursing station, signature page.",
         "lens_sticker": "With the OT register for the day of surgery.",
         "xray_post": "Radiology film bag at the bedside, or ask Radiology for a print.",
         "anc_card": "Ask the family; the patient usually carries it."}


@router.get("/documents")
def documents(tab: str = "todo", user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    """A01 / A06: grouped by patient and bed, most urgent first. Empty `groups` means nothing to photograph."""
    status = "open" if tab == "todo" else "captured"
    rows = q(db, """select cr.id as request_id, cr.status, cr.created_at, cr.done_at, cr.reject_reason, cd.id as claim_document_id, cd.doc_type, cd.state,
                           c.id as claim_id, c.expected_discharge_on, c.readiness, p.id as patient_id, p.full_name as patient_name,
                           date_part('year', age(p.date_of_birth))::int as age, e.bed, w.name as ward, w.code as ward_code,
                           exists(select 1 from core.task t where t.subject_id = cr.id and t.kind = 'query_document' and t.status = 'open') as from_query,
                           (select t.id from core.task t where t.subject_id = cr.id and t.status in ('open','in_progress') order by t.created_at limit 1) as task_id
                    from claims.capture_request cr join claims.claim_document cd on cd.id = cr.claim_document_id
                    join claims.claim c on c.id = cd.claim_id join core.patient p on p.id = c.patient_id
                    left join core.encounter e on e.id = c.encounter_id left join core.ward w on w.id = cr.ward_id
                    where c.org_id = :o and cr.status = :s and (:s = 'open' or cr.done_at::date = current_date)
                    order by c.expected_discharge_on nulls last, cr.created_at""", o=user.org_id, s=status)
    groups: dict[str, dict] = {}
    today = date.today()
    for r in rows:
        g = groups.setdefault(str(r["claim_id"]), {
            "claim_id": r["claim_id"], "patient": {"id": r["patient_id"], "name": r["patient_name"], "age": r["age"]},
            "ward": r["ward"], "ward_code": r["ward_code"], "bed": r["bed"], "readiness": r["readiness"], "readiness_word": READINESS_WORD[r["readiness"]],
            "discharge_on": r["expected_discharge_on"], "urgent": False, "items": []})
        urgent = r["expected_discharge_on"] == today or r["from_query"]
        g["urgent"] = g["urgent"] or urgent
        g["items"].append({"request_id": r["request_id"], "claim_document_id": r["claim_document_id"], "doc_type": r["doc_type"],
                           **doc_meta(r["doc_type"]), "take_again": r["state"] == "unreadable", "from_query": r["from_query"], "task_id": r["task_id"],
                           "where": WHERE.get(r["doc_type"]), "requested_at": r["created_at"], "sent_at": r["done_at"]})
    out = sorted(groups.values(), key=lambda g: (not g["urgent"], str(g["discharge_on"] or "9999")))
    sent_today = scalar(db, """select count(*) from claims.capture_request cr join claims.claim_document cd on cd.id = cr.claim_document_id
                               join claims.claim c on c.id = cd.claim_id where c.org_id = :o and cr.status = 'captured' and cr.done_at::date = current_date""", o=user.org_id)
    todo = scalar(db, """select count(*) from claims.capture_request cr join claims.claim_document cd on cd.id = cr.claim_document_id
                         join claims.claim c on c.id = cd.claim_id where c.org_id = :o and cr.status = 'open'""", o=user.org_id)
    return {"tab": tab, "groups": out, "counts": {"todo": todo, "sent_today": sent_today}}


CHECK_LABELS = {"sharp": "Sharp, not blurred", "corners": "All four corners in", "light": "Enough light"}


@router.post("/capture")
async def capture(file: UploadFile = File(...), request_id: uuid.UUID | None = Form(None), claim_document_id: uuid.UUID | None = Form(None),
                  doc_type: str | None = Form(None), simulate: str | None = Form(None),
                  user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    """A02/A03/A07. `simulate` = blurred | corner_cut | dark forces a failed check for demos."""
    cr = None
    if request_id:
        cr = q1(db, """select cr.*, cd.claim_id, cd.doc_type from claims.capture_request cr join claims.claim_document cd on cd.id = cr.claim_document_id
                       join claims.claim c on c.id = cd.claim_id where cr.id = :id and c.org_id = :o""", id=str(request_id), o=user.org_id)
        if not cr:
            raise HTTPException(404, "Request not found")
        claim_document_id = cr["claim_document_id"]
    cd = q1(db, """select cd.*, c.patient_id, c.encounter_id from claims.claim_document cd join claims.claim c on c.id = cd.claim_id
                   where cd.id = :id and c.org_id = :o""", id=str(claim_document_id), o=user.org_id) if claim_document_id else None
    if not cd:
        raise HTTPException(422, "Say which document this photo is for")
    data = await file.read()
    fail = {"blurred": "sharp", "corner_cut": "corners", "dark": "light"}.get(simulate or "")
    if not fail and len(data) < 1024:
        fail = "sharp"  # an image this small cannot be read
    ctx = Ctx(db, user.org_id, "claims", "claims.claim_document", cd["id"])
    reading = None if fail else read_document(data, file.content_type or "image/jpeg", doc_type or cd["doc_type"], ctx=ctx)
    if reading and reading.value.quality == "unreadable":
        fail = "sharp"
    checks = [{"key": k, "label": v, "passed": k != fail} for k, v in CHECK_LABELS.items()]
    detected = doc_type or cd["doc_type"]
    if fail:
        tips = {"sharp": "Hold the phone still and tap to focus.", "corners": "Move back so all four corners are in the frame.",
                "light": "Move to better light or turn on the flash."}
        audit(db, user, "claims", "capture.failed", "claims.claim_document", cd["id"], after={"check": fail})
        return {"result": "failed", "checks": checks, "failed": fail, "tip": tips[fail], "detected_type": detected,
                "label": doc_meta(detected)["label"], "sent": False}
    doc = scalar(db, """insert into core.document (org_id, patient_id, encounter_id, source, doc_type, file_uri, sha256, mime_type, page_count, quality, uploaded_by_user_id)
                        values (:o,:p,:e,'camera',:t,:u,null,:m,1,'ok',:by) returning id""", o=user.org_id, p=cd["patient_id"], e=cd["encounter_id"],
                 t=detected, u=f"sample://camera/{uuid.uuid4()}.jpg", m=file.content_type or "image/jpeg", by=user.id)
    save_reading(ctx, doc, reading)
    run(db, "update claims.claim_document set document_id = :d, state = 'present', provided_at = now(), updated_at = now() where id = :id", d=doc, id=cd["id"])
    run(db, """update claims.capture_request set status = 'captured', captured_document_id = :d, done_at = now()
               where claim_document_id = :id and status = 'open'""", d=doc, id=cd["id"])
    run(db, """update core.task set status = 'done', closed_at = now(), closed_by_user_id = :u, outcome = 'photo_sent'
               where subject_table = 'claims.capture_request' and subject_id in (select id from claims.capture_request where claim_document_id = :id)
               and status in ('open','in_progress')""", u=user.id, id=cd["id"])
    audit(db, user, "claims", "capture.sent", "claims.claim_document", cd["id"], after={"document_id": str(doc), "bytes": len(data)})
    return {"result": "passed", "checks": checks, "detected_type": detected, "label": doc_meta(detected)["label"], "document_id": doc, "sent": True}


@router.get("/claims/{claim_id}/progress")
def progress(claim_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    """A04: documents in / owed by the ward, readiness and a short timeline."""
    c = q1(db, """select c.*, p.full_name, date_part('year', age(p.date_of_birth))::int as age, e.bed, w.name as ward, pk.name as package_name, s.name as scheme
                  from claims.claim c join core.patient p on p.id = c.patient_id left join core.encounter e on e.id = c.encounter_id
                  left join core.ward w on w.id = e.ward_id left join claims.package pk on pk.id = c.package_id join claims.scheme s on s.id = c.scheme_id
                  where c.id = :id and c.org_id = :o""", id=str(claim_id), o=user.org_id)
    if not c:
        raise HTTPException(404, "Claim not found")
    docs = q(db, """select cd.id, cd.doc_type, cd.state, cd.provided_at,
                           (select cr.id from claims.capture_request cr where cr.claim_document_id = cd.id and cr.status = 'open' limit 1) as request_id
                    from claims.claim_document cd where cd.claim_id = :c order by cd.created_at""", c=str(claim_id))
    items = [{**d, **doc_meta(d["doc_type"])} for d in docs]
    owed = [x for x in items if x["state"] in ("missing", "unreadable") and (x["who"] == "Ward nurse" or x["request_id"])]
    tl = q(db, """select a.occurred_at as at, a.action, u.full_name as by from core.audit_log a left join core.app_user u on u.id = a.user_id
                  where a.module = 'claims' and (a.subject_id = :c or a.subject_id in (select id from claims.claim_document where claim_id = :c)
                        or a.subject_id in (select cr.id from claims.capture_request cr join claims.claim_document cd on cd.id = cr.claim_document_id where cd.claim_id = :c))
                  order by a.occurred_at desc limit 8""", c=str(claim_id))
    words = {"claim.started": "Claim started", "claim.checked": "Readiness check run", "capture.sent": "Photo sent", "document.added": "Document added",
             "ward.photo_requested": "Photo asked from the ward", "claim.approved": "File approved", "capture.failed": "Photo could not be read"}
    timeline = [{"at": t["at"], "label": words.get(t["action"], t["action"].replace(".", " ").replace("_", " ").capitalize()), "by": t["by"]} for t in tl]
    if not timeline:
        timeline = [{"at": c["created_at"], "label": "Claim started", "by": None}]
    return {"claim_id": c["id"], "patient": {"name": c["full_name"], "age": c["age"]}, "ward": c["ward"], "bed": c["bed"], "scheme": c["scheme"],
            "package": c["package_name"], "readiness": c["readiness"], "readiness_word": READINESS_WORD[c["readiness"]],
            "discharge_on": c["expected_discharge_on"], "total": len(items), "present": sum(x["state"] == "present" for x in items),
            "segments": [x["state"] for x in items], "owed": owed, "documents": items, "timeline": timeline}


@router.get("/query-tasks/{task_id}")
def query_task(task_id: uuid.UUID, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    """A05: a payer query that needs one page photographed."""
    t = q1(db, """select t.*, cr.claim_document_id, cr.status as request_status, cd.doc_type, cd.claim_id, p.full_name as patient_name, e.bed, w.name as ward,
                         s.name as scheme, ru.full_name as requested_by
                  from core.task t join claims.capture_request cr on cr.id = t.subject_id join claims.claim_document cd on cd.id = cr.claim_document_id
                  join claims.claim c on c.id = cd.claim_id join core.patient p on p.id = c.patient_id join claims.scheme s on s.id = c.scheme_id
                  left join core.encounter e on e.id = c.encounter_id left join core.ward w on w.id = e.ward_id
                  left join core.app_user ru on ru.id = cr.requested_by_user_id
                  where t.id = :id and t.org_id = :o and t.module = 'claims'""", id=str(task_id), o=user.org_id)
    if not t:
        raise HTTPException(404, "Task not found")
    pq = q1(db, "select query_text, due_on, received_at from claims.payer_query where claim_id = :c order by received_at desc limit 1", c=t["claim_id"])
    return {"id": t["id"], "status": t["status"], "priority": t["priority"], "title": t["title"], "due_at": t["due_at"],
            "patient": t["patient_name"], "ward": t["ward"], "bed": t["bed"], "scheme": t["scheme"], "requested_by": t["requested_by"],
            "doc_type": t["doc_type"], **doc_meta(t["doc_type"]), "where": WHERE.get(t["doc_type"], t["detail"]),
            "query": pq, "request_id": t["subject_id"], "claim_document_id": t["claim_document_id"], "claim_id": t["claim_id"],
            "done": t["status"] == "done"}


class CannotFind(BaseModel):
    note: str | None = None


@router.post("/query-tasks/{task_id}/cannot-find")
def cannot_find(task_id: uuid.UUID, body: CannotFind | None = None, user: CurrentUser = Depends(staff_only), db: Connection = Depends(get_db)):
    t = q1(db, "select * from core.task where id = :id and org_id = :o and module = 'claims'", id=str(task_id), o=user.org_id)
    if not t:
        raise HTTPException(404, "Task not found")
    note = (body.note if body else None) or "The page cannot be found on the ward"
    run(db, "update core.task set status = 'dismissed', outcome = 'cannot_find', closed_at = now(), closed_by_user_id = :u where id = :id", u=user.id, id=str(task_id))
    if t["subject_table"] == "claims.capture_request":
        run(db, "update claims.capture_request set status = 'rejected', reject_reason = :n, done_at = now() where id = :id", n=note, id=t["subject_id"])
    run(db, """insert into core.task (org_id, module, kind, title, detail, priority, patient_id, subject_table, subject_id, assigned_role_id)
               values (:o,'claims','page_not_found',:ti,:d,'high',:p,:st,:s,(select id from core.role where key = 'insurance_desk'))""",
        o=user.org_id, ti="Ward cannot find a page the payer asked for", d=note, p=t["patient_id"], st=t["subject_table"], s=t["subject_id"])
    audit(db, user, "claims", "capture.cannot_find", "core.task", task_id, after={"note": note})
    return {"id": task_id, "status": "dismissed"}
