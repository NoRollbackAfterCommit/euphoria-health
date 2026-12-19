"""Scribe sample data: templates, the clinic formulary, today's consultations for Dr. Arindam Bose in every state
(waiting, recording, needs check, draft ready, signed, signed but not sent), eight weeks of signed notes for the
quality page, doctors and devices, and clinic settings.

Sample data only (Meghna Hospital, Kolkata). Doses stay as [DOSE]. Unclear words in a transcript are wrapped in [[ ]].
"""
import json
import random
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.db import run, scalar

IST = ZoneInfo("Asia/Kolkata")
NOW = datetime.now(timezone.utc)
TODAY0 = datetime.now(IST).replace(hour=0, minute=0, second=0, microsecond=0)


def at(h: int, m: int = 0, days: int = 0) -> datetime:
    return TODAY0 + timedelta(days=days, hours=h, minutes=m)


def ins(db, sql: str, **p):
    return scalar(db, sql + " returning id", **p)


SECTIONS = [("complaints", "Complaints", "What the patient came with, in their words"),
            ("history", "History", "Past illness, allergies, medicines already taken"),
            ("examination", "Examination", "Findings and measurements the doctor said aloud"),
            ("assessment", "Assessment", "The doctor's working diagnosis"),
            ("plan", "Plan", "Medicines, tests and when to come back")]

TEMPLATES = [
    ("general_medicine", "General medicine", "approved", SECTIONS),
    ("paediatrics", "Paediatrics", "approved", SECTIONS[:2] + [("growth", "Growth and feeding", "Weight, height, feeding")] + SECTIONS[2:]),
    ("orthopaedics", "Orthopaedics", "approved", SECTIONS[:3] + [("imaging", "Imaging", "X-ray or scan findings said aloud")] + SECTIONS[3:]),
    ("diabetes", "Diabetes review", "approved", SECTIONS[:2] + [("sugar", "Sugar readings", "Readings the patient brought")] + SECTIONS[2:]),
    ("ent", "ENT", "draft", SECTIONS),
]

# generic, form, strengths, aliases
FORMULARY = [
    ("Paracetamol", "tablet", ["[DOSE]"], ["Dolo", "Calpol", "Crocin", "পেরাসিটামল"]),
    ("Paracetamol", "syrup", ["[DOSE]"], ["Calpol syrup"]),
    ("Cetirizine", "tablet", ["[DOSE]"], ["Cetzine", "Okacet"]),
    ("Ambroxol", "syrup", ["[DOSE]"], ["Mucolite", "Ambrodil"]),
    ("Amoxicillin", "capsule", ["[DOSE]"], ["Mox", "Novamox"]),
    ("Azithromycin", "tablet", ["[DOSE]"], ["Azee", "Azithral"]),
    ("Pantoprazole", "tablet", ["[DOSE]"], ["Pan", "Pantocid"]),
    ("Omeprazole", "capsule", ["[DOSE]"], ["Omez"]),
    ("Metformin", "tablet", ["[DOSE]"], ["Glycomet"]),
    ("Glimepiride", "tablet", ["[DOSE]"], ["Amaryl"]),
    ("Amlodipine", "tablet", ["[DOSE]"], ["Amlong", "Stamlo"]),
    ("Telmisartan", "tablet", ["[DOSE]"], ["Telma"]),
    ("Atorvastatin", "tablet", ["[DOSE]"], ["Atorva", "Lipitor"]),
    ("Aspirin", "tablet", ["[DOSE]"], ["Ecosprin", "Disprin"]),
    ("Clopidogrel", "tablet", ["[DOSE]"], ["Clopilet", "Plavix"]),
    ("Ibuprofen", "tablet", ["[DOSE]"], ["Brufen"]),
    ("Diclofenac", "gel", ["[DOSE]"], ["Volini", "Voveran gel"]),
    ("Montelukast", "tablet", ["[DOSE]"], ["Montair"]),
    ("Salbutamol", "inhaler", ["[DOSE]"], ["Asthalin"]),
    ("Domperidone", "tablet", ["[DOSE]"], ["Domstal"]),
    ("Ondansetron", "tablet", ["[DOSE]"], ["Emeset"]),
    ("Oral rehydration salts", "sachet", ["[DOSE]"], ["ORS", "Electral"]),
    ("Cholecalciferol", "sachet", ["[DOSE]"], ["Vitamin D3", "Uprise D3"]),
    ("Calcium carbonate", "tablet", ["[DOSE]"], ["Shelcal"]),
    ("Ferrous sulphate with folic acid", "tablet", ["[DOSE]"], ["Iron folic"]),
    ("Levothyroxine", "tablet", ["[DOSE]"], ["Thyronorm", "Eltroxin"]),
    ("Warfarin", "tablet", ["[DOSE]"], ["Warf"]),
    ("Insulin glargine", "injection", ["[DOSE]"], ["Lantus", "Basalog"]),
    ("Ciprofloxacin", "drops", ["[DOSE]"], ["Ciplox eye drops"]),
    ("Levocetirizine", "tablet", ["[DOSE]"], ["Levocet"]),
]

EXTRA_PATIENTS = [  # mrn, name, dob, sex
    ("MH-SC-001", "Sharmila Dutta", date(1988, 4, 9), "female"), ("MH-SC-002", "Farhan Ali", date(1997, 1, 15), "male"),
    ("MH-SC-003", "Priya Das", date(1985, 7, 30), "female"), ("MH-SC-004", "Subhash Ghosh", date(1959, 3, 3), "male"),
    ("MH-SC-005", "Mitali Roy", date(1992, 10, 12), "female"), ("MH-SC-006", "Tapan Mandal", date(1968, 8, 22), "male"),
    ("MH-SC-007", "Rukhsana Begum", date(1980, 12, 1), "female"), ("MH-SC-008", "Debashis Pal", date(1974, 5, 17), "male"),
]
DOCTORS = [("sohini", "Dr. Sohini Chatterjee", "9000000110", "active"), ("imran", "Dr. Imran Hossain", "9000000111", "invited")]

CONSENT = {
    "bn": "এই আলাপ রেকর্ড করা হবে যাতে ডাক্তারবাবুর নোট লেখা সহজ হয়। নোটে সই হলে রেকর্ডিং মুছে দেওয়া হবে। আপনি কি রাজি?",
    "en": "This conversation will be recorded to help the doctor write the note. The recording is deleted once the note is signed. Do you agree?",
    "hi": "यह बातचीत रिकॉर्ड होगी ताकि डॉक्टर नोट लिख सकें। नोट पर हस्ताक्षर होते ही रिकॉर्डिंग मिटा दी जाएगी। क्या आप सहमत हैं?",
}


def seed(db, ctx: dict) -> None:
    org, clinic = ctx["org"], ctx["clinic_facility"]
    arindam = ctx["users"]["arindam"]
    rnd = random.Random(11)

    # ---------------------------------------------------------- doctors and devices
    docs = {"arindam": arindam}
    for key, name, phone, status in DOCTORS:
        uid = ins(db, """insert into core.app_user (org_id, full_name, phone, email, kind, preferred_language, status, last_sign_in_at)
                         values (:o,:n,:p,:e,'staff','en',:s,:t)""", o=org, n=name, p=phone, e=f"{key}@meghna.example", s=status,
                  t=NOW - timedelta(hours=5) if status == "active" else None)
        run(db, "insert into core.user_role (user_id, role_id) values (:u,:r)", u=uid, r=ctx["roles"]["doctor"])
        docs[key] = uid
    devices = {}
    for key, platform, ver, seen in [("arindam", "android", "1.4.0", NOW - timedelta(minutes=12)), ("sohini", "ios", "1.2.3", NOW - timedelta(days=1))]:
        devices[key] = ins(db, "insert into core.device (org_id, user_id, platform, app_version, app_lock_enabled, last_seen_at) values (:o,:u,:p,:v,true,:s)",
                           o=org, u=docs[key], p=platform, v=ver, s=seen)
    devices["room4"] = ins(db, "insert into core.device (org_id, user_id, platform, app_version, last_seen_at) values (:o,null,'desktop','1.4.0',:s)",
                           o=org, s=NOW - timedelta(minutes=3))

    # ---------------------------------------------------------- templates
    tmpl = {}
    for key, name, status, secs in TEMPLATES:
        tid = ins(db, "insert into scribe.note_template (org_id, specialty, name, status) values (:o,:s,:n,:st)", o=org, s=key, n=name, st=status)
        tmpl[key] = tid
        for pos, (sk, title, guide) in enumerate(secs, 1):
            req = sk in ("complaints", "assessment", "plan")
            run(db, "insert into scribe.note_template_section (note_template_id, position, key, title, guidance) values (:t,:p,:k,:ti,:g)",
                t=tid, p=pos, k=sk, ti=title, g=("[required] " if req else "") + guide)

    # ---------------------------------------------------------- formulary
    form = {}
    for gen, frm, strengths, aliases in FORMULARY:
        fid = ins(db, "insert into scribe.formulary_item (org_id, generic_name, form, strengths) values (:o,:g,:f,:s)", o=org, g=gen, f=frm, s=strengths)
        form[(gen, frm)] = fid
        form.setdefault(gen, fid)
        for a in aliases:
            run(db, "insert into scribe.formulary_alias (formulary_item_id, alias) values (:f,:a)", f=fid, a=a)

    # ---------------------------------------------------------- settings + export connection
    conn = ins(db, """insert into core.connection (org_id, facility_id, name, system_kind, method, config, status, last_exchange_at)
                      values (:o,:f,'Clinic software','clinic_software','api',cast(:c as jsonb),'ok',:t)""",
               o=org, f=clinic, t=NOW - timedelta(minutes=40),
               c=json.dumps({"address": "https://[CLINIC SOFTWARE ADDRESS]/api/notes", "printer": "Room 4 printer", "format": "PDF + FHIR"}))
    run(db, """insert into scribe.clinic_setting (org_id, audio_keep_days, consent_wording, export_connection_id, default_template_id)
               values (:o,0,cast(:w as jsonb),:c,:t)""", o=org, w=json.dumps(CONSENT, ensure_ascii=False), c=conn, t=tmpl["general_medicine"])

    pmap = {}
    for mrn, name, dob, sex in EXTRA_PATIENTS:
        pmap[mrn] = ins(db, "insert into core.patient (org_id, mrn, full_name, date_of_birth, sex, phone, preferred_language) values (:o,:m,:n,:d,:s,'[PHONE]','bn')",
                        o=org, m=mrn, n=name, d=dob, s=sex)

    # ---------------------------------------------------------- builder
    def encounter(patient, when, doctor):
        return ins(db, """insert into core.encounter (org_id, patient_id, facility_id, kind, admitted_at, attending_user_id, external_ref)
                          values (:o,:p,:f,'outpatient',:a,:u,:x)""", o=org, p=patient, f=clinic, a=when, u=doctor, x=f"OP-26-{rnd.randint(10000, 99999)}")

    def consult(patient, doctor, started, status, *, segments=(), lines=None, rx=(), tests=(), follow_days=None, signed=None,
                duration=None, summary=None, langs=("bn", "en"), template="general_medicine", device=None):
        enc = encounter(patient, started, doctor)
        consent = ins(db, """insert into core.consent (org_id, patient_id, purpose, given_by, method, language, wording_shown, given_at, recorded_by_user_id)
                             values (:o,:p,'scribe_recording','patient','tap',:l,:w,:t,:u)""",
                      o=org, p=patient, l=langs[0], w=CONSENT[langs[0]], t=started, u=doctor)
        ended = started + timedelta(seconds=duration) if duration and status != "recording" else None
        cid = ins(db, """insert into scribe.consultation (org_id, patient_id, encounter_id, doctor_user_id, facility_id, device_id, consent_id,
                         started_at, ended_at, status, languages, created_at) values (:o,:p,:e,:d,:f,:dev,:c,:s,:en,:st,:l,:s)""",
                  o=org, p=patient, e=enc, d=doctor, f=clinic, dev=device, c=consent, s=started, en=ended, st=status, l=list(langs))
        seg_ids = []
        for i, (spk, lang, sec, text) in enumerate(segments):
            seg_ids.append(ins(db, """insert into scribe.transcript_segment (consultation_id, seq, speaker, language, start_ms, end_ms, text)
                                      values (:c,:s,:sp,:l,:a,:b,:t)""", c=cid, s=i + 1, sp=spk, l=lang, a=sec * 1000, b=sec * 1000 + 6500, t=text))
        if duration and status != "recording":
            run(db, """insert into scribe.recording (consultation_id, audio_uri, duration_s, stored_on, sha256, deleted_at, created_at)
                       values (:c,:u,:d,'server',:h,:gone,:t)""", c=cid, u=f"recordings/scribe/{cid}.opus", d=duration,
                h=f"{rnd.getrandbits(128):032x}", gone=signed[0] if signed else None, t=ended)
        if lines is None:
            return cid, None
        nid = ins(db, """insert into scribe.note (consultation_id, note_template_id, status, signed_by_user_id, signed_at, export_status, exported_at, export_error, created_at)
                         values (:c,:t,:s,:u,:sa,:es,:ea,:ee,:cr)""", c=cid, t=tmpl[template], s="signed" if signed else "draft",
                  u=doctor if signed else None, sa=signed[0] if signed else None, es=signed[1] if signed else "pending",
                  ea=signed[0] + timedelta(minutes=1) if signed and signed[1] == "sent" else None,
                  ee=signed[2] if signed else None, cr=ended or started)
        for sk, items in lines.items():
            for pos, (text, src, origin, edited) in enumerate(items, 1):
                lid = ins(db, "insert into scribe.note_line (note_id, section_key, position, text, origin, edited) values (:n,:s,:p,:t,:o,:e)",
                          n=nid, s=sk, p=pos, t=text, o=origin, e=edited)
                for si in src:
                    if si < len(seg_ids):
                        run(db, "insert into scribe.note_line_source (note_line_id, transcript_segment_id) values (:l,:s)", l=lid, s=seg_ids[si])
        if status != "recording":
            pid = ins(db, """insert into scribe.prescription (consultation_id, note_id, status, follow_up_on, signed_by_user_id, signed_at)
                             values (:c,:n,:s,:f,:u,:sa)""", c=cid, n=nid, s="signed" if signed else "draft",
                      f=(started + timedelta(days=follow_days)).date() if follow_days else None, u=doctor if signed else None,
                      sa=signed[0] if signed else None)
            for pos, (spoken, key, state, freq, dur, si) in enumerate(rx, 1):
                run(db, """insert into scribe.prescription_item (prescription_id, position, medicine_as_spoken, formulary_item_id, match_state, strength,
                           frequency, duration, instructions, source_segment_id) values (:p,:pos,:sp,:f,:m,'[DOSE]',:fr,:d,null,:s)""",
                    p=pid, pos=pos, sp=spoken, f=form.get(key) if key else None, m=state, fr=freq, d=dur,
                    s=seg_ids[si] if si is not None and si < len(seg_ids) else None)
            for name, si in tests:
                run(db, "insert into scribe.investigation_request (prescription_id, test_name, source_segment_id) values (:p,:t,:s)",
                    p=pid, t=name, s=seg_ids[si] if si is not None and si < len(seg_ids) else None)
        if summary:
            for lang, body in summary.items():
                run(db, "insert into scribe.patient_summary (note_id, language, body, sent_at) values (:n,:l,:b,:s)",
                    n=nid, l=lang, b=body, s=signed[0] if signed else None)
        if signed:
            run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, decided_by_user_id, decided_as_role, decided_at)
                       values (:o,'scribe','scribe.note',:n,'signed',:u,'doctor',:t)""", o=org, n=nid, u=doctor, t=signed[0])
        return cid, nid

    M, D = "model", "doctor"
    P = pmap

    # ---------------------------------------------------------- today: Dr. Arindam Bose, Room 4
    encounter(P["MH-SC-001"], at(11, 40), arindam)  # Sharmila Dutta: next in the queue, not started

    # Farhan Ali: recording now (4 min 12 s)
    farhan_segs = [
        ("doctor", "hi", 2, "बताइए, क्या तकलीफ़ है?"),
        ("patient", "hi", 6, "डॉक्टर साहब, दो हफ़्ते से पेट में जलन हो रही है, खाने के बाद ज़्यादा।"),
        ("patient", "hi", 41, "रात को खट्टी डकार आती है। मसालेदार खाना खाता हूँ।"),
        ("doctor", "en", 88, "Any vomiting or black stools?"),
        ("patient", "en", 94, "No, nothing like that."),
        ("doctor", "en", 150, "Abdomen is soft, mild tenderness in the upper middle."),
        ("patient", "bn", 205, "আমি অফিসে অনেক চা খাই, দিনে ছ-সাত কাপ।"),
    ]
    consult(P["MH-SC-002"], arindam, NOW - timedelta(seconds=252), "recording", segments=farhan_segs, langs=("hi", "en", "bn"),
            device=devices["arindam"],
            lines={"complaints": [("Burning in the upper stomach for two weeks, worse after meals", [1], M, False),
                                  ("Sour belching at night", [2], M, False)],
                   "history": [("No vomiting or black stools", [3, 4], M, False), ("Six to seven cups of tea a day", [6], M, False)],
                   "examination": [("Abdomen soft, mild epigastric tenderness", [5], M, False)]})

    # Priya Das: needs your check (medicine not in formulary + unclear Hindi words)
    priya = [
        ("patient", "bn", 14, "চার দিন ধরে জ্বর, সঙ্গে শুকনো কাশি আর গা ব্যথা।"),
        ("patient", "bn", 52, "সুগার বা প্রেশার কিছু নেই। কোনো ওষুধে অ্যালার্জিও নেই।"),
        ("patient", "hi", 66, "[[घर पर]] [[दो दिन]] पैरासिटामोल ली थी।"),
        ("doctor", "en", 160, "Temperature is 100. Chest is clear, throat is congested."),
        ("doctor", "en", 200, "This looks like a viral fever. ডেঙ্গুটা একবার দেখে নিতে হবে।"),
        ("doctor", "en", 220, "Paracetamol [DOSE], [DOSE], for five days."),
        ("doctor", "en", 238, "Cetirizine [DOSE] at night, five days."),
        ("doctor", "en", 252, "Ambroxil syrup [DOSE], three times a day, five days."),
        ("doctor", "en", 281, "CBC and dengue NS1 today."),
        ("doctor", "bn", 302, "পাঁচ দিন পরে আবার দেখিয়ে যাবেন।"),
    ]
    consult(P["MH-SC-003"], arindam, at(10, 40), "needs_check", segments=priya, duration=408, follow_days=5, device=devices["arindam"],
            lines={"complaints": [("Fever for four days", [0], M, False), ("Dry cough and body ache", [0], M, False)],
                   "history": [("No diabetes or high blood pressure", [1], M, False), ("No known medicine allergy", [1], M, False),
                               ("Took paracetamol at home for two days", [2], M, False)],
                   "examination": [("Temperature 100 °F", [3], M, False), ("Chest clear, throat congested", [3], M, False)],
                   "assessment": [("Viral fever, likely", [4], M, False), ("Dengue to be ruled out", [4], M, False)],
                   "plan": [("Three medicines, listed in the prescription", [5, 6, 7], M, False),
                            ("Blood count and dengue NS1 test today", [8], M, False), ("Review after five days", [9], M, False)]},
            rx=[("Paracetamol", ("Paracetamol", "tablet"), "matched", "[DOSE]", "5 days", 5),
                ("Cetirizine", ("Cetirizine", "tablet"), "matched", "at night", "5 days", 6),
                ("Ambroxil syrup", None, "unmatched", "three times a day", "5 days", 7)],
            tests=[("Complete blood count", 8), ("Dengue NS1 antigen", 8)],
            summary={"bn": "আপনার সম্ভবত ভাইরাল জ্বর। আজ রক্ত পরীক্ষা (CBC ও ডেঙ্গু NS1) করান। ওষুধ লেখা মতো পাঁচ দিন খান, প্রচুর জল খান। পাঁচ দিন পরে আবার দেখাবেন। জ্বর খুব বাড়লে বা রক্তপাত হলে সঙ্গে সঙ্গে [PHONE]-এ ফোন করুন।",
                     "en": "You most likely have a viral fever. Get the blood tests (CBC and dengue NS1) done today. Take the medicines as written for five days and drink plenty of water. Come back after five days. If the fever gets very high or you notice bleeding, call [PHONE] at once."})

    # Subhash Ghosh: needs your check (follow-up not heard clearly; interaction warnings)
    subhash = [
        ("patient", "bn", 10, "প্রেশারের ওষুধ নিয়মিত খাচ্ছি, কিন্তু মাঝে মাঝে মাথা ঘোরে।"),
        ("patient", "bn", 48, "হাঁটুতে ব্যথার জন্য দোকান থেকে ব্রুফেন কিনে খাচ্ছি।"),
        ("doctor", "en", 120, "BP is 150 over 94. Pulse 78, regular."),
        ("doctor", "en", 170, "Blood pressure not controlled. Continue Telma [DOSE] once daily."),
        ("doctor", "en", 190, "Continue Ecosprin and Clopilet as before, after food."),
        ("doctor", "en", 214, "Brufen [DOSE] twice a day for the knee, five days."),
        ("doctor", "en", 240, "Lipid profile and kidney function test."),
        ("doctor", "bn", 290, "[[দুই সপ্তাহ]] পরে আবার আসবেন।"),
    ]
    consult(P["MH-SC-004"], arindam, at(10, 15), "needs_check", segments=subhash, duration=545, follow_days=None, device=devices["arindam"],
            lines={"complaints": [("Occasional dizziness", [0], M, False), ("Knee pain, buying ibuprofen over the counter", [1], M, False)],
                   "history": [("On blood pressure medicines, taken regularly", [0], M, False)],
                   "examination": [("BP 150/94 mmHg, pulse 78 regular", [2], M, False)],
                   "assessment": [("Hypertension, not controlled", [3], M, False)],
                   "plan": [("Continue telmisartan, aspirin and clopidogrel", [3, 4], M, False), ("Ibuprofen for knee pain, five days", [5], M, False),
                            ("Lipid profile and kidney function", [6], M, False), ("Review in two weeks", [7], M, False)]},
            rx=[("Telma", "Telmisartan", "matched", "once daily", "continue", 3),
                ("Ecosprin", "Aspirin", "matched", "once daily, after food", "continue", 4),
                ("Clopilet", "Clopidogrel", "matched", "once daily, after food", "continue", 4),
                ("Brufen", "Ibuprofen", "matched", "twice a day", "5 days", 5)],
            tests=[("Lipid profile", 6), ("Kidney function test", 6)],
            summary={"bn": "আপনার রক্তচাপ এখনও বেশি। ওষুধ নিয়মিত খান। হাঁটুর ব্যথার ওষুধ পাঁচ দিনের বেশি খাবেন না। রক্ত পরীক্ষা করিয়ে আবার দেখাবেন।",
                     "en": "Your blood pressure is still high. Take the medicines every day. Do not take the knee pain medicine for more than five days. Get the blood tests done and come back."})

    # Mitali Roy: draft ready, nothing marked
    roy = [
        ("patient", "bn", 12, "দুই সপ্তাহ ধরে মাথা ব্যথা, বিকেলের দিকে বাড়ে।"),
        ("patient", "bn", 40, "স্ক্রিনে অনেকক্ষণ কাজ করি। চোখে চাপ লাগে।"),
        ("doctor", "en", 120, "BP 118 over 76. Neurological exam normal."),
        ("doctor", "en", 160, "Tension type headache, likely. Eye check advised."),
        ("doctor", "en", 190, "Paracetamol [DOSE] when needed, not more than [LIMIT] a day."),
        ("doctor", "bn", 230, "দুই সপ্তাহ পরে আবার আসবেন।"),
    ]
    consult(P["MH-SC-005"], arindam, at(9, 50), "draft_ready", segments=roy, duration=331, follow_days=14, device=devices["arindam"],
            lines={"complaints": [("Headache for two weeks, worse in the afternoon", [0], M, False)],
                   "history": [("Long hours at a screen, eye strain", [1], M, False)],
                   "examination": [("BP 118/76 mmHg, neurological exam normal", [2], M, False)],
                   "assessment": [("Tension-type headache, likely", [3], M, False)],
                   "plan": [("Paracetamol when needed", [4], M, False), ("Eye check", [3], M, False), ("Review in two weeks", [5], M, False)]},
            rx=[("Paracetamol", ("Paracetamol", "tablet"), "matched", "when needed", "2 weeks", 4)], tests=[("Eye check (refraction)", 3)],
            summary={"bn": "আপনার মাথাব্যথা সম্ভবত টেনশন থেকে। স্ক্রিনে কাজের মাঝে বিরতি নিন, চোখ পরীক্ষা করান। দরকার হলে প্যারাসিটামল খাবেন। দুই সপ্তাহ পরে দেখাবেন।",
                     "en": "Your headache is most likely a tension-type headache. Take breaks from the screen and get your eyes checked. Take paracetamol when needed. Come back in two weeks."})

    def short(patient, start, signed_at, export, err, complaint, langs=("bn", "en")):
        segs = [("patient", "bn", 10, complaint[1]), ("doctor", "en", 90, complaint[2]), ("doctor", "en", 150, complaint[3])]
        return consult(patient, arindam, start, "signed", segments=segs, duration=600, follow_days=14, langs=langs,
                       signed=(signed_at, export, err), device=devices["arindam"],
                       lines={"complaints": [(complaint[0], [0], M, False)], "examination": [(complaint[2], [1], M, True)],
                              "assessment": [(complaint[4], [2], M, False)], "plan": [(complaint[5], [2], M, False)]},
                       rx=[(complaint[6], complaint[6], "matched", "[DOSE]", "14 days", 2)],
                       summary={"bn": "আপনার নোটে সই হয়েছে। ওষুধ লেখা মতো খান এবং দুই সপ্তাহ পরে দেখাবেন।",
                                "en": "Your note is signed. Take the medicines as written and come back in two weeks."})

    short(P["MH-SC-006"], at(9, 30), at(9, 44), "sent", None,
          ("Sugar readings higher this month", "এই মাসে সুগার একটু বেশি আসছে।", "Fasting sugar from the meter is high.", "Continue Glycomet, add diet advice.",
           "Type 2 diabetes, control fair", "Continue metformin; HbA1c in three months", "Metformin"))
    short(P["MH-SC-007"], at(9, 10), at(9, 22), "sent", None,
          ("Right knee pain on climbing stairs", "সিঁড়ি দিয়ে উঠতে ডান হাঁটুতে ব্যথা।", "Crepitus in the right knee, no swelling.", "Volini gel locally.",
           "Early osteoarthritis of the knee", "Diclofenac gel; physiotherapy referral", "Diclofenac"))
    _, deb = short(P["MH-SC-008"], at(8, 50), at(9, 2), "failed", "Clinic software did not answer (timeout after 30 s)",
                   ("Cough for three weeks", "তিন সপ্তাহ ধরে কাশি।", "Chest has a few crackles on the right.", "Chest X-ray and sputum test.",
                    "Persistent cough, cause to be found", "Chest X-ray; sputum test; review with reports", "Montelukast"))
    for k, mins in enumerate([3, 18, 48]):
        run(db, """insert into core.audit_log (org_id, occurred_at, user_id, module, action, subject_table, subject_id, after)
                   values (:o,:t,:u,'scribe','note.export_attempt','scribe.note',:n,cast(:a as jsonb))""",
            o=org, t=at(9, 2) + timedelta(minutes=mins), u=arindam, n=deb,
            a=json.dumps({"attempt": k + 1, "result": "failed", "error": "Clinic software did not answer (timeout after 30 s)"}))

    # Tasks in the suite queue
    for cid_title, prio, sub in [("Check the note for Priya Das", "high", "MH-SC-003"), ("Check the note for Subhash Ghosh", "high", "MH-SC-004"),
                                 ("Read and sign: Mitali Roy", "normal", "MH-SC-005")]:
        nid = scalar(db, """select n.id from scribe.note n join scribe.consultation c on c.id = n.consultation_id
                            where c.patient_id = :p order by c.started_at desc limit 1""", p=P[sub])
        run(db, """insert into core.task (org_id, module, kind, title, priority, patient_id, subject_table, subject_id, assigned_to_user_id, due_at, created_at)
                   values (:o,'scribe','note_check',:t,:pr,:p,'scribe.note',:n,:u,:d,:c)""",
            o=org, t=cid_title, pr=prio, p=P[sub], n=nid, u=arindam, d=NOW + timedelta(hours=4), c=NOW - timedelta(minutes=30))
    run(db, """insert into core.task (org_id, module, kind, title, priority, patient_id, subject_table, subject_id, assigned_to_user_id, due_at)
               values (:o,'scribe','export_failed','Signed note for Debashis Pal could not be sent','high',:p,'scribe.note',:n,:u,:d)""",
        o=org, p=P["MH-SC-008"], n=deb, u=ctx["users"]["piyali"], d=NOW + timedelta(hours=2))

    # ---------------------------------------------------------- eight weeks of signed notes (quality page)
    pool = list(P.values()) + ctx["patients"]
    base = {"complaints": .92, "history": .88, "examination": .90, "assessment": .84, "plan": .86}
    doc_keys = ["arindam", "sohini", "arindam"]
    unmatched_names = ["Montair LC", "Pan-D", "Dolo 650"]
    ctr = {}
    TEXT = {
        "complaints": ["Fever for three days", "Cough with phlegm for a week", "Burning in the stomach after meals", "Headache in the evenings",
                       "Knee pain on climbing stairs", "Tiredness and poor sleep", "Sore throat and runny nose", "Back pain after lifting"],
        "history": ["Known diabetic, on tablets", "Blood pressure on treatment for five years", "No allergies known", "Smokes five a day",
                    "Similar episode last winter", "Works long hours at a desk", "No recent travel", "Mother has diabetes"],
        "examination": ["BP 132/84 mmHg, pulse 80 regular", "Throat red, no pus", "Chest clear on both sides", "Mild tenderness in the upper abdomen",
                        "Knee: no swelling, painful bending", "Temperature 38.2 °C", "Weight 72 kg", "No pallor, no swelling of feet"],
        "assessment": ["Viral fever, likely", "Acid reflux", "Blood pressure controlled", "Sugar control fair", "Early knee arthritis",
                       "Upper respiratory infection", "Tension-type headache", "Muscle strain of lower back"],
        "plan": ["Paracetamol when needed", "Plenty of fluids and rest", "Repeat sugar test in three months", "Knee exercises taught",
                 "Avoid spicy food at night", "Review if fever lasts beyond three days", "Continue the same medicines", "Blood count if not better"],
    }

    def edited(key: str, corrected: float) -> bool:
        """Low-discrepancy pick, so weekly percentages move smoothly."""
        ctr[key] = ctr.get(key, 0) + 1
        return (ctr[key] * 0.6180339887) % 1 < corrected

    for w in range(8, 0, -1):
        for n in range(10):
            dk = doc_keys[n % len(doc_keys)]
            start = at(9 + n % 6, 10 * (n % 5), -(w * 7) + 2 + (n % 3))
            lines = {}
            for sk, p in base.items():
                p_w = p - (w - 1) * 0.019
                lines[sk] = [(TEXT[sk][(w * 3 + n * 5 + i * 3) % 8], [], M, edited(sk, 1 - p_w)) for i in range(3)]
                if n % 9 == 0:
                    lines[sk].append(("Added by the doctor", [], D, False))
            rx = []
            for i in range(2):
                gen = ["Paracetamol", "Pantoprazole", "Amlodipine", "Metformin", "Cetirizine", "Azithromycin"][(w + n + i) % 6]
                state = "chosen_by_doctor" if edited("meds", .40 - (8 - w) * 0.02) else "matched"
                rx.append((gen if state == "matched" else unmatched_names[(n + i) % 3], gen, state, "[DOSE]", "5 days", None))
            consult(pool[(w * 9 + n) % len(pool)], docs[dk], start, "signed", duration=240 + (n * 53) % 480, lines=lines, rx=rx,
                    follow_days=[5, 7, 14][n % 3], signed=(start + timedelta(minutes=8 + (n * 7) % 40), "sent", None),
                    template=["general_medicine", "general_medicine", "diabetes", "orthopaedics"][n % 4])
    # drafts left unsigned for more than a day (quality page)
    for k in range(3):
        consult(pool[k + 2], docs["sohini"], at(15, 0, -2 - k), "draft_ready", duration=300,
                lines={"complaints": [("Follow-up visit", [], M, False)], "plan": [("Continue the same medicines", [], M, False)]},
                rx=[("Amlodipine", "Amlodipine", "matched", "[DOSE]", "30 days", None)], follow_days=30)
    # spoken names still waiting for a formulary decision (unmatched in recent drafts)
    for name, w in [("Montair LC", 1), ("Pan-D", 2)]:
        start = at(11, 0, -w * 3)
        consult(pool[w], arindam, start, "signed", duration=300, lines={"complaints": [("Cough at night for ten days", [], M, False)], "plan": [("Medicines as listed", [], M, False)]},
                rx=[(name, None, "unmatched", "[DOSE]", "5 days", None)], signed=(start + timedelta(minutes=12), "sent", None))
    for k in range(21):
        run(db, """insert into core.audit_log (org_id, occurred_at, user_id, module, action, subject_table, after)
                   values (:o,:t,:u,'scribe','consent.declined','core.patient',cast(:a as jsonb))""",
            o=org, t=NOW - timedelta(days=rnd.randint(0, 27), hours=rnd.randint(0, 8)), u=arindam, a=json.dumps({"language": "bn"}))
