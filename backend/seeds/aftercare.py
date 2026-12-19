"""Aftercare sample data: protocols, signed scripts in en/bn/hi, enrolments, today's calls with every state,
red flags (open and closed), unclear replies, follow-up visits, 30 days of history and calling settings.

Sample data only (Meghna Hospital, Kolkata). Official values stay placeholders like [PHONE].
"""
import json
import random
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.db import q1, run, scalar

IST = ZoneInfo("Asia/Kolkata")
NOW = datetime.now(timezone.utc)
TODAY0 = datetime.now(IST).replace(hour=0, minute=0, second=0, microsecond=0)


def at(h: int, m: int = 0, days: int = 0) -> datetime:
    """A time of day in Kolkata, `days` from today."""
    return TODAY0 + timedelta(days=days, hours=h, minutes=m)


def ins(db, sql: str, **p):
    return scalar(db, sql + " returning id", **p)


# ------------------------------------------------------------------ question bank
YES = ("yes", "Yes", "হ্যাঁ", "हाँ")
NO = ("no", "No", "না", "नहीं")
NOT_SURE = ("not_sure", "Not sure", "নিশ্চিত নই", "पक्का नहीं")

# key -> (kind, en, bn, hi, answers[(key, en, bn, hi, red, action)])
Q = {
    "fever": ("yes_no", "Have you had fever since yesterday?", "গতকাল থেকে কি জ্বর হয়েছে?", "क्या कल से बुखार है?",
              [(*YES, True, "raise_task"), (*NO, False, "continue")]),
    "breath": ("yes_no", "Are you short of breath when resting or lying down?", "বিশ্রামে বা শুয়ে থাকলে কি শ্বাসকষ্ট হচ্ছে?",
               "क्या आराम करते या लेटते समय सांस फूलती है?", [(*YES, True, "raise_task"), (*NO, False, "continue")]),
    "wound": ("yes_no", "Is the wound red, swollen or leaking?", "সেলাইয়ের জায়গা কি লাল, ফোলা বা রস বেরোচ্ছে?",
              "क्या घाव लाल, सूजा हुआ है या उससे रिसाव हो रहा है?", [(*YES, True, "raise_task"), (*NO, False, "continue")]),
    "calf": ("yes_no", "Is there pain or swelling in the calf of either leg?", "কোনো পায়ের ডিমে কি ব্যথা বা ফোলা আছে?",
             "क्या किसी पैर की पिंडली में दर्द या सूजन है?", [(*YES, True, "raise_task"), (*NO, False, "continue")]),
    "walk": ("choice", "Can you walk inside the house with your walker?", "ওয়াকার নিয়ে কি ঘরের মধ্যে হাঁটতে পারছেন?",
             "क्या आप वॉकर से घर में चल पा रहे हैं?",
             [(*YES, False, "continue"), ("with_help", "With help", "সাহায্য নিয়ে", "मदद से", False, "continue"),
              (*NO, False, "raise_task")]),
    "meds": ("choice", "Are you taking your medicines as written on the discharge paper?", "ছুটির কাগজে লেখা মতো কি ওষুধ খাচ্ছেন?",
             "क्या आप छुट्टी के कागज़ के अनुसार दवाइयाँ ले रहे हैं?",
             [("yes_all", "Yes, all", "হ্যাঁ, সব", "हाँ, सब", False, "continue"), ("some", "Some", "কিছু", "कुछ", False, "raise_task"),
              ("none", "None", "একটাও না", "एक भी नहीं", True, "raise_task")]),
    "visit": ("choice", "Will you come for your visit on the date we gave you?", "যে তারিখ দেওয়া হয়েছে, সেদিন কি দেখাতে আসবেন?",
              "क्या आप दी गई तारीख पर दिखाने आएँगे?",
              [(*YES, False, "continue"), (*NO, False, "raise_task"),
               ("another_date", "Another date", "অন্য তারিখ", "दूसरी तारीख", False, "raise_task")]),
    "weight": ("yes_no", "Has your weight gone up by more than [LIMIT] since you went home?", "বাড়ি যাওয়ার পর কি ওজন [LIMIT]-এর বেশি বেড়েছে?",
               "क्या घर जाने के बाद वज़न [LIMIT] से ज़्यादा बढ़ा है?", [(*YES, True, "raise_task"), (*NO, False, "continue")]),
    "bleeding": ("yes_no", "Is there heavy bleeding or a bad-smelling discharge?", "কি বেশি রক্তপাত বা দুর্গন্ধযুক্ত স্রাব হচ্ছে?",
                 "क्या ज़्यादा खून बह रहा है या बदबूदार स्राव है?", [(*YES, True, "raise_task"), (*NO, False, "continue")]),
    "pain": ("yes_no", "Is the pain getting worse each day?", "ব্যথা কি দিন দিন বাড়ছে?", "क्या दर्द हर दिन बढ़ रहा है?",
             [(*YES, True, "raise_task"), (*NO, False, "continue")]),
    "cough": ("yes_no", "Is the cough or breathing getting worse?", "কাশি বা শ্বাস কি আরও খারাপ হচ্ছে?", "क्या खांसी या सांस और बिगड़ रही है?",
              [(*YES, True, "raise_task"), (*NO, False, "continue")]),
    "feeding": ("yes_no", "Is feeding the baby going well?", "বাচ্চাকে খাওয়ানো কি ঠিকমতো হচ্ছে?", "क्या बच्चे को दूध पिलाना ठीक चल रहा है?",
                [(*YES, False, "continue"), (*NO, False, "raise_task")]),
}

# What an ordinary "all is well" reply sounds like: key -> (answer_key, Bengali, English)
NORMAL = {
    "fever": ("no", "না, জ্বর নেই।", "No, no fever."),
    "breath": ("no", "না, শ্বাস ঠিক আছে।", "No, breathing is fine."),
    "wound": ("no", "না, ঠিক আছে।", "No, it is fine."),
    "calf": ("no", "না, ব্যথা নেই।", "No pain."),
    "walk": ("yes", "হ্যাঁ, হাঁটতে পারছি।", "Yes, I can walk."),
    "meds": ("yes_all", "হ্যাঁ, সব খাচ্ছি।", "Yes, I am taking all of them."),
    "visit": ("yes", "হ্যাঁ, যাব।", "Yes, I will come."),
    "weight": ("no", "না, ওজন একই আছে।", "No, the weight is the same."),
    "bleeding": ("no", "না, সেরকম কিছু নেই।", "No, nothing like that."),
    "pain": ("no", "না, ব্যথা কমছে।", "No, the pain is less."),
    "cough": ("no", "না, কাশি কমেছে।", "No, the cough is better."),
    "feeding": ("yes", "হ্যাঁ, ভালো খাচ্ছে।", "Yes, the baby is feeding well."),
}

# condition key, name, department, script versions [(version_no, status, question keys, changed keys, signed days ago)]
PROTOCOLS = [
    ("heart_bypass", "Heart bypass surgery", [(2, "retired", ["fever", "breath", "wound", "meds"], 60),
                                               (3, "approved", ["fever", "breath", "wound", "meds", "visit"], 17)]),
    ("knee_replacement", "Knee replacement", [(3, "approved", ["fever", "wound", "walk", "meds", "visit"], 40),
                                               (4, "in_review", ["fever", "wound+", "calf", "walk", "meds", "visit"], None)]),
    ("hip_fracture", "Hip fracture surgery", [(1, "approved", ["fever", "wound", "walk", "meds", "visit"], 70),
                                               (2, "draft", ["fever", "wound", "calf", "walk", "pain", "meds", "visit"], None)]),
    ("heart_failure", "Heart failure", [(2, "approved", ["fever", "breath", "weight", "meds", "visit"], 29)]),
    ("caesarean", "Caesarean delivery", [(2, "approved", ["fever", "bleeding", "wound", "feeding", "visit"], 38)]),
    ("gallbladder", "Gallbladder surgery", [(1, "approved", ["fever", "pain", "wound", "meds", "visit"], 46)]),
    ("pneumonia", "Pneumonia", [(1, "approved", ["fever", "cough", "breath", "meds", "visit"], 46)]),
    ("general", "Any other discharge", [(5, "approved", ["fever", "pain", "meds", "visit"], 12)]),
]

EXTRA_PATIENTS = [  # mrn, name, dob, sex, phone
    ("MH-AC-001", "Rahim Sheikh", date(1962, 2, 3), "male", "9100000101"),
    ("MH-AC-002", "Shefali Mondal", date(1969, 6, 12), "female", "9100000102"),
    ("MH-AC-003", "Tapan Ghosh", date(1955, 1, 20), "male", "9100000103"),
    ("MH-AC-004", "Sunita Sharma", date(1977, 9, 8), "female", "9100000104"),
    ("MH-AC-005", "Bikash Das", date(1981, 4, 18), "male", "9100000105"),
    ("MH-AC-006", "Malati Sarkar", date(1958, 11, 2), "female", "9100000106"),
    ("MH-AC-007", "Priyanka Saha", date(1997, 3, 25), "female", "9100000107"),
]
CONTACTS = {"MH-AC-001": ("Salma Sheikh", "daughter"), "MH-AC-002": ("Arjun Mondal", "son"),
            "MH-AC-003": ("Kalpana Ghosh", "wife"), "MH-AC-006": ("Ratan Sarkar", "husband")}


def seed(db, ctx: dict) -> None:
    org = ctx["org"]
    users = ctx["users"]
    coord, head, doctor, nurse = users["coordinator"], users["nursing_head"], users["arindam"], users["nurse"]
    rnd = random.Random(7)

    # ---------------------------------------------------------- protocols and scripts
    protocols, versions, questions, answers = {}, {}, {}, {}
    for ckey, cname, vers in PROTOCOLS:
        pid = ins(db, "insert into aftercare.protocol (org_id, condition_key, name, call_days, status) values (:o,:k,:n,'{1,3,7}','approved')",
                  o=org, k=ckey, n=cname)
        protocols[ckey] = pid
        sid = ins(db, "insert into aftercare.script (org_id, protocol_id, name) values (:o,:p,:n)", o=org, p=pid, n=f"{cname} calls")
        for vno, vstatus, keys, signed_ago in vers:
            created = NOW - timedelta(days=(signed_ago or 2) + 3)
            vid = ins(db, """insert into aftercare.script_version (script_id, version_no, status, signed_off_by_user_id, signed_off_at, created_at)
                             values (:s,:v,:st,:u,:t,:c)""", s=sid, v=vno, st=vstatus,
                      u=head if signed_ago else None, t=NOW - timedelta(days=signed_ago) if signed_ago else None, c=created)
            versions[(ckey, vno)] = vid
            for pos, raw in enumerate(keys, 1):
                key = raw.rstrip("+")
                kind, en, bn, hi, ans = Q[key]
                qid = ins(db, """insert into aftercare.script_question (script_version_id, position, key, kind, text_en, text_bn, text_hi,
                                 audio_uri_bn, audio_uri_hi, audio_uri_en) values (:v,:p,:k,:kind,:en,:bn,:hi,:abn,:ahi,:aen)""",
                          v=vid, p=pos, k=key, kind=kind, en=en, bn=bn, hi=hi if not (ckey == "knee_replacement" and vno == 4 and key == "calf") else None,
                          abn=f"audio/scripts/{ckey}/{key}.bn.ogg", ahi=f"audio/scripts/{ckey}/{key}.hi.ogg", aen=f"audio/scripts/{ckey}/{key}.en.ogg")
                questions[(ckey, vno, key)] = qid
                opts = list(ans) + ([(*NOT_SURE, False, "raise_task")] if raw.endswith("+") else [])
                for akey, aen, abn, ahi, red, action in opts:
                    answers[(ckey, vno, key, akey)] = ins(db, """insert into aftercare.allowed_answer (script_question_id, key, label_en, label_bn, label_hi,
                        is_red_flag, then_action) values (:q,:k,:en,:bn,:hi,:r,:a)""", q=qid, k=akey, en=aen, bn=abn, hi=ahi, r=red, a=action)
    current = {ck: max(v for v, st, *_ in vers if st == "approved") for ck, _, vers in PROTOCOLS}
    qkeys = {ck: [k.rstrip("+") for v, st, ks, _ in vers if v == current[ck] for k in ks] for ck, _, vers in PROTOCOLS}

    # ---------------------------------------------------------- settings + telephony line (not connected)
    tel = ins(db, """insert into core.connection (org_id, facility_id, name, system_kind, method, config, status, last_error)
                     values (:o,:f,'Hospital telephone line','telephony','sip',cast(:c as jsonb),'off',:e)""",
              o=org, f=ctx["facility"], c=json.dumps({"host": "[SIP HOST]", "trunk": "[TRUNK]"}),
              e="The SIP trunk did not answer. Check the line is plugged in and the trunk details match the provider's sheet.")
    wording = {
        "en": "This call from Meghna Hospital is recorded so a nurse can check your answers. May we go on?",
        "bn": "মেঘনা হাসপাতাল থেকে এই কলটি রেকর্ড করা হচ্ছে, যাতে একজন নার্স আপনার উত্তর দেখতে পারেন। আমরা কি এগোতে পারি?",
        "hi": "मेघना अस्पताल की यह कॉल रिकॉर्ड की जा रही है ताकि नर्स आपके उत्तर देख सकें। क्या हम आगे बढ़ें?",
        "signed_off_by": "Sr. Anjali Sen", "signed_off_at": (NOW - timedelta(days=21)).isoformat(),
    }
    hours = {"days": ["mon", "tue", "wed", "thu", "fri", "sat"], "start": "09:00", "end": "19:00", "retry_wait_min": 60,
             "after_last_try": "whatsapp", "emergency_number": "[PHONE]"}
    run(db, """insert into aftercare.calling_setting (org_id, calling_hours, max_retries, whatsapp_fallback, caller_number, consent_wording,
               telephony_connection_id) values (:o, cast(:h as jsonb), 2, true, '[PHONE]', cast(:w as jsonb), :t)""",
        o=org, h=json.dumps(hours), w=json.dumps(wording, ensure_ascii=False), t=tel)
    for days, who, change in [(21, head, {"consent_wording": "Bengali wording signed off"}), (9, coord, {"max_retries": "3 → 2"}),
                              (3, coord, {"calling_hours": "08:00 → 09:00 start"})]:
        run(db, """insert into core.audit_log (org_id, occurred_at, user_id, module, action, subject_table, after)
                   values (:o,:t,:u,'aftercare','settings.update','aftercare.calling_setting',cast(:a as jsonb))""",
            o=org, t=NOW - timedelta(days=days), u=who, a=json.dumps(change, ensure_ascii=False))

    # ---------------------------------------------------------- patients
    pmap = {}
    for mrn, name, dob, sex, phone in EXTRA_PATIENTS:
        pid = ins(db, """insert into core.patient (org_id, mrn, full_name, date_of_birth, sex, phone, preferred_language)
                         values (:o,:m,:n,:d,:s,:p,:l)""", o=org, m=mrn, n=name, d=dob, s=sex, p=phone,
                  l="hi" if mrn == "MH-AC-004" else "bn")
        pmap[mrn] = pid
        if mrn in CONTACTS:
            run(db, "insert into core.patient_contact (patient_id, full_name, relation, phone, is_primary) values (:p,:n,:r,'[PHONE]',true)",
                p=pid, n=CONTACTS[mrn][0], r=CONTACTS[mrn][1])
    P = ctx["patients"]

    # ---------------------------------------------------------- helpers
    def enrol(patient, ckey, lang, discharged_days, status="active", version=None, phone="[PHONE]"):
        enc = ins(db, """insert into core.encounter (org_id, patient_id, facility_id, ward_id, kind, bed, admitted_at, discharged_at, attending_user_id, external_ref)
                         values (:o,:p,:f,:w,'inpatient',:b,:a,:d,:u,:x)""", o=org, p=patient, f=ctx["facility"],
                  w=list(ctx["wards"].values())[rnd.randrange(len(ctx["wards"]))], b=str(rnd.randint(1, 30)),
                  a=NOW - timedelta(days=discharged_days + 6), d=NOW - timedelta(days=discharged_days), u=doctor, x=f"IP-26-{rnd.randint(5000, 9999)}")
        consent = ins(db, """insert into core.consent (org_id, patient_id, purpose, given_by, method, language, wording_shown, given_at, recorded_by_user_id)
                             values (:o,:p,'aftercare_calls','patient','spoken',:l,:w,:t,:u)""",
                      o=org, p=patient, l=lang, w=wording.get(lang, wording["en"]), t=NOW - timedelta(days=discharged_days, hours=2), u=nurse)
        eid = ins(db, """insert into aftercare.enrolment (org_id, patient_id, encounter_id, protocol_id, script_version_id, consent_id, language, phone,
                         enrolled_by_user_id, enrolled_at, status) values (:o,:p,:e,:pr,:sv,:c,:l,:ph,:u,:t,:s)""",
                  o=org, p=patient, e=enc, pr=protocols[ckey], sv=versions[(ckey, version or current[ckey])], c=consent, l=lang, ph=phone,
                  u=nurse, t=NOW - timedelta(days=discharged_days, hours=2), s=status)
        return eid, enc

    def call(eid, ckey, day, due, status, attempts=(), replies=None, channel="call", version=None):
        """attempts: list of (start, result, duration_s). replies: {qkey: (answer_key|None, bn, en, unclear)}"""
        ver = version or current[ckey]
        cid = ins(db, """insert into aftercare.scheduled_call (enrolment_id, day_offset, due_at, channel, status, attempts, last_attempt_at)
                         values (:e,:d,:due,:ch,:s,:n,:la)""", e=eid, d=day, due=due, ch=channel, s=status, n=len(attempts),
                  la=attempts[-1][0] if attempts else None)
        att_id = None
        for start, result, dur in attempts:
            att_id = ins(db, """insert into aftercare.call_attempt (scheduled_call_id, started_at, ended_at, result, recording_uri, duration_s)
                                values (:c,:s,:e,:r,:u,:d)""", c=cid, s=start, e=start + timedelta(seconds=dur) if result else None, r=result,
                         u=f"recordings/aftercare/{cid}.ogg" if result == "answered" else None, d=dur if result else None)
        ans_ids = {}
        if replies is not None:
            t = 21
            keys = qkeys[ckey] if replies.get("__all__") else [k for k in qkeys[ckey] if k in replies]
            for key in keys:
                akey, bn, en, unclear = replies.get(key) or (*NORMAL[key][:1], *NORMAL[key][1:], False)
                aid = answers.get((ckey, ver, key, akey)) if akey else None
                red = bool(aid and Q[key][4] and any(a[0] == akey and a[4] for a in Q[key][4]))
                ans_ids[key] = ins(db, """insert into aftercare.answer (call_attempt_id, scheduled_call_id, script_question_id, transcript, matched_answer_id,
                                          match_confidence, is_unclear, is_red_flag, answered_at) values (:a,:c,:q,:t,:m,:mc,:u,:r,:at)""",
                                   a=att_id if channel == "call" else None, c=cid, q=questions[(ckey, ver, key)], t=f"{bn} || {en}", m=aid,
                                   mc=0.41 if unclear else round(0.86 + rnd.random() * 0.13, 3), u=unclear, r=red,
                                   at=(attempts[-1][0] if attempts else due) + timedelta(seconds=t))
                t += rnd.randint(17, 26)
        return cid, ans_ids

    def task(kind, title, detail, priority, patient, enc, cid, created, status="open", closed=None):
        return ins(db, """insert into core.task (org_id, module, kind, title, detail, priority, status, patient_id, encounter_id, subject_table, subject_id,
                          assigned_to_user_id, assigned_role_id, due_at, closed_at, closed_by_user_id, outcome, created_at)
                          values (:o,'aftercare',:k,:t,:d,:p,:s,:pt,:e,'aftercare.scheduled_call',:c,:u,:r,:due,:ca,:cb,:oc,:cr)""",
                   o=org, k=kind, t=title, d=detail, p=priority, s=status, pt=patient, e=enc, c=cid, u=coord, r=ctx["roles"]["care_coordinator"],
                   due=created + timedelta(hours=1 if kind == "red_flag" else 4), ca=closed[0] if closed else None,
                   cb=closed[1] if closed else None, oc=closed[2] if closed else None, cr=created)

    def flag(answer_id, eid, task_id, raised, closed=None):
        return ins(db, """insert into aftercare.red_flag (org_id, answer_id, enrolment_id, task_id, raised_at, called_back_at, outcome, outcome_note,
                          closed_by_user_id, closed_at) values (:o,:a,:e,:t,:r,:cb,:oc,:n,:u,:ca)""",
                   o=org, a=answer_id, e=eid, t=task_id, r=raised, cb=closed[0] if closed else None, oc=closed[1] if closed else None,
                   n=closed[2] if closed else None, u=coord if closed else None, ca=closed[0] + timedelta(minutes=6) if closed else None)

    def visit(eid, days, status, note, confirmed=None):
        run(db, "insert into aftercare.follow_up_appointment (enrolment_id, due_on, status, confirmed_at, note) values (:e,:d,:s,:c,:n)",
            e=eid, d=(TODAY0 + timedelta(days=days)).date(), s=status, c=confirmed, n=note)

    ALL = {"__all__": True}
    ans = lambda ak, bn, en, unclear=False: (ak, bn, en, unclear)  # noqa: E731

    # ---------------------------------------------------------- today's queue (from the design pack)
    # 1 Rahim Sheikh: day 3 red flag, breathless lying down
    e, enc = enrol(pmap["MH-AC-001"], "heart_bypass", "bn", 4)
    call(e, "heart_bypass", 1, at(10, 5, -3), "reached", [(at(10, 6, -3), "answered", 142)], ALL)
    c, a = call(e, "heart_bypass", 3, at(10, 10), "reached", [(at(10, 12), "answered", 156)],
                {"__all__": True, "breath": ans("yes", "হ্যাঁ, রাতে শুলে শ্বাস নিতে কষ্ট হচ্ছে।", "Yes, at night when I lie down it is hard to breathe.")})
    t = task("red_flag", "Breathless when lying down", "Day 3 call, heart bypass surgery", "urgent", pmap["MH-AC-001"], enc, c, NOW - timedelta(minutes=25))
    flag(a["breath"], e, t, NOW - timedelta(minutes=25))
    call(e, "heart_bypass", 7, at(10, 0, 4), "scheduled")
    visit(e, 5, "confirmed", "Booked at discharge · Appointment list", NOW - timedelta(days=4))

    # 2 Shefali Mondal: day 7 red flag wound; day 3 red flag already closed
    e, enc = enrol(pmap["MH-AC-002"], "knee_replacement", "bn", 7)
    call(e, "knee_replacement", 1, at(11, 0, -6), "reached", [(at(11, 1, -6), "answered", 131)], ALL)
    c3, a3 = call(e, "knee_replacement", 3, at(11, 0, -4), "reached", [(at(11, 2, -4), "answered", 149)],
                  {"__all__": True, "fever": ans("yes", "হ্যাঁ, কাল রাতে একটু জ্বর এসেছিল।", "Yes, I had a little fever last night.")})
    closed_at = at(11, 30, -4)
    t3 = task("red_flag", "Fever since yesterday", "Day 3 call, knee replacement", "urgent", pmap["MH-AC-002"], enc, c3, at(11, 5, -4),
              status="done", closed=(closed_at + timedelta(minutes=6), coord, "advised"))
    flag(a3["fever"], e, t3, at(11, 5, -4), (closed_at, "advised", "Fever settled with paracetamol [DOSE]. Asked to call if it returns."))
    c, a = call(e, "knee_replacement", 7, at(9, 50), "reached", [(at(9, 52), "answered", 171)],
                {"__all__": True, "wound": ans("yes", "হ্যাঁ, জায়গাটা ফুলে আছে আর রস বেরোচ্ছে।", "Yes, it is swollen and leaking.")})
    t = task("red_flag", "Wound is swollen and leaking", "Day 7 call, knee replacement", "urgent", pmap["MH-AC-002"], enc, c, NOW - timedelta(minutes=8))
    flag(a["wound"], e, t, NOW - timedelta(minutes=8))
    visit(e, 2, "to_book", "Wound review needed · Day 7 call")

    # 3 Tapan Ghosh: unclear fever reply asked twice
    e, enc = enrol(pmap["MH-AC-003"], "heart_failure", "bn", 1)
    c, a = call(e, "heart_failure", 1, at(9, 30), "reached", [(at(9, 31), "answered", 188)],
                {"__all__": True, "fever": ans(None, "ওই… মাঝে মাঝে গা গরম লাগে, ঠিক জানি না।", "Well… sometimes I feel warm, I don't really know.", True)})
    task("unclear_reply", "Fever question not understood, asked twice", "Day 1 call, heart failure", "high", pmap["MH-AC-003"], enc, c, NOW - timedelta(minutes=40))
    call(e, "heart_failure", 3, at(10, 0, 2), "scheduled")
    visit(e, 9, "confirmed", "Booked at discharge · Appointment list", NOW - timedelta(days=1))

    # 4 Sunita Sharma: Hindi, medicines answer did not match
    e, enc = enrol(pmap["MH-AC-004"], "gallbladder", "hi", 3)
    call(e, "gallbladder", 1, at(12, 0, -2), "reached", [(at(12, 1, -2), "answered", 120)], ALL)
    c, a = call(e, "gallbladder", 3, at(9, 15), "reached", [(at(9, 16), "answered", 164)],
                {"__all__": True, "meds": ans(None, "वो सफ़ेद वाली गोली ख़त्म हो गई है शायद।", "I think the white tablet has run out.", True)})
    task("unclear_reply", "Medicines answer did not match any option", "Day 3 call in Hindi, gallbladder surgery", "high", pmap["MH-AC-004"], enc, c, NOW - timedelta(hours=1))
    visit(e, 4, "confirmed", "Booked at discharge · Appointment list", NOW - timedelta(days=3))

    # 5 Bikash Das: cannot come on follow-up date
    e, enc = enrol(pmap["MH-AC-005"], "general", "bn", 7)
    call(e, "general", 1, at(10, 0, -6), "reached", [(at(10, 2, -6), "answered", 110)], ALL)
    call(e, "general", 3, at(10, 0, -4), "reached", [(at(10, 1, -4), "answered", 104)], ALL)
    c, a = call(e, "general", 7, at(8, 40), "reached", [(at(8, 42), "answered", 126)],
                {"__all__": True, "visit": ans("another_date", "ওই দিন অফিস আছে, অন্য দিন হলে ভালো।", "I have work that day, another day would be better.")})
    task("routine", "Cannot come on the follow-up date", "Day 7 call, appendix surgery", "normal", pmap["MH-AC-005"], enc, c, NOW - timedelta(hours=2))
    visit(e, 1, "to_book", "Asked for another date · Day 7 call")

    # 6 Malati Sarkar: no answer to three calls or WhatsApp
    e, enc = enrol(pmap["MH-AC-006"], "hip_fracture", "bn", 3)
    call(e, "hip_fracture", 1, at(10, 0, -2), "reached", [(at(10, 3, -2), "answered", 150)], ALL)
    c, _ = call(e, "hip_fracture", 3, at(8, 30), "failed",
                [(at(8, 31), "no_answer", 40), (at(9, 32), "no_answer", 40), (at(10, 33), "busy", 12)], channel="call")
    task("routine", "No answer to three calls or to WhatsApp", "Day 3 call, hip fracture surgery", "normal", pmap["MH-AC-006"], enc, c, NOW - timedelta(hours=3))
    visit(e, 11, "confirmed", "Booked at discharge · Appointment list", NOW - timedelta(days=3))

    # 7 Priyanka Saha: asked to speak to a nurse about feeding
    e, enc = enrol(pmap["MH-AC-007"], "caesarean", "bn", 1)
    c, a = call(e, "caesarean", 1, at(8, 45), "reached", [(at(8, 46), "answered", 133)],
                {"__all__": True, "feeding": ans("no", "না, ঠিক করে খাচ্ছে না, একজন সিস্টারের সাথে কথা বলতে চাই।", "No, the baby is not feeding well, I want to speak to a nurse.")})
    task("routine", "Asked to speak to a nurse about feeding", "Day 1 call, caesarean delivery", "normal", pmap["MH-AC-007"], enc, c, NOW - timedelta(hours=3))
    visit(e, 6, "confirmed", "Booked at discharge · Appointment list", NOW - timedelta(days=1))

    # ---------------------------------------------------------- the app patients
    # Mitali Das answers in the app (call moved to WhatsApp): question 2 of 5
    e, enc = enrol(P[0], "heart_failure", "bn", 3, phone="9100000001")
    call(e, "heart_failure", 1, at(10, 0, -2), "reached", [(at(10, 2, -2), "answered", 128)], ALL)
    call(e, "heart_failure", 3, at(9, 0), "moved_to_whatsapp", [(at(9, 1), "no_answer", 40), (at(10, 2), "no_answer", 40)],
         {"fever": ans("no", "না", "No")}, channel="app")
    call(e, "heart_failure", 7, at(10, 0, 4), "scheduled")
    run(db, """insert into core.audit_log (org_id, occurred_at, user_id, module, action, subject_table, subject_id, after)
               values (:o, :t, :u, 'aftercare', 'plan.medicine_taken', 'core.patient', :p, cast('{"key": "morning"}' as jsonb))""",
        o=org, t=max(at(8, 10), TODAY0 + timedelta(minutes=1)), u=users["patient"], p=P[0])
    visit(e, 8, "confirmed", "Booked at discharge · Appointment list", NOW - timedelta(days=3))

    # Gopal Biswas (family Ritwik Das): missed every call today
    e, enc = enrol(P[5], "pneumonia", "bn", 3)
    call(e, "pneumonia", 1, at(10, 0, -2), "reached", [(at(10, 1, -2), "answered", 118)], ALL)
    call(e, "pneumonia", 3, at(9, 0), "no_answer", [(at(9, 1), "no_answer", 40), (at(10, 1), "no_answer", 40), (at(11, 1), "no_answer", 40)])
    visit(e, -1, "missed", "Patient did not arrive · OPD register")

    # ---------------------------------------------------------- the rest of today's calls (every state)
    today = [
        (P[1], "heart_failure", 1, at(9, 45), "retry", [(at(9, 46), "busy", 8)], None),
        (P[2], "gallbladder", 3, at(10, 30), "reached", [(at(10, 31), "answered", 119)], ALL),
        (P[3], "heart_bypass", 7, NOW - timedelta(minutes=3), "scheduled", [(NOW - timedelta(minutes=2), None, 0)], {"fever": NORMAL["fever"][:1] + NORMAL["fever"][1:] + (False,)}),
        (P[4], "caesarean", 3, at(16, 30), "scheduled", [], None),
        (P[6], "knee_replacement", 3, at(11, 15), "moved_to_whatsapp", [(at(11, 16), "no_answer", 40), (at(12, 17), "no_answer", 40)], None),
        (P[7], "pneumonia", 1, at(11, 40), "reached", [(at(11, 41), "answered", 125)], ALL),
        (P[8], "general", 3, at(17, 15), "scheduled", [], None),
        (P[9], "hip_fracture", 7, at(12, 0), "no_answer", [(at(12, 1), "no_answer", 40), (at(13, 1), "no_answer", 40), (at(14, 1), "no_answer", 40)], None),
        (P[10], "heart_failure", 3, at(18, 0), "scheduled", [], None),
        (P[11], "pneumonia", 7, at(12, 30), "reached", [(at(12, 31), "answered", 140)], ALL),
    ]
    for pat, ck, day, due, st, atts, rep in today:
        e, enc = enrol(pat, ck, "bn", day)
        for d in (1, 3, 7):
            if d < day:
                call(e, ck, d, due - timedelta(days=day - d), "reached", [(due - timedelta(days=day - d) + timedelta(minutes=1), "answered", 120)], ALL)
        call(e, ck, day, due, st, atts, rep)
        for d in (1, 3, 7):
            if d > day:
                call(e, ck, d, due + timedelta(days=d - day), "scheduled")
        visit(e, rnd.choice([2, 5, 8, 12]), rnd.choice(["confirmed", "confirmed", "to_book"]), "Booked at discharge · Appointment list",
              NOW - timedelta(days=day))

    # ---------------------------------------------------------- 30 days of history for the results page
    reach = {"heart_bypass": .93, "knee_replacement": .9, "hip_fracture": .7, "heart_failure": .86, "caesarean": .95,
             "gallbladder": .9, "pneumonia": .82, "general": .88}
    redp = {"heart_bypass": .2, "knee_replacement": .14, "hip_fracture": .12, "heart_failure": .26, "caesarean": .1,
            "gallbladder": .08, "pneumonia": .18, "general": .05}
    pool = P + list(pmap.values())
    outcomes = ["advised", "advised", "appointment_booked", "admitted", "false_alarm", "no_contact"]
    for i in range(48):
        ck = PROTOCOLS[i % len(PROTOCOLS)][0]
        disc = rnd.randint(9, 34)
        e, enc = enrol(pool[i % len(pool)], ck, rnd.choice(["bn", "bn", "bn", "hi", "en"]), disc, status="completed")
        for d in (1, 3, 7):
            due = at(9 + rnd.randint(0, 7), rnd.choice([0, 15, 30, 45]), -(disc - d))
            if rnd.random() < reach[ck]:
                red_q = rnd.choice([k for k in qkeys[ck] if any(x[4] for x in Q[k][4])]) if rnd.random() < redp[ck] else None
                reps = {"__all__": True}
                if red_q:
                    ak = next(x[0] for x in Q[red_q][4] if x[4])
                    reps[red_q] = (ak, "হ্যাঁ", "Yes", False)
                c, a = call(e, ck, d, due, "reached", [(due + timedelta(minutes=1), "answered", rnd.randint(100, 190))], reps)
                if red_q:
                    oc = rnd.choice(outcomes)
                    t = task("red_flag", Q[red_q][1], f"Day {d} call", "urgent", pool[i % len(pool)], enc, c, due + timedelta(minutes=4),
                             status="done", closed=(due + timedelta(minutes=40), coord, oc))
                    flag(a[red_q], e, t, due + timedelta(minutes=4), (due + timedelta(minutes=34), oc, "Called back and advised."))
            else:
                call(e, ck, d, due, rnd.choice(["no_answer", "failed", "moved_to_whatsapp"]),
                     [(due + timedelta(minutes=1 + 60 * k), "no_answer", 40) for k in range(3)])
        st = rnd.choices(["attended", "missed", "confirmed"], [6, 2, 1])[0]
        visit(e, -disc + 10, st, {"attended": "Attended · OPD register", "missed": "Patient did not arrive · OPD register",
                                  "confirmed": "Booked at discharge · Appointment list"}[st])
        if rnd.random() < .6:
            run(db, "insert into aftercare.satisfaction (enrolment_id, score, recorded_at) values (:e,:s,:t)", e=e,
                s=rnd.choice([3, 4, 4, 5, 5, 5]), t=NOW - timedelta(days=disc - 7))

    # A patient going home today who is not enrolled yet (for the enrol page)
    ctx["aftercare"] = {"protocols": protocols}
    assert q1(db, "select 1 from aftercare.enrolment limit 1")
