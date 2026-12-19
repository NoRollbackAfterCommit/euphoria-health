"""Shared sample data: one hospital group, staff personas from the design pack, patients and family.

Fills ctx with ids other seeds use:
  ctx["org"], ctx["facility"], ctx["lab_facility"], ctx["wards"][code], ctx["roles"][key],
  ctx["users"][key], ctx["patients"] (list of ids, index 0..), ctx["encounters"] (list)
Every staff member signs in with their phone and the development code 123456.
"""
from datetime import date, datetime, timedelta, timezone

from app.db import scalar, run

NOW = datetime.now(timezone.utc)

ROLES = [
    ("operations_lead", "Operations lead"), ("it_admin", "IT administrator"), ("privacy_officer", "Privacy officer"),
    ("lab_technician", "Lab technician"), ("pathologist", "Pathologist"), ("lab_manager", "Lab manager"),
    ("insurance_desk", "Insurance desk executive"), ("billing_manager", "Billing manager"), ("ward_nurse", "Ward nurse"),
    ("care_coordinator", "Care coordinator"), ("nursing_head", "Nursing head"),
    ("doctor", "Doctor"), ("clinic_admin", "Clinic administrator"),
    ("infection_nurse", "Infection control nurse"), ("microbiologist", "Microbiologist"),
    ("physiotherapist", "Physiotherapist"),
    ("care_agency_coordinator", "Care agency coordinator"), ("installer", "Installer"),
    ("patient", "Patient"), ("family", "Family member"),
]
MODULES = ["platform", "reports", "claims", "aftercare", "scribe", "infection", "physio", "eldercare"]

# key, full name, phone, email, kind, roles, language
USERS = [
    ("ops", "Nandini Ghosh", "9000000001", "nandini@meghna.example", "staff", ["operations_lead", "privacy_officer"], "en"),
    ("it", "Sourav Das", "9000000002", "sourav@meghna.example", "staff", ["it_admin"], "en"),
    ("labtech", "Tanmoy Roy", "9000000003", "tanmoy@meghna.example", "staff", ["lab_technician"], "en"),
    ("pathologist", "Dr. Mousumi Chatterjee", "9000000004", "mousumi@meghna.example", "staff", ["pathologist", "lab_manager"], "en"),
    ("soma", "Soma Dutta", "9000000005", "soma@meghna.example", "staff", ["insurance_desk"], "en"),
    ("arup", "Arup Sinha", "9000000006", "arup@meghna.example", "staff", ["billing_manager"], "en"),
    ("nurse", "Sr. Lipika Mondal", "9000000007", "lipika@meghna.example", "staff", ["ward_nurse"], "en"),
    ("coordinator", "Rina Banerjee", "9000000008", "rina@meghna.example", "staff", ["care_coordinator"], "en"),
    ("nursing_head", "Sr. Anjali Sen", "9000000009", "anjali@meghna.example", "staff", ["nursing_head"], "en"),
    ("arindam", "Dr. Arindam Bose", "9000000010", "arindam@meghna.example", "staff", ["doctor"], "en"),
    ("piyali", "Piyali Sarkar", "9000000011", "piyali@meghna.example", "staff", ["clinic_admin"], "en"),
    ("rupa", "Sr. Rupa Saha", "9000000012", "rupa@meghna.example", "staff", ["infection_nurse"], "en"),
    ("kaushik", "Dr. Kaushik Pal", "9000000013", "kaushik@meghna.example", "staff", ["microbiologist"], "en"),
    ("debjani", "Debjani Mitra", "9000000014", "debjani@meghna.example", "staff", ["physiotherapist"], "en"),
    ("agency", "Subhas Kar", "9000000015", "subhas@meghna.example", "staff", ["care_agency_coordinator"], "en"),
    ("installer", "Bikash Hazra", "9000000016", "bikash@meghna.example", "staff", ["installer"], "en"),
    ("admin", "Demo Admin", "9000000000", "admin@meghna.example", "staff",
     [r for r, _ in ROLES if r not in ("patient", "family")], "en"),
    # Patients and family use the phone app, Bengali first.
    ("patient", "Mitali Das", "9100000001", None, "patient", ["patient"], "bn"),
    ("family", "Ritwik Das", "9100000002", None, "family", ["family"], "bn"),
]

PATIENTS = [
    ("MH-240101", "Mitali Das", date(1968, 3, 14), "female", "9100000001"),
    ("MH-240102", "Haripada Mondal", date(1951, 7, 2), "male", "9100000011"),
    ("MH-240103", "Sabita Ghosh", date(1975, 11, 23), "female", "9100000012"),
    ("MH-240104", "Abdul Karim", date(1962, 1, 9), "male", "9100000013"),
    ("MH-240105", "Purnima Halder", date(1988, 5, 30), "female", "9100000014"),
    ("MH-240106", "Gopal Biswas", date(1946, 9, 17), "male", "9100000015"),
    ("MH-240107", "Rekha Paul", date(1957, 12, 4), "female", "9100000016"),
    ("MH-240108", "Sanjay Kumar", date(1980, 8, 21), "male", "9100000017"),
    ("MH-240109", "Ananya Roy", date(1993, 2, 11), "female", "9100000018"),
    ("MH-240110", "Bimal Sarkar", date(1959, 4, 6), "male", "9100000019"),
    ("MH-240111", "Shefali Dey", date(1949, 10, 28), "female", "9100000020"),
    ("MH-240112", "Tapas Majumdar", date(1970, 6, 15), "male", "9100000021"),
]

WARDS = [("MW2", "Medical ward 2", 30), ("SW1", "Surgical ward 1", 28), ("ICU", "Intensive care unit", 12),
         ("MAT", "Maternity", 20), ("ORT", "Orthopaedics", 24), ("PED", "Paediatrics", 18)]

ENGINES = [
    ("document_reader", "Document reader", "PaddleOCR-VL + Gemma 4 E4B", "server", 1),
    ("speech_to_text", "Speech to text", "IndicConformer", "server", 1),
    ("text_to_speech", "Text to speech", "Indic TTS", "server", 1),
    ("note_model", "Note model", "Gemma 4 E4B", "desktop", 2),
    ("pose_tracker", "Pose tracker", "MediaPipe Pose", "phone", 1),
    ("rules", "Rules engine", None, "server", 0),
]


def ins(db, sql: str, **p):
    return scalar(db, sql + " returning id", **p)


def seed(db, ctx: dict) -> None:
    org = ins(db, "insert into core.organisation (name, kind, city, state, default_language) values ('Meghna Hospital','hospital','Kolkata','West Bengal','en')")
    fac = ins(db, "insert into core.facility (org_id, name, kind, code, city) values (:o,'Meghna Hospital, Kolkata','hospital','MHK','Kolkata')", o=org)
    lab = ins(db, "insert into core.facility (org_id, name, kind, code, city) values (:o,'Meghna Diagnostics','lab','MDX','Kolkata')", o=org)
    clinic = ins(db, "insert into core.facility (org_id, name, kind, code, city) values (:o,'Meghna Physio and OPD Clinic','clinic','MPC','Kolkata')", o=org)
    ctx.update(org=org, facility=fac, lab_facility=lab, clinic_facility=clinic, wards={}, roles={}, users={})

    for code, name, beds in WARDS:
        ctx["wards"][code] = ins(db, "insert into core.ward (org_id, facility_id, name, code, beds) values (:o,:f,:n,:c,:b)", o=org, f=fac, n=name, c=code, b=beds)

    for key, name in ROLES:
        rid = ins(db, "insert into core.role (org_id, key, name) values (null, :k, :n)", k=key, n=name)
        ctx["roles"][key] = rid
        for m in MODULES:
            for action in ("view", "edit", "approve") if key not in ("patient", "family") else ("view",):
                run(db, "insert into core.role_permission (role_id, module, action) values (:r,:m,:a)", r=rid, m=m, a=action)

    for key, name, phone, email, kind, roles, lang in USERS:
        uid = ins(db, """insert into core.app_user (org_id, full_name, phone, email, kind, preferred_language, last_sign_in_at)
                         values (:o,:n,:p,:e,:k,:l,:t)""", o=org, n=name, p=phone, e=email, k=kind, l=lang, t=NOW - timedelta(hours=3))
        ctx["users"][key] = uid
        for r in roles:
            run(db, "insert into core.user_role (user_id, role_id) values (:u,:r)", u=uid, r=ctx["roles"][r])

    ctx["patients"] = []
    for mrn, name, dob, sex, phone in PATIENTS:
        ctx["patients"].append(ins(db, """insert into core.patient (org_id, mrn, full_name, date_of_birth, sex, phone, preferred_language)
                                          values (:o,:m,:n,:d,:s,:p,'bn')""", o=org, m=mrn, n=name, d=dob, s=sex, p=phone))
    p0 = ctx["patients"][0]
    run(db, "insert into core.patient_contact (patient_id, full_name, relation, phone, is_primary) values (:p,'Ritwik Das','son','9100000002',true)", p=p0)
    run(db, "insert into core.patient_app_link (patient_id, user_id, relation) values (:p,:u,'self')", p=p0, u=ctx["users"]["patient"])
    run(db, "insert into core.patient_app_link (patient_id, user_id, relation) values (:p,:u,'family')", p=p0, u=ctx["users"]["family"])
    run(db, "insert into core.patient_app_link (patient_id, user_id, relation) values (:p,:u,'family')", p=ctx["patients"][5], u=ctx["users"]["family"])

    ctx["encounters"] = []
    wards = list(ctx["wards"].values())
    for i, pid in enumerate(ctx["patients"]):
        admitted = NOW - timedelta(days=6 - (i % 5), hours=i)
        discharged = admitted + timedelta(days=4) if i % 3 == 0 else None
        ctx["encounters"].append(ins(db, """insert into core.encounter (org_id, patient_id, facility_id, ward_id, kind, bed, admitted_at, discharged_at, attending_user_id, external_ref)
              values (:o,:p,:f,:w,'inpatient',:b,:a,:d,:u,:x)""", o=org, p=pid, f=fac, w=wards[i % len(wards)], b=f"{10 + i}",
              a=admitted, d=discharged, u=ctx["users"]["arindam"], x=f"IP-26-{4100 + i}"))

    for key, name, model, runs_on, tier in ENGINES:
        run(db, """insert into core.ai_engine (org_id, key, name, model_name, model_version, runs_on, tier, status, last_restart_at)
                   values (:o,:k,:n,:m,'1.0',:r,:t,:s,:lr)""", o=org, k=key, n=name, m=model, r=runs_on, t=tier,
            s="busy" if key == "document_reader" else "ready", lr=NOW - timedelta(days=2))
