"""Lab Reports sample data for Meghna Diagnostics, Kolkata (all invented).

Covers every state on the screen list: reading, needs a check (unsure values), on hold (two critical values),
released today, ready to send (draft explanations), sent and read, failed delivery, an email PDF that could not be
opened, a falling haemoglobin trend over six reports, wording approved / waiting / one language missing / none,
seven days of activity with staff corrections, FAQs, a share link, and suite tasks.
"""
import json
import math
import random
from datetime import datetime, timedelta, timezone

from app.db import q1, run, scalar
from app.modules.reports import build_explanation, flag_for

NOW = datetime.now(timezone.utc)
RNG = random.Random(42)

# code, name, unit, group, (female low, high), (male low, high) or None, crit_low, crit_high, normal value
TESTS = [
    ("HB", "Haemoglobin", "g/dL", "Complete blood count", (12.0, 15.0), (13.0, 17.0), 7, None, 13.4),
    ("WBC", "Total white cell count", "/µL", "Complete blood count", (4000, 11000), None, 2000, 30000, 7400),
    ("NEUT", "Neutrophils", "%", "Complete blood count", (40, 75), None, None, None, 61),
    ("LYMPH", "Lymphocytes", "%", "Complete blood count", (20, 45), None, None, None, 31),
    ("PLT", "Platelet count", "lakh/µL", "Complete blood count", (1.5, 4.5), None, 0.5, None, 2.4),
    ("ESR", "ESR", "mm/h", "Complete blood count", (0, 20), None, None, None, 12),
    ("FBS", "Fasting blood sugar", "mg/dL", "Sugar", (70, 100), None, 40, 400, 92),
    ("HBA1C", "HbA1c", "%", "Sugar", (4.0, 5.6), None, None, None, 5.3),
    ("UREA", "Urea", "mg/dL", "Kidney function", (15, 40), None, None, None, 26),
    ("CREAT", "Creatinine", "mg/dL", "Kidney function", (0.6, 1.1), (0.7, 1.3), None, 5, 0.8),
    ("NA", "Sodium", "mmol/L", "Electrolytes", (135, 145), None, 120, 160, 139),
    ("K", "Potassium", "mmol/L", "Electrolytes", (3.5, 5.1), None, 2.8, 6.0, 4.4),
    ("CHOL", "Total cholesterol", "mg/dL", "Lipid profile", (None, 200), None, None, None, 182),
    ("TG", "Triglycerides", "mg/dL", "Lipid profile", (None, 150), None, None, None, 128),
    ("HDL", "HDL cholesterol", "mg/dL", "Lipid profile", (40, None), None, None, None, 48),
    ("LDL", "LDL cholesterol", "mg/dL", "Lipid profile", (None, 100), None, None, None, 94),
    ("TSH", "TSH", "µIU/mL", "Thyroid profile", (0.4, 4.5), None, None, None, 2.1),
    ("FT4", "Free T4", "ng/dL", "Thyroid profile", (0.8, 1.8), None, None, None, 1.2),
    ("ALT", "ALT", "U/L", "Liver function", (7, 56), None, None, None, 28),
    ("AST", "AST", "U/L", "Liver function", (10, 40), None, None, None, 24),
    ("BIL", "Total bilirubin", "mg/dL", "Liver function", (0.3, 1.2), None, None, None, 0.7),
    ("VITD", "Vitamin D", "ng/mL", "Vitamins", (30, 100), None, None, None, 34),
]
T = {t[0]: t for t in TESTS}

PANELS = {
    "Complete blood count": ["HB", "WBC", "NEUT", "LYMPH", "PLT", "ESR"],
    "Kidney function and electrolytes": ["UREA", "CREAT", "NA", "K"],
    "Electrolytes": ["NA", "K"],
    "Lipid profile": ["CHOL", "TG", "HDL", "LDL"],
    "Liver function test": ["BIL", "ALT", "AST"],
    "Thyroid profile": ["TSH", "FT4"],
    "HbA1c": ["HBA1C", "FBS"],
    "Health check, 18 tests": ["HB", "WBC", "NEUT", "LYMPH", "PLT", "ESR", "FBS", "HBA1C", "UREA", "CREAT", "NA", "K",
                               "CHOL", "TG", "HDL", "LDL", "TSH", "ALT"],
    "Complete blood count, thyroid": ["HB", "WBC", "NEUT", "LYMPH", "PLT", "ESR", "TSH", "FT4"],
}

# ----------------------------------------------------------------------------- wording
CASE_TXT = {
    "en": {"below": "Your {test} is {value} {unit}. The normal range printed on your report is {range}. Your value is below this range.",
           "above": "Your {test} is {value} {unit}. The normal range printed on your report is {range}. Your value is above this range.",
           "in_range": "Your {test} is {value} {unit}. The normal range printed on your report is {range}. Your value is within this range.",
           "critical": "Your {test} is {value} {unit}. A pathologist has looked at this value and released it. Please speak to your doctor today."},
    "bn": {"below": "আপনার {test} {value} {unit}। রিপোর্টে লেখা স্বাভাবিক সীমা {range}। আপনার মান এই সীমার নিচে।",
           "above": "আপনার {test} {value} {unit}। রিপোর্টে লেখা স্বাভাবিক সীমা {range}। আপনার মান এই সীমার উপরে।",
           "in_range": "আপনার {test} {value} {unit}। রিপোর্টে লেখা স্বাভাবিক সীমা {range}। আপনার মান এই সীমার মধ্যে।",
           "critical": "আপনার {test} {value} {unit}। একজন প্যাথোলজিস্ট এই মান দেখে ছেড়েছেন। আজই আপনার ডাক্তারের সঙ্গে কথা বলুন।"},
    "hi": {"below": "आपका {test} {value} {unit} है। रिपोर्ट में लिखी सामान्य सीमा {range} है। आपका मान इस सीमा से कम है।",
           "above": "आपका {test} {value} {unit} है। रिपोर्ट में लिखी सामान्य सीमा {range} है। आपका मान इस सीमा से ज़्यादा है।",
           "in_range": "आपका {test} {value} {unit} है। रिपोर्ट में लिखी सामान्य सीमा {range} है। आपका मान इस सीमा के अंदर है।",
           "critical": "आपका {test} {value} {unit} है। पैथोलॉजिस्ट ने यह मान देखकर जारी किया है। आज ही अपने डॉक्टर से बात करें।"},
}
WHAT = {
    "HB": {"en": "Haemoglobin carries oxygen in the blood.", "bn": "হিমোগ্লোবিন রক্তে অক্সিজেন বহন করে।", "hi": "हीमोग्लोबिन खून में ऑक्सीजन ले जाता है।"},
    "FBS": {"en": "This is the sugar in your blood after a night without food.", "bn": "রাতে না খেয়ে থাকার পর রক্তে শর্করার মাত্রা।", "hi": "रात भर खाली पेट रहने के बाद खून में शुगर।"},
    "PLT": {"en": "Platelets help the blood to clot.", "bn": "প্লেটলেট রক্ত জমাট বাঁধতে সাহায্য করে।", "hi": "प्लेटलेट्स खून को जमने में मदद करते हैं।"},
    "K": {"en": "Potassium helps the heart and muscles work.", "bn": "পটাশিয়াম হৃদযন্ত্র ও পেশির কাজে সাহায্য করে।", "hi": "पोटैशियम दिल और मांसपेशियों के काम में मदद करता है।"},
    "WBC": {"en": "White cells fight infection.", "bn": "শ্বেত কণিকা সংক্রমণের সঙ্গে লড়ে।", "hi": "सफ़ेद कोशिकाएँ संक्रमण से लड़ती हैं।"},
    "CREAT": {"en": "Creatinine shows how well the kidneys clean the blood.", "bn": "ক্রিয়েটিনিন দেখায় কিডনি রক্ত কতটা পরিষ্কার করছে।", "hi": "क्रिएटिनिन बताता है कि गुर्दे खून को कितना साफ़ कर रहे हैं।"},
    "CHOL": {"en": "Cholesterol is a fat carried in the blood.", "bn": "কোলেস্টেরল রক্তে বাহিত এক ধরনের চর্বি।", "hi": "कोलेस्ट्रॉल खून में मौजूद एक प्रकार की वसा है।"},
    "TSH": {"en": "TSH shows how the thyroid gland is working.", "bn": "টিএসএইচ দেখায় থাইরয়েড গ্রন্থি কেমন কাজ করছে।", "hi": "TSH बताता है कि थायरॉयड ग्रंथि कैसे काम कर रही है।"},
    "HBA1C": {"en": "HbA1c shows your average sugar over about three months.", "bn": "HbA1c প্রায় তিন মাসের গড় শর্করা দেখায়।", "hi": "HbA1c लगभग तीन महीने की औसत शुगर बताता है।"},
    "NA": {"en": "Sodium keeps water balanced in the body.", "bn": "সোডিয়াম শরীরে জলের ভারসাম্য রাখে।", "hi": "सोडियम शरीर में पानी का संतुलन रखता है।"},
}
QUESTIONS = {
    "en": ["Why is this value outside the range?", "Do I need any more tests?"],
    "bn": ["এই মান সীমার বাইরে কেন?", "আমার কি আর কোনো পরীক্ষা করানো দরকার?"],
    "hi": ["यह मान सीमा से बाहर क्यों है?", "क्या मुझे कोई और जाँच करानी चाहिए?"],
}
HB_QUESTIONS = {"en": ["Why is my haemoglobin low?", "Do I need any more tests?"],
                "bn": ["আমার হিমোগ্লোবিন কেন কম?", "আমার কি আর কোনো পরীক্ষা করানো দরকার?"],
                "hi": ["मेरा हीमोग्लोबिन कम क्यों है?", "क्या मुझे कोई और जाँच करानी चाहिए?"]}
HB_NEW_Q = {"en": "Should I repeat this test, and when?", "bn": "এই পরীক্ষা কি আবার করাতে হবে? কবে?", "hi": "क्या यह जाँच दोबारा करानी होगी? कब?"}
BN_NAME = {"HB": "হিমোগ্লোবিন", "FBS": "খালি পেটে ব্লাড সুগার", "PLT": "প্লেটলেট", "K": "পটাশিয়াম", "TSH": "টিএসএইচ", "NA": "সোডিয়াম"}
HI_NAME = {"HB": "हीमोग्लोबिन", "FBS": "खाली पेट शुगर", "PLT": "प्लेटलेट्स", "K": "पोटैशियम", "HBA1C": "HbA1c", "NA": "सोडियम"}
GENERAL = {
    "opening": {"en": "Namaskar {name}. Your report of {date} from {lab} is here. {in_range} of {total} tests are within the normal range and {outside} are outside it.",
                "bn": "নমস্কার {name}। {lab} থেকে আপনার {date}-এর রিপোর্ট পাঠানো হলো। {total}টি পরীক্ষার মধ্যে {in_range}টি স্বাভাবিক সীমার মধ্যে আছে, {outside}টি সীমার বাইরে।",
                "hi": "नमस्ते {name}। {lab} से आपकी {date} की रिपोर्ट आ गई है। {total} जाँचों में से {in_range} सामान्य सीमा में हैं, {outside} सीमा से बाहर हैं।"},
    "closing": {"en": "This message is not a diagnosis or medicine advice. Please talk to your doctor about your report.",
                "bn": "এই বার্তা রোগ নির্ণয় বা ওষুধের পরামর্শ নয়। রিপোর্ট নিয়ে আপনার ডাক্তারের সঙ্গে কথা বলুন।",
                "hi": "यह संदेश निदान या दवा की सलाह नहीं है। अपनी रिपोर्ट के बारे में अपने डॉक्टर से बात करें।"},
    "trend.lower": {"en": "Your {test} is lower than in earlier reports. It was {earlier} last time and is {now} now.",
                    "bn": "আগের রিপোর্টগুলোর তুলনায় এবার {test} কমেছে। আগে ছিল {earlier}, এখন {now}।",
                    "hi": "पिछली रिपोर्टों की तुलना में {test} कम हुआ है। पिछली बार {earlier} था, अब {now} है।"},
}
GENERAL_NAMES = {"opening": ("Opening with counts", 3), "closing": ("Closing, not a diagnosis", 5), "trend.lower": ("Lower than earlier reports", 2)}

FAQ = {
    "HB": {"en": [("What does low haemoglobin mean?", "It means your blood carries less oxygen than usual. Your doctor will find out why."),
                  ("Can food help?", "Ask your doctor before changing your food or taking any supplement."),
                  ("When should I test again?", "Your doctor will tell you when to repeat the test.")],
           "bn": [("হিমোগ্লোবিন কম মানে কী?", "আপনার রক্ত স্বাভাবিকের চেয়ে কম অক্সিজেন বহন করছে। কেন, তা ডাক্তার দেখবেন।"),
                  ("খাবারে কি উপকার হবে?", "খাবার বদলানো বা কোনো সাপ্লিমেন্ট নেওয়ার আগে ডাক্তারকে জিজ্ঞেস করুন।"),
                  ("আবার কবে পরীক্ষা করাব?", "কবে আবার পরীক্ষা করাতে হবে, ডাক্তার বলবেন।")]},
    "FBS": {"en": [("Does one high value mean diabetes?", "Not by itself. Your doctor will decide if more tests are needed."),
                   ("Should I fast before the test?", "Yes. Do not eat for the hours your lab tells you before a fasting test.")],
            "bn": [("একবার বেশি হলেই কি ডায়াবেটিস?", "শুধু এতে বলা যায় না। আর পরীক্ষা লাগবে কিনা ডাক্তার ঠিক করবেন।"),
                   ("পরীক্ষার আগে কি খালি পেটে থাকতে হবে?", "হ্যাঁ। ল্যাব যত ঘণ্টা বলবে, তত ঘণ্টা কিছু খাবেন না।")]},
    "K": {"en": [("Why was my result held?", "A pathologist checks very high or very low values before you see them.")],
          "bn": [("আমার রিপোর্ট আটকে ছিল কেন?", "খুব বেশি বা খুব কম মান আপনাকে পাঠানোর আগে প্যাথোলজিস্ট দেখে নেন।")]},
    "PLT": {"en": [("What do platelets do?", "They help the blood to clot when you are hurt.")],
            "bn": [("প্লেটলেট কী কাজ করে?", "আঘাত লাগলে রক্ত জমাট বাঁধতে সাহায্য করে।")]},
}


def ins(db, sql, **p):
    return scalar(db, sql + " returning id", **p)


def seed(db, ctx: dict) -> None:
    org, lab = ctx["org"], ctx["lab_facility"]
    path, tech = ctx["users"]["pathologist"], ctx["users"]["labtech"]
    P = ctx["patients"]
    run(db, "update core.patient set preferred_language = 'hi' where id = :p", p=P[6])

    run(db, """insert into reports.lab_setting (org_id, sender_name, intake_methods, languages, branding) values
               (:o, 'Meghna Diagnostics', '{api,watched_folder,email}', '{en,bn,hi}', cast(:b as jsonb))""", o=org,
        b=json.dumps({"lab_name": "Meghna Diagnostics", "phone": "[PHONE]", "registration_no": "[REGISTRATION NO]", "default_language": "bn",
                      "voice_note": True, "watched_folder": "D:/Reports/Final", "email": "[EMAIL ADDRESS]",
                      "hold_rules": {"critical": True, "sharp_change": True, "unsure": True, "release_by": "any_pathologist",
                                     "escalate_minutes": 15, "escalate_to": "Dr. Mousumi Chatterjee"}}))

    tid: dict[str, str] = {}
    for code, name, unit, group, f_rng, m_rng, cl, ch, _ in TESTS:
        tid[code] = ins(db, "insert into reports.lab_test (org_id, code, name, unit, specimen) values (:o,:c,:n,:u,:g)", o=org, c=code, n=name, u=unit, g=group)
        if m_rng:
            for sex, rng in (("female", f_rng), ("male", m_rng)):
                run(db, """insert into reports.reference_range (lab_test_id, sex, low, high, critical_low, critical_high, unit)
                           values (:t,:s,:l,:h,:cl,:ch,:u)""", t=tid[code], s=sex, l=rng[0], h=rng[1], cl=cl, ch=ch, u=unit)
        else:
            run(db, """insert into reports.reference_range (lab_test_id, low, high, critical_low, critical_high, unit)
                       values (:t,:l,:h,:cl,:ch,:u)""", t=tid[code], l=f_rng[0], h=f_rng[1], cl=cl, ch=ch, u=unit)
    ctx["lab_tests"] = tid

    _seed_wording(db, org, path)

    # FAQs
    for code, langs in FAQ.items():
        for lang, items in langs.items():
            for qn, an in items:
                run(db, """insert into reports.faq (org_id, lab_test_id, language, question, answer, status, approved_by_user_id, approved_at)
                           values (:o,:t,:l,:q,:a,'approved',:u,:at)""", o=org, t=tid[code], l=lang, q=qn, a=an, u=path, at=NOW - timedelta(days=40))

    sex = {pid: q1(db, "select sex from core.patient where id = :p", p=pid)["sex"] for pid in P}
    enc = dict(zip(P, ctx["encounters"]))
    counter = [3400]

    def report(pi, panel, at, status, source="api", values=None, unsure=None, history=False):
        """values: code -> number or (number, text). unsure: code -> reason."""
        values, unsure = values or {}, unsure or {}
        pid = P[pi]
        codes = PANELS[panel]
        pages = max(1, math.ceil(len(codes) / 10))
        counter[0] += 1
        doc = ins(db, """insert into core.document (org_id, patient_id, encounter_id, source, doc_type, file_uri, mime_type, page_count, quality, received_at)
                         values (:o,:p,:e,:s,:t,:u,'application/pdf',:pc,:ql,:at)""", o=org, p=pid, e=enc[pid], s=source, t=panel,
                  u=f"sample://lab/MDX-{counter[0]}.pdf", pc=pages, ql="unreadable" if status == "failed" else "ok", at=at)
        page_ids = [ins(db, "insert into core.document_page (document_id, page_no) values (:d,:n)", d=doc, n=i + 1) for i in range(pages)]
        rid = ins(db, """insert into reports.report (org_id, patient_id, encounter_id, document_id, lab_report_no, collected_at, reported_at, received_at, status,
                                                    checked_by_user_id, checked_at, created_at)
                         values (:o,:p,:e,:d,:n,:c,:r,:at,:s,:cb,:ca,:at)""", o=org, p=pid, e=enc[pid], d=doc, n=f"MDX-{counter[0]}",
                  c=at - timedelta(hours=2), r=at - timedelta(minutes=5), at=at, s=status,
                  cb=tech if status in ("ready", "sent", "on_hold") else None, ca=at + timedelta(minutes=6) if status in ("ready", "sent", "on_hold") else None)
        if status in ("reading", "failed"):
            return rid
        ex = ins(db, """insert into core.extraction (org_id, document_id, engine, model_version, status, started_at, finished_at)
                        values (:o,:d,'document_reader','1.0','done',:at,:at2)""", o=org, d=doc, at=at, at2=at + timedelta(seconds=40))
        for pos, code in enumerate(codes, 1):
            _, name, unit, _, f_rng, m_rng, cl, ch, normal = T[code]
            rng = m_rng if (m_rng and sex[pid] == "male") else f_rng
            v = values.get(code, normal if history is False else round(normal * RNG.uniform(0.9, 1.1), 1 if normal < 100 else 0))
            vtext = None
            if isinstance(v, tuple):
                v, vtext = v
            vtext = vtext or (f"{v:,.0f}" if v >= 1000 else f"{v:g}")
            flag = flag_for(v, rng[0], rng[1], cl, ch)
            reason = unsure.get(code)
            corrected = None
            if history and code in ("TSH", "ESR", "PLT", "CREAT", "HBA1C") and RNG.random() < (0.6 if source == "email" else 0.12):
                reason = {"TSH": "The decimal point is faint", "ESR": "The second digit is misread", "PLT": "Unit read as /µL in place of lakh/µL",
                          "CREAT": "The decimal point is faint", "HBA1C": "The range was not found on the page"}[code]
                corrected = vtext
            page = page_ids[(pos - 1) // 10]
            bbox = {"page": (pos - 1) // 10 + 1, "line": (pos - 1) % 10 + 4}
            if reason:
                bbox["reason"] = reason
            if code in values and isinstance(values.get(code), tuple) is False and code == "K" and v > 6:
                bbox["repeat"] = "6.3 mmol/L"
            ef = ins(db, """insert into core.extracted_field (extraction_id, page_id, field_key, value_text, value_num, unit, confidence, bbox, needs_check,
                                                            corrected_value_text, corrected_by_user_id, corrected_at)
                            values (:x,:pg,:k,:vt,:vn,:u,:c,cast(:b as jsonb),:nc,:cv,:cu,:ca)""",
                     x=ex, pg=page, k=code, vt=vtext, vn=v, u=unit, c=0.62 if code in unsure else (0.81 if corrected else round(RNG.uniform(0.93, 0.99), 3)),
                     b=json.dumps(bbox, ensure_ascii=False), nc=code in unsure, cv=corrected, cu=tech if corrected else None,
                     ca=at + timedelta(minutes=5) if corrected else None)
            run(db, """insert into reports.result (report_id, lab_test_id, test_name_as_printed, value_text, value_num, unit, range_low, range_high, flag,
                                                  needs_check, extracted_field_id, position)
                       values (:r,:t,:n,:vt,:vn,:u,:lo,:hi,:f,:nc,:ef,:pos)""", r=rid, t=tid[code], n=name, vt=vtext, vn=v, u=unit,
                lo=rng[0], hi=rng[1], f=flag, nc=code in unsure, ef=ef, pos=pos)
        return rid

    def explain(rid, langs, status="draft", approved_at=None, approver=path):
        for lang in langs:
            build_explanation(db, org, rid, lang)
        if status != "draft":
            run(db, "update reports.explanation set status = :s, approved_by_user_id = :u, approved_at = :a where report_id = :r",
                s=status, u=approver, a=approved_at, r=rid)
        return scalar(db, "select id from reports.explanation where report_id = :r order by language = 'en' limit 1", r=rid)

    def deliver(rid, eid, channel, recipient, status, sent_at, read_after=None, error=None):
        run(db, """insert into reports.delivery (report_id, explanation_id, channel, recipient, status, sent_at, delivered_at, read_at, error, created_at)
                   values (:r,:e,:c,:rc,:s,:sa,:da,:ra,:er,:sa)""", r=rid, e=eid, c=channel, rc=recipient, s=status, sa=sent_at,
            da=sent_at + timedelta(minutes=1) if status in ("delivered", "read") else None,
            ra=sent_at + timedelta(minutes=read_after) if status == "read" and read_after else None, er=error)

    def send(rid, langs, at, channel="whatsapp", status="read", read_after=5, approver=path, error=None, app=True):
        appr = at + timedelta(minutes=10)
        eid = explain(rid, langs, "sent", appr, approver)
        phone = q1(db, "select p.phone, p.full_name from reports.report r join core.patient p on p.id = r.patient_id where r.id = :r", r=rid)
        deliver(rid, eid, channel, phone["phone"], status, appr + timedelta(minutes=1), read_after, error)
        if app and channel != "app":
            deliver(rid, eid, "app", phone["full_name"], "delivered" if status != "read" else "read", appr + timedelta(minutes=1), read_after)
        run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, decided_by_user_id, decided_as_role, decided_at)
                   values (:o,'reports','reports.report',:r,'approved',:u,'pathologist',:a)""", o=org, r=rid, u=approver, a=appr)

    # ---- Mitali Das: six reports, haemoglobin falling (A01–A06 and P05)
    d = lambda y, m, dd: datetime(y, m, dd, 9, 30, tzinfo=timezone.utc)  # noqa: E731
    hist = [(d(2025, 2, 8), "Health check, 18 tests", {"HB": 12.9, "FBS": 96}),
            (d(2025, 11, 2), "Complete blood count", {"HB": 12.6}),
            (d(2026, 3, 14), "Health check, 18 tests", {"HB": 11.8, "FBS": 104, "TSH": 3.1}),
            (d(2026, 6, 6), "Complete blood count, thyroid", {"HB": 11.1, "TSH": 2.8}),
            (d(2026, 9, 12), "Complete blood count", {"HB": 10.6})]
    for i, (at, panel, vals) in enumerate(hist):
        rid = report(0, panel, at, "sent", values=vals)
        last = i == len(hist) - 1
        send(rid, ["bn", "en"], at, status="delivered" if last else "read", read_after=20)
        if last:
            mitali_sep = rid
    mitali_today = report(0, "Health check, 18 tests", NOW - timedelta(minutes=34), "needs_check",
                          values={"HB": 10.2, "FBS": 118, "ESR": (18, "18"), "TSH": (3.1, "3.1")},
                          unsure={"ESR": "The second digit is faint", "TSH": "The decimal point is faint"})
    run(db, """insert into reports.share_link (report_id, created_by_user_id, token_hash, expires_at, opened_count, last_opened_at, created_at)
               values (:r,:u,'sample-hash-mitali',:e,1,:lo,:c)""", r=mitali_sep, u=ctx["users"]["patient"],
        e=NOW + timedelta(hours=20), lo=NOW - timedelta(hours=2), c=NOW - timedelta(hours=4))

    # ---- Gopal Biswas (family-linked): earlier sent report, today's ready thyroid
    g1 = report(5, "Complete blood count", d(2026, 10, 3), "sent")
    send(g1, ["bn", "en"], d(2026, 10, 3), status="read")
    gopal = report(5, "Thyroid profile", NOW - timedelta(minutes=58), "ready")
    explain(gopal, ["bn", "en"])

    # ---- Critical holds
    for at, v in ((d(2026, 2, 10), 4.8), (d(2026, 6, 9), 4.4), (d(2026, 9, 15), 4.6)):
        send(report(2, "Electrolytes", at, "sent", values={"K": v}), ["bn"], at)
    sabita = report(2, "Kidney function and electrolytes", NOW - timedelta(minutes=14), "on_hold", values={"K": 6.4})
    for at, v in ((d(2026, 4, 2), 1.9), (d(2026, 8, 20), 1.7)):
        send(report(1, "Complete blood count", at, "sent", values={"PLT": v}), ["bn"], at)
    hari = report(1, "Complete blood count", NOW - timedelta(minutes=31), "on_hold", source="watched_folder", values={"PLT": 0.4})
    holds = []
    for rid, held in ((sabita, 12), (hari, 28)):
        res = q1(db, "select id from reports.result where report_id = :r and flag like 'critical%'", r=rid)
        holds.append(ins(db, "insert into reports.critical_hold (report_id, result_id, held_at) values (:r,:x,:h)", r=rid, x=res["id"], h=NOW - timedelta(minutes=held)))
    # Released earlier today: Bimal Sarkar, sodium 118
    bimal = report(9, "Electrolytes", NOW - timedelta(hours=3, minutes=20), "sent", source="watched_folder", values={"NA": 118})
    res = q1(db, "select id from reports.result where report_id = :r and flag like 'critical%'", r=bimal)
    h = ins(db, """insert into reports.critical_hold (report_id, result_id, held_at, status, released_by_user_id, released_at, note)
                   values (:r,:x,:h,'released',:u,:ra,'Dr. Arindam Bose told by phone')""", r=bimal, x=res["id"],
            h=NOW - timedelta(hours=3, minutes=12), u=path, ra=NOW - timedelta(hours=2, minutes=55))
    run(db, """insert into core.approval (org_id, module, subject_table, subject_id, decision, decided_by_user_id, decided_as_role, decided_at)
               values (:o,'reports','reports.critical_hold',:h,'released',:u,'pathologist',:a)""", o=org, h=h, u=path, a=NOW - timedelta(hours=2, minutes=55))
    send(bimal, ["bn"], NOW - timedelta(hours=3, minutes=5), read_after=3)

    # ---- Other states in today's queue
    abdul = report(3, "Lipid profile", NOW - timedelta(minutes=41), "needs_check", source="email",
                   values={"LDL": (138, "138")}, unsure={"LDL": "The unit could not be read clearly"})
    report(4, "Liver function test", NOW - timedelta(minutes=6), "reading", source="watched_folder")
    rekha = report(6, "HbA1c", NOW - timedelta(minutes=66), "ready", values={"HBA1C": 6.8})
    explain(rekha, ["hi", "en"])
    sanjay = report(7, "Complete blood count", NOW - timedelta(minutes=80), "sent", source="watched_folder")
    send(sanjay, ["bn"], NOW - timedelta(minutes=80), read_after=5)
    report(8, "Thyroid profile", NOW - timedelta(minutes=50), "failed", source="email")
    tapas = report(11, "Lipid profile", NOW - timedelta(minutes=95), "sent", values={"CHOL": 236, "LDL": 152})
    send(tapas, ["bn"], NOW - timedelta(minutes=95), status="failed", error="This number is not on WhatsApp", app=False)
    shefali = report(10, "Kidney function and electrolytes", NOW - timedelta(minutes=120), "sent")
    send(shefali, ["bn"], NOW - timedelta(minutes=120), channel="app", status="delivered", app=False)

    # ---- Seven days of activity (other patients only)
    others = [1, 2, 3, 4, 6, 7, 8, 9, 10, 11]
    panels = ["Complete blood count", "Thyroid profile", "Lipid profile", "Kidney function and electrolytes", "HbA1c", "Liver function test"]
    for day, n in zip(range(6, -1, -1), (5, 9, 11, 8, 10, 12, 4)):
        for k in range(n):
            at = (NOW - timedelta(days=day)).replace(hour=4 + k % 8, minute=(k * 7) % 60) if day else NOW - timedelta(minutes=150 + 40 * k)
            src = RNG.choice(["api", "api", "watched_folder", "email"])
            rid = report(RNG.choice(others), RNG.choice(panels), at, "sent", source=src, history=True)
            wait = RNG.randint(4, 12)
            eid = explain(rid, ["bn"], "sent", at + timedelta(minutes=wait), path)
            phone = q1(db, "select p.phone from reports.report r join core.patient p on p.id = r.patient_id where r.id = :r", r=rid)["phone"]
            st = RNG.choice(["read", "read", "read", "delivered", "sent"])
            deliver(rid, eid, "whatsapp", phone, st, at + timedelta(minutes=wait + 1), RNG.randint(3, 40))
            if k == 0:  # one critical hold per day, longer wait
                res = q1(db, "select id from reports.result where report_id = :r order by position limit 1", r=rid)
                run(db, """insert into reports.critical_hold (report_id, result_id, held_at, status, released_by_user_id, released_at)
                           values (:r,:x,:h,'released',:u,:ra)""", r=rid, x=res["id"], h=at + timedelta(minutes=3), u=path, ra=at + timedelta(minutes=20))
                run(db, "update reports.delivery set sent_at = sent_at + interval '22 minutes' where report_id = :r", r=rid)

    # ---- Suite tasks
    lab_role, path_role = ctx["roles"]["lab_technician"], ctx["roles"]["pathologist"]
    for hid, rid, title in ((holds[0], sabita, "Release or send back: potassium 6.4 mmol/L"), (holds[1], hari, "Release or send back: platelets 0.4 lakh/µL")):
        pid = q1(db, "select patient_id from reports.report where id = :r", r=rid)["patient_id"]
        run(db, """insert into core.task (org_id, module, kind, title, detail, priority, patient_id, subject_table, subject_id, assigned_role_id, due_at)
                   values (:o,'reports','critical_hold',:t,'Critical value held from the patient','urgent',:p,'reports.critical_hold',:s,:r,:d)""",
            o=org, t=title, p=pid, s=hid, r=path_role, d=NOW + timedelta(minutes=5))
    for rid, title in ((mitali_today, "Check 2 unsure values: Mitali Das"), (abdul, "Check 1 unsure value: Abdul Karim")):
        pid = q1(db, "select patient_id from reports.report where id = :r", r=rid)["patient_id"]
        run(db, """insert into core.task (org_id, module, kind, title, priority, patient_id, subject_table, subject_id, assigned_role_id, due_at)
                   values (:o,'reports','check_values',:t,'high',:p,'reports.report',:s,:r,:d)""", o=org, t=title, p=pid, s=rid, r=lab_role, d=NOW + timedelta(minutes=30))
    for rid, title in ((gopal, "Approve and send: Gopal Biswas"), (rekha, "Approve and send: Rekha Paul")):
        pid = q1(db, "select patient_id from reports.report where id = :r", r=rid)["patient_id"]
        run(db, """insert into core.task (org_id, module, kind, title, priority, patient_id, subject_table, subject_id, assigned_role_id)
                   values (:o,'reports','approve_explanation',:t,'normal',:p,'reports.report',:s,:r)""", o=org, t=title, p=pid, s=rid, r=path_role)
    run(db, """insert into core.task (org_id, module, kind, title, priority, patient_id, subject_table, subject_id, assigned_role_id)
               values (:o,'reports','delivery_failed','Message failed: Tapas Majumdar, lipid profile','high',:p,'reports.report',:s,:r)""",
        o=org, p=P[11], s=tapas, r=lab_role)
    ctx["reports"] = {"mitali_today": mitali_today, "mitali_sep": mitali_sep, "holds": holds, "gopal": gopal, "rekha": rekha}


def _seed_wording(db, org, path):
    def tpl(key, name, versions):
        """versions: list of (version_no, {lang: body dict}, approved: bool, days_ago)"""
        t = ins(db, "insert into core.template (org_id, module, key, name, status) values (:o,'reports',:k,:n,:s)", o=org, k=key, n=name,
                s="approved" if any(v[2] for v in versions) else "in_review")
        for vno, bodies, approved, ago in versions:
            for lang, body in bodies.items():
                run(db, """insert into core.template_version (template_id, version_no, language, body, approved_by_user_id, approved_at, created_at)
                           values (:t,:v,:l,:b,:u,:a,:c)""", t=t, v=vno, l=lang, b=json.dumps(body, ensure_ascii=False),
                    u=path if approved else None, a=NOW - timedelta(days=ago) if approved else None, c=NOW - timedelta(days=ago, minutes=-5 if not approved else 0))

    for key, (name, ver) in GENERAL_NAMES.items():
        tpl(key, name, [(ver, {lang: {"text": txt} for lang, txt in GENERAL[key].items()}, True, 60)])
    for case in ("below", "above", "in_range", "critical"):
        tpl(f"generic.{case}", f"Any test, {case.replace('_', ' ')}", [(1, {lang: {"result": CASE_TXT[lang][case], "questions": QUESTIONS[lang]} for lang in CASE_TXT}, True, 90)])

    versions = {"HB": 4, "WBC": 3, "PLT": 3, "FBS": 2, "K": 5, "CREAT": 2, "NA": 2, "CHOL": 2, "ESR": 1, "NEUT": 1, "LYMPH": 1, "UREA": 1,
                "TG": 1, "HDL": 1, "LDL": 1, "ALT": 1, "AST": 1, "BIL": 1, "FT4": 1, "TSH": 2}
    for code, vno in versions.items():
        name = T[code][1]
        for case in ("below", "above", "in_range", "critical"):
            def body(lang, extra_q=False):
                nm = {"bn": BN_NAME, "hi": HI_NAME}.get(lang, {}).get(code, "{test}")
                qs = list((HB_QUESTIONS if code == "HB" else QUESTIONS)[lang]) if case != "in_range" else []
                if extra_q and qs:
                    qs.append(HB_NEW_Q[lang])
                return {"result": CASE_TXT[lang][case].replace("{test}", nm), "what": WHAT.get(code, {}).get(lang, ""), "questions": qs}
            langs = ("en", "bn") if code == "TSH" else ("en", "bn", "hi")
            vs = [(vno, {lang: body(lang) for lang in langs}, True, 66)]
            if code == "HB":
                vs.insert(0, (vno - 1, {lang: body(lang) for lang in langs}, True, 200))
                if case == "below":
                    vs.append((vno + 1, {lang: body(lang, True) for lang in langs}, False, 0))
            tpl(f"test.{code}.{case}", f"{name}, {case.replace('_', ' ')}", vs)
    # HbA1c: wording written, waiting for a second pathologist
    for case in ("below", "above", "in_range"):
        tpl(f"test.HBA1C.{case}", f"HbA1c, {case.replace('_', ' ')}",
            [(3, {lang: {"result": CASE_TXT[lang][case].replace("{test}", HI_NAME.get("HBA1C", "{test}")), "what": WHAT["HBA1C"][lang],
                         "questions": QUESTIONS[lang] if case != "in_range" else []} for lang in ("en", "bn", "hi")}, False, 2)])
