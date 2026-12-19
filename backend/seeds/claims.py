"""Claims sample data for Meghna Hospital, Kolkata (all invented; codes, rates and amounts stay placeholders).

States covered: not ready (missing + unreadable + mismatches + bill outside package), needs fixes (dates, age, bill line),
ready waiting for approval (with fixes done earlier), approved without portal reference, three payer queries (one with a
draft reply carrying source chips and a value to check), a ward photo task from a query, 90 days of outcomes by
department and reason, and checklist rule packs in use / draft / waiting for approval.
"""
import json
import random
from datetime import date, datetime, timedelta, timezone

from app.db import q1, run, scalar
from app.modules.claims import run_check

NOW = datetime.now(timezone.utc)
TODAY = date.today()
RNG = random.Random(7)


def ins(db, sql, **p):
    return scalar(db, sql + " returning id", **p)


PACKAGES = [  # key, scheme, name, specialty, documents
    ("ort_fx", "pmjay", "Thigh bone fracture fixation with implant", "Orthopaedics",
     ["card", "id_proof", "preauth", "admission_note", "xray_pre", "consent", "op_note", "anaesthesia", "implant_invoice", "xray_post", "discharge_summary", "final_bill"]),
    ("tkr", "pmjay", "Total knee replacement", "Orthopaedics",
     ["card", "id_proof", "preauth", "admission_note", "xray_knee", "blood_test", "consent", "op_note", "anaesthesia", "implant_invoice", "xray_post", "discharge_summary", "final_bill"]),
    ("cataract", "pmjay", "Cataract surgery with lens", "Eye",
     ["card", "id_proof", "preauth", "eye_exam", "consent", "op_note", "lens_sticker", "discharge_summary", "final_bill"]),
    ("lscs", "pmjay", "Caesarean delivery", "Obstetrics",
     ["card", "id_proof", "preauth", "anc_card", "usg", "consent", "op_note", "birth_note", "discharge_summary", "final_bill"]),
    ("lap_chole", "teesta", "Gallbladder removal, keyhole", "General surgery",
     ["card", "id_proof", "preauth", "admission_note", "usg", "consent", "op_note", "anaesthesia", "biopsy", "discharge_summary", "final_bill"]),
    ("open_chole", "teesta", "Gallbladder removal, open", "General surgery",
     ["card", "id_proof", "preauth", "admission_note", "usg", "consent", "op_note", "anaesthesia", "biopsy", "discharge_summary", "final_bill"]),
    ("hernia", "teesta", "Hernia repair with mesh", "General surgery",
     ["card", "id_proof", "preauth", "admission_note", "consent", "op_note", "anaesthesia", "implant_invoice", "discharge_summary", "final_bill"]),
    ("ptca", "teesta", "Angioplasty with one stent", "Cardiology",
     ["card", "id_proof", "preauth", "admission_note", "blood_test", "angiogram", "consent", "op_note", "stent_sticker", "progress_note",
      "nursing_chart", "anaesthesia", "discharge_summary", "final_bill"]),
    ("medical", "sundarban", "Medical management, fever", "Medicine",
     ["card", "id_proof", "preauth", "admission_note", "blood_test", "nursing_chart", "progress_note", "discharge_summary", "final_bill"]),
]
WHY = {"implant_invoice": "The final bill charges for an implant.", "stent_sticker": "The bill has a stent line.", "consent": "Signed before surgery.",
       "lens_sticker": "The bill has a lens line."}
PAGES = {"discharge_summary": 4, "final_bill": 3, "op_note": 3, "admission_note": 3, "preauth": 2, "consent": 2, "anaesthesia": 2, "xray_pre": 2,
         "xray_post": 2, "implant_invoice": 2, "nursing_chart": 8, "progress_note": 5, "blood_test": 2}


def items_for(key, docs, version, changed=False):
    out = []
    for d in docs:
        it = {"doc_type": d, "stage": "preauth" if d in ("card", "id_proof", "preauth") else "claim", "mandatory": True, "if_missing": "not_ready"}
        if d in WHY:
            it["why"] = WHY[d]
        if d in ("implant_invoice", "stent_sticker", "lens_sticker"):
            it["trigger"] = "The bill has an implant line"
            it["ask_at"] = "On the day of surgery" if changed else "At discharge"
            it["readable"] = "The sticker's printed numbers must be readable"
        if d == "consent" and changed:
            it["readable"] = "The signature page must be readable"
        out.append(it)
    return out


def seed(db, ctx: dict) -> None:
    org, U, P, E = ctx["org"], ctx["users"], ctx["patients"], ctx["encounters"]
    soma, arup, nurse = U["soma"], U["arup"], U["nurse"]

    schemes = {}
    for key, name, kind in (("pmjay", "PM-JAY", "government"), ("teesta", "Teesta Health TPA", "tpa"), ("sundarban", "Sundarban General Insurance", "insurer")):
        schemes[key] = ins(db, "insert into claims.scheme (org_id, key, name, payer_kind) values (:o,:k,:n,:p)", o=org, k=key, n=name, p=kind)
    pkg, packs, versions = {}, {}, {}
    for i, (key, sk, name, spec, docs) in enumerate(PACKAGES, 1):
        pkg[key] = ins(db, "insert into claims.package (scheme_id, code, name, specialty, rate) values (:s,:c,:n,:sp,null)", s=schemes[sk], c=f"PKG-{i:02d}", n=name, sp=spec)
        rp = ins(db, "insert into core.rule_pack (org_id, module, key, name, status) values (:o,'claims',:k,:n,'approved')", o=org, k=f"{sk}.pkg-{i:02d}", n=name)
        packs[key] = rp
        n_in_use = {"ort_fx": 7, "tkr": 5, "lap_chole": 4, "lscs": 3, "cataract": 4, "ptca": 1}.get(key, 2)
        who = {"ort_fx": soma, "tkr": arup, "cataract": U["admin"], "ptca": soma}.get(key, soma)
        vid = None
        for v in range(max(1, n_in_use - 1), n_in_use + 1):
            vid = ins(db, """insert into core.rule_pack_version (rule_pack_id, version_no, definition, change_note, changed_by_user_id, approved_by_user_id, approved_at, created_at)
                             values (:p,:v,cast(:d as jsonb),:n,:u,:a,:at,:at)""", p=rp, v=v, d=json.dumps({"items": items_for(key, docs, v)}),
                      n="Payer circular update" if v == n_in_use else "First version", u=who, a=arup, at=NOW - timedelta(days=17 + 30 * (n_in_use - v) + i))
            for it in items_for(key, docs, v):
                run(db, "insert into claims.checklist_item (rule_pack_version_id, package_id, doc_type, stage, is_mandatory, note) values (:v,:p,:t,:s,true,:n)",
                    v=vid, p=pkg[key], t=it["doc_type"], s=it["stage"], n=it.get("why"))
        run(db, "update core.rule_pack set current_version_id = :v, updated_at = :at where id = :p", v=vid, p=rp, at=NOW - timedelta(days=17 + i))
        versions[key] = vid
    # Thigh bone pack: version 8 draft (implant sticker asked on the day of surgery); angioplasty: version 2 waiting for approval
    for key, v, status, note, who in (("ort_fx", 8, "draft", "Implant sticker on the day of surgery; consent page must be readable", soma),
                                      ("ptca", 2, "in_review", "Stent sticker asked at the procedure", soma)):
        docs = next(p[4] for p in PACKAGES if p[0] == key)
        nv = ins(db, """insert into core.rule_pack_version (rule_pack_id, version_no, definition, change_note, changed_by_user_id, created_at)
                        values (:p,:v,cast(:d as jsonb),:n,:u,:at)""", p=packs[key], v=v, d=json.dumps({"items": items_for(key, docs, v, changed=True)}),
                 n=note, u=who, at=NOW - timedelta(hours=2 if key == "ort_fx" else 24 * 14))
        for it in items_for(key, docs, v, changed=True):
            run(db, "insert into claims.checklist_item (rule_pack_version_id, package_id, doc_type, stage, is_mandatory, note) values (:v,:p,:t,:s,true,:n)",
                v=nv, p=pkg[key], t=it["doc_type"], s=it["stage"], n=it.get("why"))
        run(db, "update core.rule_pack set status = :s, updated_at = :at where id = :p", s=status, p=packs[key], at=NOW - timedelta(hours=2 if key == "ort_fx" else 24 * 14))

    # --- reply templates
    tpls = {
        "query.longer_stay": ("Stay longer than approved",
                              "The patient was planned for discharge on the third day after surgery. On the evening before, {patient} had fever and vomiting "
                              "[[Nursing chart, p. 7]] and {doctor} kept the patient one more day for observation [[Progress notes, p. 4]]. "
                              "A repeat blood test was done the next day [[?Blood test reports, p. 1]]. The fever settled and the patient was discharged "
                              "the following day. The three pages are attached."),
        "query.document_again": ("Document sent again",
                                 "As asked, we attach the page again for {patient}, {package} [[Implant invoice, p. 1]]. The copy is clear and complete."),
        "query.bill_line": ("Bill line explained",
                            "The bill line in question is part of the treatment under {package} for {patient} [[Final bill, p. 2]]. The supporting page is attached."),
    }
    tv_ids = {}
    for key, (name, body) in tpls.items():
        t = ins(db, "insert into core.template (org_id, module, key, name, status) values (:o,'claims',:k,:n,'approved')", o=org, k=key, n=name)
        tv_ids[key] = ins(db, """insert into core.template_version (template_id, version_no, language, body, approved_by_user_id, approved_at)
                                 values (:t,2,'en',:b,:u,:a)""", t=t, b=body, u=arup, a=NOW - timedelta(days=50))

    def make_doc(pi, doc_type, at, fields=None, quality="ok", by=None, source="upload"):
        pages = PAGES.get(doc_type, 1)
        d = ins(db, """insert into core.document (org_id, patient_id, encounter_id, source, doc_type, file_uri, mime_type, page_count, quality, uploaded_by_user_id, received_at)
                       values (:o,:p,:e,:s,:t,:u,'application/pdf',:pc,:q,:by,:at)""", o=org, p=P[pi], e=E[pi], s=source, t=doc_type,
                u=f"sample://claims/{doc_type}-{pi}.pdf", pc=pages, q=quality, by=by, at=at)
        page_ids = [ins(db, "insert into core.document_page (document_id, page_no) values (:d,:n)", d=d, n=n + 1) for n in range(pages)]
        if fields:
            ex = ins(db, "insert into core.extraction (org_id, document_id, engine, model_version, status, finished_at) values (:o,:d,'document_reader','1.0','done',:at)",
                     o=org, d=d, at=at)
            for key, val in fields.items():
                v, page, conf = val if isinstance(val, tuple) else (val, 1, 0.97)
                run(db, """insert into core.extracted_field (extraction_id, page_id, field_key, value_text, confidence, bbox, needs_check)
                           values (:x,:p,:k,:v,:c,cast(:b as jsonb),:nc)""", x=ex, p=page_ids[min(page, pages) - 1], k=key, v=v, c=conf,
                    b=json.dumps({"line": RNG.randint(3, 9)}), nc=conf < 0.8)
        return d

    WHO_USER = {"Insurance desk": soma, "Ward nurse": nurse, "Billing": arup}
    from app.modules.claims import doc_meta

    def claim(pi, pkey, discharge, status="open", owner=soma, missing=(), unreadable=(), fields=None, card=None, created_days=4):
        sk = next(p[1] for p in PACKAGES if p[0] == pkey)
        cid = ins(db, """insert into claims.claim (org_id, patient_id, encounter_id, scheme_id, package_id, card_or_policy_no, status, readiness, owner_user_id,
                                                   expected_discharge_on, created_at)
                         values (:o,:p,:e,:s,:pk,:c,:st,'not_ready',:ow,:d,:at)""", o=org, p=P[pi], e=E[pi], s=schemes[sk], pk=pkg[pkey],
                  c=card or f"[CARD NO {pi:02d}]", st=status, ow=owner, d=discharge, at=NOW - timedelta(days=created_days))
        docs = next(p[4] for p in PACKAGES if p[0] == pkey)
        fields = fields or {}
        cds = {}
        for n, dt in enumerate(docs):
            ci = scalar(db, "select id from claims.checklist_item where rule_pack_version_id = :v and doc_type = :t", v=versions[pkey], t=dt)
            state = "missing" if dt in missing else ("unreadable" if dt in unreadable else "present")
            doc = None
            at = NOW - timedelta(days=created_days) + timedelta(hours=n * 7)
            if state != "missing":
                doc = make_doc(pi, dt, at, fields.get(dt), "unreadable" if state == "unreadable" else "ok", WHO_USER.get(doc_meta(dt)["who"]),
                               "camera" if doc_meta(dt)["who"] == "Ward nurse" else "upload")
            cds[dt] = ins(db, """insert into claims.claim_document (claim_id, checklist_item_id, document_id, doc_type, state, provided_at)
                                 values (:c,:ci,:d,:t,:s,:at)""", c=cid, ci=ci, d=doc, t=dt, s=state, at=at if doc else None)
        return cid, cds

    def bill(cid, pi, lines):
        doc = scalar(db, "select document_id from claims.claim_document where claim_id = :c and doc_type = 'final_bill'", c=cid)
        for n, (desc, cov, note) in enumerate(lines, 1):
            run(db, "insert into claims.bill_line (claim_id, document_id, line_no, description, amount, covered, note) values (:c,:d,:n,:t,null,:cv,:nt)",
                c=cid, d=doc, n=n, t=desc, cv=cov, nt=note)

    def request(cds, dt, ward, urgent_task=True, title=None, kind="photograph_document", pi=None, due=None):
        cr = ins(db, """insert into claims.capture_request (claim_document_id, ward_id, requested_by_user_id, assigned_to_user_id, status, created_at)
                        values (:cd,:w,:u,:n,'open',:at)""", cd=cds[dt], w=ward, u=soma, n=nurse, at=NOW - timedelta(hours=2))
        run(db, """insert into core.task (org_id, module, kind, title, priority, patient_id, encounter_id, subject_table, subject_id, assigned_to_user_id, assigned_role_id, due_at)
                   values (:o,'claims',:k,:t,:pr,:p,:e,'claims.capture_request',:s,:n,:r,:d)""", o=org, k=kind,
                t=title or f"Photograph: {doc_meta(dt)['label']}", pr="urgent" if urgent_task else "high", p=P[pi], e=E[pi], s=cr, n=nurse,
                r=ctx["roles"]["ward_nurse"], d=due)
        return cr

    ward_of = lambda pi: q1(db, "select ward_id from core.encounter where id = :e", e=E[pi])["ward_id"]  # noqa: E731
    adm = (TODAY - timedelta(days=5)).isoformat()
    adm_wrong = (TODAY - timedelta(days=6)).isoformat()

    # C1: Shefali Dey — Not ready, six things to fix, discharge today
    c1, cds1 = claim(10, "ort_fx", TODAY, missing=("implant_invoice",), unreadable=("consent",), fields={
        "card": {"patient_name": "Shefali Dey", "age": "77"}, "id_proof": {"patient_name": "Shefali Dey"},
        "admission_note": {"admission_date": adm, "side": "Left"}, "preauth": {"admission_date": adm},
        "op_note": {"side": "Left"}, "discharge_summary": {"admission_date": adm, "side": ("Right", 2, 0.96)},
        "final_bill": {"admission_date": (adm_wrong, 1, 0.74), "patient_name": "Sefali Dey"}})
    bill(c1, 10, [("Bed charges, general ward, 5 days", "in_package", None), ("Surgeon and assistant fees", "in_package", None),
                  ("Anaesthesia fees", "in_package", None), ("MRI of the knee", "outside_package", "Not in the package rule, and no approval for it is on file."),
                  ("Implant: plate and screws", "unclear", "Covered once the implant invoice and sticker are added."),
                  ("Operation theatre charges", "in_package", None), ("Medicines and dressings in hospital", "in_package", None),
                  ("Attendant meals, 5 days", "outside_package", "Not in the package rule. Take it off the claim bill."),
                  ("X-rays before and after surgery", "in_package", None)])
    request(cds1, "implant_invoice", ward_of(10), pi=10, due=NOW + timedelta(hours=3))
    request(cds1, "consent", ward_of(10), pi=10, title="Photograph again: Signed consent form", due=NOW + timedelta(hours=3))
    run_check(db, org, c1, soma)

    # C2: Purnima Halder — Not ready, 3 documents missing
    c2, cds2 = claim(4, "tkr", TODAY + timedelta(days=1), missing=("implant_invoice", "consent", "final_bill"), created_days=3)
    request(cds2, "implant_invoice", ward_of(4), urgent_task=False, pi=4)
    request(cds2, "consent", ward_of(4), urgent_task=False, pi=4)
    run_check(db, org, c2, soma)

    # C3: Sanjay Kumar — Needs fixes, admission date differs (private insurer)
    c3, _ = claim(7, "lap_chole", TODAY, owner=U["admin"], fields={
        "admission_note": {"admission_date": adm}, "discharge_summary": {"admission_date": adm}, "final_bill": {"admission_date": adm_wrong},
        "preauth": {"admission_date": adm_wrong}}, card="[POLICY NO]")
    bill(c3, 7, [("Bed charges, 3 days", "in_package", None), ("Surgeon fees", "in_package", None), ("Laparoscopy set", "in_package", None),
                 ("Medicines", "in_package", None)])
    run_check(db, org, c3, soma)

    # C4: Rekha Paul — Needs fixes, one bill line outside the package
    c4, _ = claim(6, "cataract", TODAY + timedelta(days=1))
    bill(c4, 6, [("Surgeon fees", "in_package", None), ("Lens, foldable", "in_package", None), ("Operation theatre charges", "in_package", None),
                 ("Spectacles", "outside_package", "Not in the package rule."), ("Medicines and eye drops", "in_package", None)])
    run_check(db, org, c4, soma)

    # C5: Ananya Roy — Needs fixes, age differs on two pages
    c5, _ = claim(8, "lscs", TODAY + timedelta(days=2), owner=U["admin"], fields={
        "card": {"age": "33"}, "anc_card": {"age": "33"}, "discharge_summary": {"age": "34"}})
    bill(c5, 8, [("Bed charges, maternity, 4 days", "in_package", None), ("Surgeon and anaesthetist fees", "in_package", None),
                 ("Newborn care", "in_package", None)])
    run_check(db, org, c5, soma)

    # C6: Sabita Ghosh — Ready, waiting for approval; two fixes done today
    c6, cds6 = claim(2, "ptca", TODAY, missing=("stent_sticker",), fields={
        "card": {"patient_name": "Sabita Ghosh"}, "final_bill": {"patient_name": "Sabita Ghose"}}, card="[POLICY NO]")
    bill(c6, 2, [("Cath lab charges", "in_package", None), ("Stent, one", "in_package", None), ("ICU, 2 days", "in_package", None),
                 ("Medicines", "in_package", None)])
    run_check(db, org, c6, soma)
    run(db, "update claims.readiness_check set started_at = now() - interval '5 hours', finished_at = now() - interval '5 hours' where claim_id = :c", c=c6)
    sticker = make_doc(2, "stent_sticker", NOW - timedelta(hours=3), by=nurse, source="camera")
    run(db, "update claims.claim_document set document_id = :d, state = 'present', provided_at = :at where id = :id", d=sticker, at=NOW - timedelta(hours=3), id=cds6["stent_sticker"])
    run(db, """update core.extracted_field set corrected_value_text = 'Sabita Ghosh', corrected_by_user_id = :u, corrected_at = now() - interval '2 hours'
               where value_text = 'Sabita Ghose'""", u=arup)
    run(db, """update claims.finding f set status = 'fixed', resolved_by_user_id = case when f.kind = 'missing_document' then cast(:n as uuid) else cast(:a as uuid) end,
               resolved_at = now() - interval '2 hours' from claims.readiness_check rc where rc.id = f.readiness_check_id and rc.claim_id = :c""", n=nurse, a=arup, c=c6)
    run_check(db, org, c6, soma)
    run(db, """insert into core.task (org_id, module, kind, title, priority, patient_id, subject_table, subject_id, assigned_role_id)
               values (:o,'claims','approve_claim','Approve the claim file: Sabita Ghosh','high',:p,'claims.claim',:c,:r)""",
        o=org, p=P[2], c=c6, r=ctx["roles"]["billing_manager"])

    # C7: Bimal Sarkar — approved, portal reference not recorded
    c7, _ = claim(9, "tkr", TODAY - timedelta(days=1), created_days=6)
    bill(c7, 9, [("Bed charges, 5 days", "in_package", None), ("Implant: knee", "in_package", None), ("Surgeon fees", "in_package", None)])
    run_check(db, org, c7, soma)
    run(db, "update claims.claim set status = 'approved', approved_by_user_id = :u, approved_at = now() - interval '3 hours' where id = :c", u=arup, c=c7)
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, decided_by_user_id, decided_as_role, decided_at)
               values (:o,'claims','claims.claim',:c,'approved',:u,'billing_manager',now() - interval '3 hours')""", o=org, c=c7, u=arup)

    # Payer queries on submitted claims
    q1c, _ = claim(0, "lap_chole", TODAY - timedelta(days=7), status="queried", created_days=12, card="[POLICY NO]")
    for dt, pages in (("nursing_chart", 8), ("progress_note", 5), ("blood_test", 2)):
        make_doc(0, dt, NOW - timedelta(days=8), by=soma)
    qa = ins(db, "insert into claims.payer_query (claim_id, received_at, query_text, due_on) values (:c,:r,:t,:d)", c=q1c, r=NOW - timedelta(days=2),
             t="The approved stay was 3 days. The bill shows 4 days. Please explain the extra day and send the clinical notes for it.", d=TODAY + timedelta(days=2))
    body = tpls["query.longer_stay"][1].replace("{patient}", "Mitali Das").replace("{doctor}", "Dr. Arindam Bose")
    rep = ins(db, "insert into claims.query_reply (payer_query_id, template_version_id, body, status) values (:q,:t,:b,'draft')", q=qa, t=tv_ids["query.longer_stay"], b=body)
    for dt, page in (("nursing_chart", 7), ("progress_note", 4), ("blood_test", 1)):
        pid = scalar(db, """select dp.id from core.document_page dp join core.document d on d.id = dp.document_id
                            where d.patient_id = :p and d.doc_type = :t and dp.page_no = :n limit 1""", p=P[0], t=dt, n=page)
        run(db, "insert into claims.query_reply_attachment (query_reply_id, page_id) values (:r,:p)", r=rep, p=pid)
    run(db, """insert into core.task (org_id, module, kind, title, priority, patient_id, subject_table, subject_id, assigned_role_id, due_at)
               values (:o,'claims','query_reply','Reply to TPA query: Mitali Das','high',:p,'claims.payer_query',:s,:r,:d)""",
        o=org, p=P[0], s=qa, r=ctx["roles"]["insurance_desk"], d=NOW + timedelta(days=2))

    q2c, cds_q2 = claim(1, "ort_fx", TODAY - timedelta(days=3), status="queried", missing=("implant_invoice",), created_days=10)
    ins(db, "insert into claims.payer_query (claim_id, received_at, query_text, due_on) values (:c,:r,:t,:d)", c=q2c, r=NOW - timedelta(days=1),
        t="Send the implant sticker for the plate used.", d=TODAY + timedelta(days=4))
    request(cds_q2, "implant_invoice", ward_of(1), kind="query_document", title="Payer asks for the implant sticker: Haripada Mondal", pi=1,
            due=NOW + timedelta(days=1))

    q3c, _ = claim(11, "ort_fx", TODAY - timedelta(days=4), status="queried", created_days=11)
    ins(db, "insert into claims.payer_query (claim_id, received_at, query_text, due_on) values (:c,:r,:t,:d)", c=q3c, r=NOW - timedelta(days=1),
        t="The X-ray after surgery is not clear. Send it again.", d=TODAY + timedelta(days=5))
    run(db, "update claims.claim set readiness = 'ready', payer_reference = '[REFERENCE]', approved_by_user_id = :u, approved_at = :a, submitted_at = :a where id in (:x,:y,:z)",
        u=arup, a=NOW - timedelta(days=6), x=q1c, y=q2c, z=q3c)

    run(db, """insert into core.task (org_id, module, kind, title, detail, priority, patient_id, subject_table, subject_id, assigned_role_id, due_at)
               values (:o,'claims','fix_claim','Fix 6 items before discharge: Shefali Dey','Discharge due today','urgent',:p,'claims.claim',:c,:r,:d)""",
        o=org, p=P[10], c=c1, r=ctx["roles"]["insurance_desk"], d=NOW + timedelta(hours=4))

    # 90 days of outcomes by department
    plan = {"Orthopaedics": (21, 5, ["missing_doc", "missing_doc", "missing_doc", "mismatch", "signature"], ["ort_fx", "tkr"]),
            "General surgery": (24, 4, ["mismatch", "mismatch", "missing_doc", "outside_package"], ["lap_chole", "hernia", "open_chole"]),
            "Obstetrics": (19, 3, ["outside_package", "outside_package", "mismatch"], ["lscs"]),
            "Cardiology": (14, 2, ["missing_doc", "missing_doc"], ["ptca"]),
            "Medicine": (13, 2, ["late_query", "missing_doc"], ["medical"]),
            "Eye": (8, 1, ["signature"], ["cataract"])}
    texts = {"missing_doc": "Document missing when sent", "mismatch": "Dates or names do not match", "outside_package": "Bill line outside the package",
             "signature": "Signature or stamp missing", "late_query": "Query not answered in time"}
    k = 0
    for dept, (sent, back, reasons, pkeys) in plan.items():
        for n in range(sent):
            k += 1
            pkey = pkeys[n % len(pkeys)]
            sk = next(p[1] for p in PACKAGES if p[0] == pkey)
            decided = TODAY - timedelta(days=RNG.randint(1, 88))
            if n < back:
                outcome = "rejected" if n % 2 == 0 else "deducted"
                reason = reasons[n % len(reasons)]
            else:
                outcome, reason = "settled", None
            cid = ins(db, """insert into claims.claim (org_id, patient_id, scheme_id, package_id, status, readiness, owner_user_id, payer_reference,
                                                       submitted_at, approved_by_user_id, approved_at, created_at)
                             values (:o,:p,:s,:pk,:st,'ready',:ow,'[REFERENCE]',:sa,:a,:sa,:sa)""", o=org, p=P[k % len(P)], s=schemes[sk], pk=pkg[pkey],
                      st="rejected" if outcome == "rejected" else "settled", ow=soma, sa=datetime.combine(decided - timedelta(days=14), datetime.min.time(), tzinfo=timezone.utc), a=arup)
            run(db, """insert into claims.claim_outcome (claim_id, outcome, claimed_amount, settled_amount, reason_code, reason_text, department, decided_on)
                       values (:c,:o,null,null,:r,:t,:d,:dd)""", c=cid, o=outcome, r=reason, t=texts.get(reason or ""), d=dept, dd=decided)
    # a few this month so "open to appeal" is shown
    run(db, """update claims.claim_outcome set decided_on = current_date - 3 where id in
               (select id from claims.claim_outcome where outcome = 'rejected' order by department limit 3)""")
    ctx["claims"] = {"c1": c1, "c2": c2, "c3": c3, "c6": c6, "c7": c7, "queries": [qa]}
