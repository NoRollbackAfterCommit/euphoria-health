"""Platform shell sample data: the cross-module work queue, approvals, alerts, audit trail, consent,
rule packs and templates (en/bn/hi), connections to hospital systems, retention and data requests.

Generic items only; every module builder adds its own module-specific tasks as well.
All names are sample data (Meghna Hospital, Kolkata is invented). Official values stay placeholders.
"""
import json
from datetime import timedelta

from app.db import run, scalar
from seeds.core import NOW


def ins(db, sql: str, **p):
    return scalar(db, sql + " returning id", **p)


# Realistic access per role: module -> "approve" (view + edit + approve), "edit" (view + edit), "view" (read only), or absent.
# Enforced by app.auth.module_access / require: reads need view, changes need edit, sign-offs need approve.
ACCESS = {
    "operations_lead": {m: "approve" for m in ["platform", "reports", "claims", "aftercare", "scribe", "infection", "physio", "eldercare"]},
    "it_admin": {"platform": "approve"},
    "privacy_officer": {"platform": "approve", "reports": "view", "aftercare": "view", "eldercare": "view"},
    "lab_technician": {"reports": "edit"},
    "pathologist": {"reports": "approve", "infection": "view"},
    "lab_manager": {"reports": "approve", "platform": "view"},
    "insurance_desk": {"claims": "edit", "reports": "view"},
    "billing_manager": {"claims": "approve"},
    # Ward nurses scan missing claim documents from the staff phone app.
    "ward_nurse": {"reports": "view", "claims": "edit", "aftercare": "view", "scribe": "view", "infection": "view"},
    "care_coordinator": {"aftercare": "edit", "reports": "view"},
    "nursing_head": {"aftercare": "approve", "infection": "view", "reports": "view", "eldercare": "view"},
    # Doctors give the clinical sign-off on aftercare call scripts.
    "doctor": {"reports": "view", "claims": "view", "aftercare": "approve", "scribe": "approve", "physio": "view"},
    "clinic_admin": {"scribe": "edit", "physio": "edit", "platform": "view"},
    "infection_nurse": {"infection": "approve", "reports": "view"},
    "microbiologist": {"infection": "approve", "reports": "view"},
    "physiotherapist": {"physio": "approve"},
    "care_agency_coordinator": {"eldercare": "approve"},
    "installer": {"eldercare": "edit"},
    "patient": {},
    "family": {},
}
LEVELS = {"view": ("view",), "edit": ("view", "edit"), "approve": ("view", "edit", "approve")}

EXTRA_USERS = [
    # name, phone, email, status, roles, last sign-in hours ago
    ("Dr. Arnab Sen", "9000000021", "arnab@meghna.example", "invited", [], None),
    ("Rupa Sarkar", "9000000022", "rupa.s@meghna.example", "suspended", ["clinic_admin"], 24 * 7),
    ("Dr. Farhana Rahman", "9000000023", "farhana@meghna.example", "active", ["doctor"], 2),
    ("Tania Khatun", "9000000024", "tania@meghna.example", "active", ["insurance_desk"], 4),
    ("Sr. Mitali Ghosh", "9000000025", "mitali.g@meghna.example", "active", ["nursing_head", "ward_nurse"], 6),
    ("Debashis Pal", "9000000026", "debashis@meghna.example", "active", ["infection_nurse"], 20),
    ("Moumita Kundu", "9000000027", "moumita@meghna.example", "invited", ["ward_nurse"], None),
]

# module, kind, title, detail, priority, minutes waiting, patient index or None, assignee key or None, role key
TASKS = [
    ("reports", "review_result", "Critical potassium on hold", "Pathologist must release it", "urgent", 12, 2, "pathologist", "pathologist"),
    ("aftercare", "call_back", "Red-flag reply on day 3 call", "Breathless after surgery", "urgent", 25, 3, None, "care_coordinator"),
    ("claims", "approve_claim", "Claim file ready to approve", "Both gaps fixed", "high", 40, 7, "admin", "billing_manager"),
    ("scribe", "sign_note", "Consultation note to sign", "Two medicines to confirm", "high", 62, 4, "arindam", "doctor"),
    ("infection", "review_cluster", "Possible cluster in Medical ward 2", "Three matching Klebsiella results", "high", 125, None, "rupa", "infection_nurse"),
    ("physio", "review_plan", "Knee plan: pain score 7", "Pain above stop level", "normal", 190, 9, "debjani", "physiotherapist"),
    ("eldercare", "check_alert", "Low movement at home", "No movement for 2 h", "urgent", 18, 5, None, "care_agency_coordinator"),
    ("reports", "check_value", "One value needs a check", "Haemoglobin unit unclear", "normal", 300, 0, None, "lab_technician"),
    ("claims", "reply_query", "Payer query on discharge", "Reply due today", "high", 400, 1, "soma", "insurance_desk"),
    ("aftercare", "approve_script", "Day 3 call script v4", "Bengali wording in review", "normal", 130, None, "admin", "operations_lead"),
    ("platform", "connection_failed", "Lab system stopped sending", "No results since 09:42", "urgent", 28, None, "admin", "it_admin"),
    ("platform", "assign_role", "New doctor needs a role", "Dr. Arnab Sen joined today", "normal", 180, None, None, "operations_lead"),
    ("platform", "data_request", "Family asked to delete a home record", "Request from her son", "normal", 60 * 26, 10, None, "privacy_officer"),
    ("scribe", "sign_note", "Follow-up note to sign", "Draft from 11:20 visit", "normal", 45, 6, "arindam", "doctor"),
    ("eldercare", "review_install", "Sensor test failed", "Bathroom sensor offline", "normal", 240, 11, None, "installer"),
    ("physio", "review_plan", "Shoulder plan ends Friday", "Decide next step", "normal", 60 * 20, 8, None, "physiotherapist"),
]

RULE_PACKS = [
    # module, key, name, status, versions (list of (definition, note, approved?))
    ("reports", "critical_values", "Critical values", "approved", [
        ({"potassium": {"low": "[LIMIT]", "high": "[LIMIT]"}, "sodium": {"low": "[LIMIT]", "high": "[LIMIT]"}}, "First version", True),
        ({"potassium": {"low": "[LIMIT]", "high": "[LIMIT]"}, "sodium": {"low": "[LIMIT]", "high": "[LIMIT]"}, "glucose": {"low": "[LIMIT]"}}, "Added glucose", True),
        ({"potassium": {"low": "[LIMIT]", "high": "[LIMIT]"}, "sodium": {"low": "[LIMIT]", "high": "[LIMIT]"}, "glucose": {"low": "[LIMIT]", "high": "[LIMIT]"}}, "Glucose upper limit", True),
    ]),
    ("claims", "scheme_checklist", "Scheme document checklist", "in_review", [
        ({"required": ["admission_form", "discharge_summary", "final_bill"]}, "First version", True),
        ({"required": ["admission_form", "discharge_summary", "final_bill", "implant_sticker"]}, "Implant sticker for joints", False),
    ]),
    ("aftercare", "red_flags", "Red-flag replies", "approved", [
        ({"words": ["breathless", "chest pain", "bleeding"], "action": "call_back_within_30_min"}, "First version", True),
    ]),
    ("infection", "cluster_rules", "Cluster rules", "approved", [
        ({"same_organism": 3, "window_days": 7, "same_ward": True}, "First version", True),
        ({"same_organism": 3, "window_days": 6, "same_ward": True}, "Window six days", True),
    ]),
    ("physio", "pain_stop", "Pain stop level", "in_review", [
        ({"stop_at_pain": "[LIMIT]"}, "First version", True),
        ({"stop_at_pain": "[LIMIT]", "notify_therapist": True}, "Notify therapist", False),
    ]),
    ("eldercare", "inactivity", "Inactivity thresholds", "draft", [
        ({"day_hours": "[LIMIT]", "night_hours": "[LIMIT]"}, "First draft", False),
    ]),
]

TEMPLATES = [
    ("aftercare", "day3_call", "Day 3 call script", "in_review", [
        {"en": "Hello, this is Meghna Hospital. How are you feeling today?",
         "bn": "নমস্কার, মেঘনা হাসপাতাল থেকে বলছি। আজ আপনি কেমন আছেন?",
         "hi": "नमस्ते, मेघना अस्पताल से बोल रहे हैं। आज आप कैसा महसूस कर रहे हैं?"},
        {"en": "Hello, this is the care team at Meghna Hospital. How is your breathing today? Any pain?",
         "bn": "নমস্কার, মেঘনা হাসপাতালের যত্ন দল থেকে বলছি। আজ শ্বাস নিতে কেমন লাগছে? কোনো ব্যথা আছে?",
         "hi": "नमस्ते, मेघना अस्पताल की देखभाल टीम से बोल रहे हैं। आज साँस कैसी है? कोई दर्द?"},
    ]),
    ("reports", "report_ready_sms", "Report ready message", "approved", [
        {"en": "Your report from Meghna Diagnostics is ready. Open the app to read it.",
         "bn": "মেঘনা ডায়াগনস্টিক্স থেকে আপনার রিপোর্ট তৈরি। অ্যাপ খুলে পড়ুন।",
         "hi": "मेघना डायग्नोस्टिक्स से आपकी रिपोर्ट तैयार है। ऐप खोलकर पढ़ें।"},
    ]),
    ("physio", "exercise_reminder", "Exercise reminder", "approved", [
        {"en": "Time for today's exercises. It takes about 10 minutes.",
         "bn": "আজকের ব্যায়ামের সময় হয়েছে। প্রায় ১০ মিনিট লাগবে।",
         "hi": "आज के व्यायाम का समय हो गया है। लगभग 10 मिनट लगेंगे।"},
    ]),
    ("eldercare", "family_alert", "Family alert message", "draft", [
        {"en": "Less movement at home since the morning. Please call to check.",
         "bn": "সকাল থেকে বাড়িতে নড়াচড়া কম। একবার ফোন করে দেখুন।",
         "hi": "सुबह से घर में हलचल कम है। कृपया फ़ोन करके देखें।"},
    ]),
    ("claims", "query_reply", "Payer query reply", "in_review", [
        {"en": "Please find the requested documents attached for claim [CLAIM NUMBER].",
         "bn": "দাবি [CLAIM NUMBER]-এর জন্য চাওয়া নথি সংযুক্ত করা হলো।",
         "hi": "दावा [CLAIM NUMBER] के लिए माँगे गए दस्तावेज़ संलग्न हैं।"},
    ]),
]

CONNECTIONS = [
    # name, system_kind, method, config, status, minutes since last exchange, error
    ("Lab system", "lab_system", "watched_folder", {"path": "\\\\lab-server\\results", "every": "1 min", "direction": "in", "carries": "Finished results"}, "failing", 116,
     "Access to the results folder was refused."),
    ("Hospital information system", "his", "hl7", {"version": "2.5", "direction": "in", "carries": "Admissions, discharges, bed moves"}, "ok", 1, None),
    ("Pharmacy system", "pharmacy", "fhir", {"mode": "read only", "direction": "in", "carries": "Discharge medicines"}, "ok", 3, None),
    ("Billing system", "clinic_software", "api", {"direction": "both", "carries": "Final bills, claim status"}, "ok", 6, None),
    ("WhatsApp messages", "whatsapp", "api", {"direction": "out", "carries": "Report links, reminders"}, "ok", 2, None),
    ("Phone calls", "telephony", "sip", {"direction": "both", "carries": "Aftercare calls"}, "ok", 9, None),
    ("Health records server", "fhir_server", "fhir", {"direction": "out", "carries": "Signed notes"}, "ok", 14, None),
]

RETENTION = [
    ("Lab reports and results", None, "Medical records rules"),
    ("Claim files", None, "Payer agreement"),
    ("Call recordings", None, "Consent for aftercare calls"),
    ("Consultation audio", 0, "Deleted after the note is signed"),
    ("Exercise video", 0, "Not kept: stays on the phone"),
    ("Home sensor events", None, "Consent for home monitoring"),
    ("Audit log", None, "Kept for inspection"),
]


def seed(db, ctx: dict) -> None:
    org, users, roles, patients = ctx["org"], ctx["users"], ctx["roles"], ctx["patients"]

    # ---- Realistic role access (replaces the all-access default from core)
    for key, rid in roles.items():
        run(db, "delete from core.role_permission where role_id = :r", r=rid)
        for module, level in ACCESS.get(key, {}).items():
            for action in LEVELS[level]:
                run(db, "insert into core.role_permission (role_id, module, action) values (:r,:m,:a)", r=rid, m=module, a=action)

    # ---- More people: invited with no role, paused, a few more active
    for name, phone, email, status, rkeys, hrs in EXTRA_USERS:
        uid = ins(db, """insert into core.app_user (org_id, full_name, phone, email, kind, status, last_sign_in_at, created_at)
                         values (:o,:n,:p,:e,'staff',:s,:t,:c)""", o=org, n=name, p=phone, e=email, s=status,
                  t=NOW - timedelta(hours=hrs) if hrs else None, c=NOW - timedelta(hours=3 if status == "invited" else 24 * 60))
        users[name] = uid
        for r in rkeys:
            run(db, "insert into core.user_role (user_id, role_id) values (:u,:r)", u=uid, r=roles[r])

    # ---- Claim document + extraction behind the claim task (split view with sources)
    doc = ins(db, """insert into core.document (org_id, patient_id, encounter_id, source, doc_type, file_uri, page_count, uploaded_by_user_id, received_at)
                     values (:o,:p,:e,'upload','claim_file','sample://claims/MH-240108.pdf',4,:u,:t)""",
              o=org, p=patients[7], e=ctx["encounters"][7], u=users["soma"], t=NOW - timedelta(hours=2))
    pages = [ins(db, "insert into core.document_page (document_id, page_no) values (:d,:n)", d=doc, n=n) for n in range(1, 5)]
    eng = scalar(db, "select id from core.ai_engine where org_id=:o and key='document_reader'", o=org)
    job = ins(db, """insert into core.ai_job (org_id, engine_id, module, subject_table, subject_id, status, queued_at, started_at, finished_at, duration_ms)
                     values (:o,:e,'claims','core.document',:d,'done',:t,:t,:t,8400)""", o=org, e=eng, d=doc, t=NOW - timedelta(hours=2))
    ext = ins(db, """insert into core.extraction (org_id, document_id, ai_job_id, engine, model_version, status, finished_at)
                     values (:o,:d,:j,'document_reader','1.0','done',:t)""", o=org, d=doc, j=job, t=NOW - timedelta(hours=2))
    fields = [
        ("Patient", "Sanjay Kumar, 46, male", 0, 0.98, False, 3),
        ("Procedure", "Total knee replacement, right", 1, 0.95, False, 6),
        ("Scheme package", "[PACKAGE CODE]", 0, 0.91, False, 9),
        ("Stay", "5 nights", 2, 0.97, False, 4),
        ("Implant serial", "[SERIAL NUMBER]", 2, 0.61, True, 11),
        ("Amount claimed", "[RATE]", 3, 0.93, False, 14),
    ]
    for key, val, pg, conf, check, line in fields:
        run(db, """insert into core.extracted_field (extraction_id, page_id, field_key, value_text, confidence, needs_check, bbox)
                   values (:x,:p,:k,:v,:c,:n,cast(:b as jsonb))""", x=ext, p=pages[pg], k=key, v=val, c=conf, n=check,
            b=json.dumps({"line": line}))

    # ---- Open tasks across modules
    task_ids = {}
    for module, kind, title, detail, prio, mins, pidx, who, role in TASKS:
        st, sid = (None, None)
        if kind == "approve_claim":
            st, sid = "core.extraction", ext
        tid = ins(db, """insert into core.task (org_id, module, kind, title, detail, priority, status, patient_id, encounter_id, subject_table, subject_id,
                                                assigned_to_user_id, assigned_role_id, due_at, created_at, updated_at)
                         values (:o,:m,:k,:t,:d,:p,'open',:pt,:e,:st,:sid,:u,:r,:due,:c,:c)""",
                  o=org, m=module, k=kind, t=title, d=detail, p=prio, pt=patients[pidx] if pidx is not None else None,
                  e=ctx["encounters"][pidx] if pidx is not None else None, st=st, sid=sid,
                  u=users[who] if who else None, r=roles[role], due=NOW + timedelta(hours=2 if prio == "urgent" else 8),
                  c=NOW - timedelta(minutes=mins))
        task_ids[title] = tid

    # ---- Closed tasks over the past 14 days (feeds sparklines and history)
    mods = ["reports", "claims", "aftercare", "scribe", "infection", "physio", "eldercare"]
    for d in range(14):
        for i, m in enumerate(mods):
            for k in range((d * 3 + i * 5) % 4 + 1):
                created = NOW - timedelta(days=d, hours=k * 2 + 1)
                closer = users["admin"] if (d + k) % 2 else users["ops"]
                tid = ins(db, """insert into core.task (org_id, module, kind, title, priority, status, assigned_role_id, created_at, updated_at, closed_at, closed_by_user_id, outcome)
                                 values (:o,:m,'review','Reviewed item',:p,'done',:r,:c,:c,:cl,:u,'approved')""",
                          o=org, m=m, p=["normal", "high", "normal", "urgent"][k % 4], r=roles["operations_lead"], c=created,
                          cl=created + timedelta(minutes=20 + k * 15), u=closer)
                if d < 3 and k == 0:
                    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, decided_by_user_id, decided_as_role, decided_at)
                               values (:o,:m,'core.task',:s,'approved',:u,'Operations lead',:t)""", o=org, m=m, s=tid, u=closer, t=created + timedelta(minutes=30))

    # A task closed today for the "done" tab on the phone
    ins(db, """insert into core.task (org_id, module, kind, title, detail, priority, status, patient_id, assigned_to_user_id, assigned_role_id, created_at, closed_at, closed_by_user_id, outcome)
               values (:o,'aftercare','call_back','Called back Bimal Sarkar','All fine','normal','done',:p,:u,:r,:c,:cl,:u,'done')""",
        o=org, p=patients[9], u=users["admin"], r=roles["care_coordinator"], c=NOW - timedelta(hours=5), cl=NOW - timedelta(hours=4))

    # ---- Rule packs with versions
    pack_ids = {}
    for module, key, name, status, versions in RULE_PACKS:
        pid = ins(db, "insert into core.rule_pack (org_id, module, key, name, status, updated_at) values (:o,:m,:k,:n,:s,:u)",
                  o=org, m=module, k=key, n=name, s=status, u=NOW - timedelta(days=len(versions)))
        pack_ids[key] = pid
        current = None
        for n, (definition, note, approved) in enumerate(versions, 1):
            vid = ins(db, """insert into core.rule_pack_version (rule_pack_id, version_no, definition, change_note, changed_by_user_id, approved_by_user_id, approved_at, created_at)
                             values (:p,:n,cast(:d as jsonb),:c,:u,:a,:at,:t)""", p=pid, n=n, d=json.dumps(definition), c=note,
                      u=users["ops"], a=users["admin"] if approved else None, at=NOW - timedelta(days=20 - n * 3) if approved else None,
                      t=NOW - timedelta(days=21 - n * 3))
            if approved:
                current = vid
        if current:
            run(db, "update core.rule_pack set current_version_id = :v where id = :p", v=current, p=pid)

    # ---- Templates with versions in three languages
    tmpl_ids = {}
    for module, key, name, status, versions in TEMPLATES:
        tid = ins(db, "insert into core.template (org_id, module, key, name, status, updated_at) values (:o,:m,:k,:n,:s,:u)",
                  o=org, m=module, k=key, n=name, s=status, u=NOW - timedelta(days=len(versions)))
        tmpl_ids[key] = tid
        for n, bodies in enumerate(versions, 1):
            # day 3 call script is at version 4: versions 1-2 are older history
            vno = n + 2 if key == "day3_call" else n
            last = n == len(versions)
            approved = not (last and status in ("in_review", "draft"))
            for lang, body in bodies.items():
                run(db, """insert into core.template_version (template_id, version_no, language, body, approved_by_user_id, approved_at, created_at)
                           values (:t,:n,:l,:b,:a,:at,:c)""", t=tid, n=vno, l=lang, b=body,
                    a=users["admin"] if approved else None, at=NOW - timedelta(days=10 - n) if approved else None, c=NOW - timedelta(days=12 - n * 2))
    # Two-step approval: the clinical wording of the day 3 script v4 is already approved by a doctor
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, reason, decided_by_user_id, decided_as_role, decided_at)
               values (:o,'aftercare','core.template',:s,'approved','Clinical wording v4',:u,'Doctor',:t)""",
        o=org, s=tmpl_ids["day3_call"], u=users["arindam"], t=NOW - timedelta(hours=20))

    # ---- Connections and runs
    for ci, (name, kind, method, config, status, mins, err) in enumerate(CONNECTIONS):
        cid = ins(db, """insert into core.connection (org_id, facility_id, name, system_kind, method, config, status, last_exchange_at, last_error)
                         values (:o,:f,:n,:k,:m,cast(:c as jsonb),:s,:t,:e)""", o=org, f=ctx["facility"], n=name, k=kind, m=method,
                  c=json.dumps(config), s=status, t=NOW - timedelta(minutes=mins), e=err)
        for h in range(24):
            started = NOW - timedelta(hours=h, minutes=mins % 60)
            failed = status == "failing" and h < 2
            run(db, """insert into core.connection_run (connection_id, started_at, finished_at, rows_read, rows_failed, status, error)
                       values (:c,:s,:f,:r,:rf,:st,:e)""", c=cid, s=started, f=started + timedelta(seconds=4), r=0 if failed else (4 + ci * 3) + (h * 7 + ci * 5) % (12 + ci * 6),
                rf=0 if not failed else 6, st="failed" if failed else "ok", e=err if failed else None)

    # ---- Consent records
    purposes = ["report_delivery", "aftercare_calls", "scribe_recording", "physio_tracking", "eldercare_monitoring", "data_sharing"]
    for i, pid in enumerate(patients):
        for j in range(2):
            purpose = purposes[(i + j * 3) % len(purposes)]
            withdrawn = NOW - timedelta(days=1) if (i, j) in ((3, 1), (7, 0)) else None
            run(db, """insert into core.consent (org_id, patient_id, purpose, given_by, method, language, wording_shown, given_at, withdrawn_at, recorded_by_user_id)
                       values (:o,:p,:pu,:gb,:m,'bn',:w,:g,:wd,:u)""", o=org, p=pid, pu=purpose, gb="guardian" if i in (5, 10) else "patient",
                    m=["spoken", "tap", "signed"][(i + j) % 3], w="Consent wording v2 (Bengali)", g=NOW - timedelta(days=30 - i), wd=withdrawn,
                    u=users["coordinator"])

    # ---- Retention
    for kind, days, basis in RETENTION:
        run(db, "insert into core.retention_policy (org_id, data_kind, keep_days, basis) values (:o,:k,:d,:b)", o=org, k=kind, d=days, b=basis)

    # ---- Data requests: waiting, with another approver, deleted, export
    run(db, """insert into core.data_request (org_id, patient_id, kind, requested_at, requested_by, status, note)
               values (:o,:p,'delete',:t,'Son (family)','open','Home sensor record')""", o=org, p=patients[10], t=NOW - timedelta(hours=26))
    run(db, """insert into core.data_request (org_id, patient_id, kind, requested_at, requested_by, status, note)
               values (:o,:p,'delete',:t,'Patient','open','Call recordings')""", o=org, p=patients[3], t=NOW - timedelta(hours=8))
    run(db, """insert into core.data_request (org_id, patient_id, kind, requested_at, requested_by, status, handled_by_user_id, note)
               values (:o,:p,'delete',:t,'Patient','in_progress',:u,'Exercise history')""", o=org, p=patients[8], t=NOW - timedelta(days=2), u=users["it"])
    run(db, """insert into core.data_request (org_id, patient_id, kind, requested_at, requested_by, status, handled_by_user_id, completed_at, note)
               values (:o,:p,'delete',:t,'Daughter (guardian)','done',:u,:c,'Consultation audio')""", o=org, p=patients[6],
        t=NOW - timedelta(days=6), u=users["ops"], c=NOW - timedelta(days=4))
    run(db, """insert into core.data_request (org_id, patient_id, kind, requested_at, requested_by, status, note)
               values (:o,:p,'export',:t,'Patient','open','Copy of all reports')""", o=org, p=patients[2], t=NOW - timedelta(hours=30))

    # ---- AI jobs today (engine activity, queues)
    engines = {r: scalar(db, "select id from core.ai_engine where org_id=:o and key=:k", o=org, k=r)
               for r in ("document_reader", "speech_to_text", "text_to_speech", "note_model", "pose_tracker", "rules")}
    jobmods = {"document_reader": ["reports", "claims"], "speech_to_text": ["scribe", "aftercare"], "text_to_speech": ["aftercare"],
               "note_model": ["scribe", "reports"], "pose_tracker": ["physio"], "rules": ["infection", "eldercare"]}
    for key, eid in engines.items():
        n_jobs = {"document_reader": 34, "speech_to_text": 18, "text_to_speech": 12, "note_model": 15, "pose_tracker": 9, "rules": 22}[key]
        for i in range(n_jobs):
            t = NOW - timedelta(minutes=20 + i * 23)
            run(db, """insert into core.ai_job (org_id, engine_id, module, status, queued_at, started_at, finished_at, duration_ms, error)
                       values (:o,:e,:m,:s,:t,:t,:f,:d,:er)""", o=org, e=eid, m=jobmods[key][i % len(jobmods[key])],
                s="failed" if i == 7 and key == "document_reader" else "done", t=t, f=t + timedelta(seconds=6 + i % 9),
                d=(6 + i % 9) * 1000 + 300, er="Page too blurry" if i == 7 and key == "document_reader" else None)
    for i in range(2):
        run(db, "insert into core.ai_job (org_id, engine_id, module, status, queued_at) values (:o,:e,'scribe','queued',:t)",
            o=org, e=engines["document_reader"], t=NOW - timedelta(minutes=i + 1))
    run(db, "insert into core.ai_job (org_id, engine_id, module, status, queued_at, started_at) values (:o,:e,'scribe','running',:t,:t)",
        o=org, e=engines["document_reader"], t=NOW - timedelta(minutes=1))

    # ---- Notifications (alerts on the phone): staff + family
    staff_alerts = [
        ("admin", "Call back Abdul Karim", "Breathless on day 3 call", task_ids["Red-flag reply on day 3 call"], 25, None),
        ("admin", "Lab results are delayed", "Lab link is down. IT told.", task_ids["Lab system stopped sending"], 28, None),
        ("admin", "Two documents received", "Sanjay Kumar, bed 17", task_ids["Claim file ready to approve"], 70, 60),
        ("admin", "Your script edit is in review", "Day 3 call script v4", task_ids["Day 3 call script v4"], 60 * 20, 60 * 19),
        ("admin", "New exercise plan", "Ananya Roy, from Debjani Mitra", None, 60 * 40, 60 * 39),
        ("admin", "Scanning now works offline", "Runs on this phone", None, 60 * 70, 60 * 69),
        ("nurse", "Critical potassium on hold", "Sabita Ghosh", task_ids["Critical potassium on hold"], 12, None),
        ("nurse", "Ward round notes ready", "Medical ward 2", None, 60 * 5, 60 * 4),
    ]
    for who, title, body, tid, mins, read_mins in staff_alerts:
        run(db, """insert into core.notification (org_id, user_id, channel, title, body, subject_table, subject_id, status, sent_at, delivered_at, read_at, created_at)
                   values (:o,:u,'in_app',:t,:b,:st,:s,:status,:c,:c,:r,:c)""", o=org, u=users[who], t=title, b=body,
            st="core.task" if tid else None, s=tid, status="read" if read_mins else "delivered",
            c=NOW - timedelta(minutes=mins), r=NOW - timedelta(minutes=read_mins) if read_mins else None)
    fam = [
        ("বাড়ির খবর: নড়াচড়া কম", "সকাল ৯টার পর থেকে নড়াচড়া কম", patients[5], 50, None),
        ("নতুন রিপোর্ট এসেছে", "রক্ত পরীক্ষা। ডাক্তার সই করেছেন।", patients[0], 60 * 3, None),
        ("আজকের ব্যায়াম", "৩টির মধ্যে ১টি হয়েছে", patients[0], 60 * 6, 60 * 5),
    ]
    for title, body, pid, mins, read_mins in fam:
        run(db, """insert into core.notification (org_id, user_id, patient_id, channel, title, body, status, sent_at, read_at, created_at)
                   values (:o,:u,:p,'push',:t,:b,:s,:c,:r,:c)""", o=org, u=users["family"], p=pid, t=title, b=body,
            s="read" if read_mins else "delivered", c=NOW - timedelta(minutes=mins), r=NOW - timedelta(minutes=read_mins) if read_mins else None)
    # A WhatsApp message that failed (shows in audit / alerts history)
    run(db, """insert into core.notification (org_id, patient_id, channel, title, status, error, created_at)
               values (:o,:p,'whatsapp','Report ready','failed','Number not on WhatsApp',:c)""", o=org, p=patients[4], c=NOW - timedelta(hours=3))

    # ---- Devices (app lock on for the admin's Android phone)
    run(db, """insert into core.device (org_id, user_id, platform, app_version, app_lock_enabled, last_seen_at)
               values (:o,:u,'android','1.0.0',true,:t)""", o=org, u=users["admin"], t=NOW - timedelta(minutes=30))
    run(db, """insert into core.device (org_id, user_id, platform, app_version, app_lock_enabled, last_seen_at)
               values (:o,:u,'android','1.0.0',false,:t)""", o=org, u=users["family"], t=NOW - timedelta(hours=1))

    # ---- Audit trail: people, local AI engines and the system
    def audit(mins, uid, module, action, st=None, sid=None, before=None, after=None, ip="10.20.1.15"):
        run(db, """insert into core.audit_log (org_id, occurred_at, user_id, module, action, subject_table, subject_id, before, after, ip)
                   values (:o,:t,:u,:m,:a,:st,:s,cast(:b as jsonb),cast(:af as jsonb),cast(:ip as inet))""",
            o=org, t=NOW - timedelta(minutes=mins), u=uid, m=module, a=action, st=st, s=str(sid) if sid else None,
            b=json.dumps(before) if before is not None else None, af=json.dumps(after) if after is not None else None, ip=ip)

    people = ["ops", "it", "pathologist", "soma", "arindam", "rupa", "debjani", "nurse", "coordinator", "admin"]
    for i, k in enumerate(people):
        audit(15 + i * 37, users[k], "platform", "auth.sign_in", "core.app_user", users[k], ip=f"10.20.1.{20 + i}")
    audit(9, None, "reports", "ai.read_document", "core.document", doc, after={"engine": "Document reader", "pages": 4, "fields": 6, "needs_check": 1})
    audit(31, None, "scribe", "ai.draft_note", None, None, after={"engine": "Note model", "words": 412})
    audit(48, None, "aftercare", "ai.transcribe_call", None, None, after={"engine": "Speech to text", "language": "bn", "minutes": 4})
    audit(116, None, "platform", "connection.failed", "core.connection", None, after={"connection": "Lab system", "error": "Access to the results folder was refused."})
    audit(118, None, "platform", "system.backup", None, None, after={"status": "complete", "size_gb": 212})
    audit(60 * 26, None, "platform", "system.backup", None, None, after={"status": "complete", "size_gb": 209})
    audit(40, users["pathologist"], "reports", "report.release", "reports.report", None,
          before={"status": "on_hold"}, after={"status": "sent", "source": "Lab report p. 1", "reason": "Repeat sample confirms"})
    audit(55, users["soma"], "claims", "field.correct", "core.extracted_field", None,
          before={"Implant serial": "[SERIAL NUMBER]?"}, after={"Implant serial": "[SERIAL NUMBER]", "source": "Implant sticker photo", "reason": "Read from sticker"})
    audit(75, users["arindam"], "scribe", "note.sign", None, None, after={"note": "Consultation, Ananya Roy"})
    audit(140, users["admin"], "platform", "role.assign", "core.app_user", users["coordinator"], before={"roles": []}, after={"roles": ["care_coordinator"]})
    audit(60 * 20, users["admin"], "aftercare", "template.edit", "core.template", tmpl_ids["day3_call"], before={"version": 3}, after={"version": 4, "reason": "Ask about breathing"})
    audit(60 * 20 - 30, users["arindam"], "aftercare", "template.approve_clinical", "core.template", tmpl_ids["day3_call"], after={"version": 4, "step": "clinical"})
    audit(60 * 30, users["ops"], "platform", "retention.change", "core.retention_policy", None,
          before={"Call recordings": "[RETENTION PERIOD]"}, after={"Call recordings": "[RETENTION PERIOD]", "reason": "Legal review"})
    audit(60 * 50, users["ops"], "platform", "user.suspend", "core.app_user", users["Rupa Sarkar"], before={"status": "active"}, after={"status": "suspended", "reason": "On leave"})
    audit(180, users["ops"], "platform", "user.invite", "core.app_user", users["Dr. Arnab Sen"], after={"name": "Dr. Arnab Sen", "status": "invited"})
    audit(60 * 4, users["rupa"], "infection", "cluster.open", None, None, after={"ward": "Medical ward 2", "organism": "Klebsiella"})
    audit(60 * 70, users["it"], "platform", "engine.restart", "core.ai_engine", engines["document_reader"], after={"engine": "Document reader"})
    for d in range(1, 6):
        audit(60 * 24 * d + 30, users["ops"], "platform", "auth.sign_in", "core.app_user", users["ops"])
        audit(60 * 24 * d + 90, None, "reports", "ai.read_document", None, None, after={"engine": "Document reader", "pages": 3 + d})
        audit(60 * 24 * d + 200, users["pathologist"], "reports", "report.release", None, None, after={"status": "sent"})

    ctx["platform"] = {"tasks": task_ids, "templates": tmpl_ids, "packs": pack_ids}
