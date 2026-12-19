"""Infection Watch sample data: organisms, antibiotics, a year of cultures with susceptibilities, a possible
Klebsiella cluster in Medical ward 2, MRSA on Surgical ward 1, ICU device candidates, pharmacy issues with a failed
import, committee report sections, limits (all [LIMIT] placeholders) and definitions.
"""
import json
import random
from datetime import date, datetime, time, timedelta, timezone

from app.db import q, run, scalar

NOW = datetime.now(timezone.utc)
TODAY = NOW.date()

ORGANISMS = [  # code, name, gram, watch
    ("KPN", "Klebsiella pneumoniae", "negative", True),
    ("ECO", "Escherichia coli", "negative", False),
    ("SAU", "Staphylococcus aureus", "positive", True),
    ("PAE", "Pseudomonas aeruginosa", "negative", True),
    ("ABA", "Acinetobacter baumannii", "negative", True),
    ("EFM", "Enterococcus faecium", "positive", False),
]
ANTIBIOTICS = [  # code, name, class, DDD grams
    ("AMK", "Amikacin", "Aminoglycoside", 1.0),
    ("GEN", "Gentamicin", "Aminoglycoside", 0.24),
    ("CIP", "Ciprofloxacin", "Fluoroquinolone", 1.0),
    ("CRO", "Ceftriaxone", "Cephalosporin", 2.0),
    ("TZP", "Piperacillin-tazobactam", "Penicillin + inhibitor", 14.0),
    ("MEM", "Meropenem", "Carbapenem", 3.0),
    ("COL", "Colistin", "Polymyxin", 9.0),
    ("OXA", "Oxacillin", "Penicillin", 2.0),
    ("VAN", "Vancomycin", "Glycopeptide", 2.0),
    ("LZD", "Linezolid", "Oxazolidinone", 1.2),
]
GRAM_NEG = ["AMK", "GEN", "CIP", "CRO", "TZP", "MEM", "COL"]
GRAM_POS = ["GEN", "CIP", "OXA", "VAN", "LZD"]
# Sample probability of "susceptible" per organism (sample data only).
SUSC = {
    "KPN": {"AMK": .78, "GEN": .55, "CIP": .38, "CRO": .3, "TZP": .52, "MEM": .66, "COL": .95},
    "ECO": {"AMK": .9, "GEN": .7, "CIP": .35, "CRO": .4, "TZP": .78, "MEM": .93, "COL": .98},
    "PAE": {"AMK": .8, "GEN": .68, "CIP": .62, "CRO": None, "TZP": .7, "MEM": .64, "COL": .96},
    "ABA": {"AMK": .35, "GEN": .3, "CIP": .2, "CRO": .1, "TZP": .18, "MEM": .25, "COL": .92},
    "SAU": {"GEN": .82, "CIP": .45, "OXA": .58, "VAN": 1.0, "LZD": 1.0},
    "EFM": {"GEN": .4, "CIP": .2, "OXA": None, "VAN": .88, "LZD": .97},
}
EXTRA_WARDS = [("HDU", "High dependency unit", 10), ("DIA", "Dialysis unit", 8), ("NIC", "Newborn unit", 12), ("URO", "Urology", 16)]
EXTRA_PATIENTS = [
    "Bimal Ghosh", "Sk. Anwar Ali", "Tapan Mahato", "Rina Pramanik", "Subrata Nandi", "Mithu Khatun", "Arjun Saha",
    "Kakoli Bhowmik", "Nirmal Dhar", "Sulekha Barman", "Prasenjit Kundu", "Farida Begum", "Debasish Pal", "Moumita Sen",
    "Rajib Hossain", "Tumpa Das", "Ashok Jana", "Chandana Maity", "Ujjal Roy", "Sharmila Bag", "Hemanta Giri",
    "Lalita Murmu", "Sankar Mallick", "Pampa Adak",
]
SAMPLES = ["Urine", "Blood", "Sputum", "Wound swab", "Tracheal aspirate", "Catheter tip"]


def ins(db, sql, **p):
    return scalar(db, sql + " returning id", **p)


def at(days_ago: float, hour: int = 9) -> datetime:
    d = TODAY - timedelta(days=int(days_ago))
    return datetime.combine(d, time(hour, 0), tzinfo=timezone.utc)


def seed(db, ctx: dict) -> None:
    rnd = random.Random(42)
    org = ctx["org"]
    u = ctx["users"]
    wards = dict(ctx["wards"])
    for code, name, beds in EXTRA_WARDS:
        wards[code] = ins(db, "insert into core.ward (org_id, facility_id, name, code, beds) values (:o,:f,:n,:c,:b)",
                          o=org, f=ctx["facility"], n=name, c=code, b=beds)
    ward_beds = {r["code"]: r["beds"] for r in q(db, "select code, beds from core.ward where org_id=:o", o=org)}

    org_ids = {}
    for code, name, gram, watch in ORGANISMS:
        org_ids[code] = ins(db, "insert into infection.organism (org_id, code, name, gram, is_watchlisted) values (:o,:c,:n,:g,:w)",
                            o=org, c=code, n=name, g=gram, w=watch)
    ab_ids = {}
    for code, name, cls, ddd in ANTIBIOTICS:
        ab_ids[code] = ins(db, "insert into infection.antibiotic (org_id, code, name, drug_class, ddd_grams) values (:o,:c,:n,:k,:d)",
                           o=org, c=code, n=name, k=cls, d=ddd)

    # Extra inpatients for the infection line list.
    pts = []
    for i, name in enumerate(EXTRA_PATIENTS):
        pts.append(ins(db, """insert into core.patient (org_id, mrn, full_name, date_of_birth, sex, phone, preferred_language)
                              values (:o,:m,:n,:d,:s,:p,'bn')""", o=org, m=f"MH-24{300 + i}", n=name,
                       d=date(1945 + (i * 3) % 50, 1 + i % 12, 1 + (i * 5) % 27), s="female" if i % 3 == 1 else "male",
                       p=f"91000003{i:02d}"))
    firsts = ["Amit", "Sujata", "Bapi", "Rumpa", "Kartik", "Malati", "Shyamal", "Jayanti", "Pintu", "Anima", "Gour", "Bulbul",
              "Rakesh", "Shampa", "Nitai", "Dolly", "Sukanta", "Mamata", "Biplab", "Krishna"]
    lasts = ["Sardar", "Mondal", "Ghosh", "Naskar", "Bera", "Patra", "Sen", "Dutta", "Chakraborty", "Biswas"]
    for i in range(96):
        pts.append(ins(db, """insert into core.patient (org_id, mrn, full_name, date_of_birth, sex, phone, preferred_language)
                              values (:o,:m,:n,:d,:s,null,'bn')""", o=org, m=f"MH-25{100 + i}", n=f"{firsts[i % 20]} {lasts[(i * 7) % 10]}",
                       d=date(1940 + (i * 7) % 60, 1 + i % 12, 1 + (i * 3) % 27), s="female" if firsts[i % 20] in
                       ("Sujata", "Rumpa", "Malati", "Jayanti", "Anima", "Bulbul", "Shampa", "Dolly", "Mamata", "Krishna") else "male"))
    pool = pts + ctx["patients"]

    # ---- Connections (three nightly imports) ---------------------------------------------------------
    conns = {}
    for key, name, kind, method in [("his", "Hospital system: admissions and beds", "his", "hl7"),
                                    ("lab", "Lab system: cultures and susceptibility", "lab_system", "api"),
                                    ("pharmacy", "Pharmacy: antibiotic issues", "pharmacy", "watched_folder")]:
        failing = key == "pharmacy"
        conns[key] = ins(db, """insert into core.connection (org_id, facility_id, name, system_kind, method, config, status, last_exchange_at, last_error)
              values (:o,:f,:n,:k,:m,cast(:c as jsonb),:s,:t,:e)""", o=org, f=ctx["facility"], n=name, k=kind, m=method,
              c=json.dumps({"module": "infection", "feed": key, "schedule": "02:00 nightly",
                            "folder": "/data/pharmacy/in" if failing else None}),
              s="failing" if failing else "ok", t=at(1 if failing else 0, 2),
              e="File not found: pharmacy_issues_%s.csv" % (TODAY - timedelta(days=1)).isoformat() if failing else None)
        for n in range(7, -1, -1):
            started = datetime.combine(TODAY - timedelta(days=n), time(2, 0), tzinfo=timezone.utc)
            fail = failing and n == 0
            run(db, """insert into core.connection_run (connection_id, started_at, finished_at, rows_read, rows_failed, status, error)
                       values (:c,:s,:f,:r,:rf,:st,:e)""", c=conns[key], s=started, f=started + timedelta(minutes=10),
                r=0 if fail else rnd.randint(300, 1800) if key != "lab" else rnd.randint(40, 90), rf=0 if not fail else 0,
                st="failed" if fail else "ok", e="File not found in watched folder" if fail else None)
    lab_run = scalar(db, "select id from core.connection_run where connection_id=:c order by started_at desc limit 1", c=conns["lab"])

    # ---- Current occupancy (patient movements) ------------------------------------------------------
    occupied: dict[str, dict[str, object]] = {}
    pi = 0
    for code, wid in wards.items():
        n_beds = ward_beds.get(code) or 10
        occupied[code] = {}
        for b in range(1, n_beds + 1):
            if rnd.random() < 0.55 and pi < len(pool) - 12:
                pid = pool[12 + pi]
                pi += 1
                occupied[code][str(b)] = pid
                run(db, "insert into infection.patient_movement (org_id, patient_id, ward_id, bed, moved_in_at) values (:o,:p,:w,:b,:t)",
                    o=org, p=pid, w=wid, b=str(b), t=at(rnd.randint(1, 12), 11))

    def culture(pid, ward_code, sample, collected, organism, pattern=None, forced=None, lab_no=None):
        cid = ins(db, """insert into infection.culture (org_id, patient_id, ward_id, lab_no, sample_type, collected_at, reported_at, outcome, connection_run_id)
              values (:o,:p,:w,:l,:s,:c,:r,:out,:run)""", o=org, p=pid, w=wards[ward_code], l=lab_no or f"MDX-{rnd.randint(10000, 99999)}",
              s=sample, c=collected, r=collected + timedelta(hours=52), out="positive" if organism else "negative", run=lab_run)
        if not organism:
            return cid, None
        gram = next(g for c, _, g, _ in ORGANISMS if c == organism)
        panel = GRAM_NEG if gram == "negative" else GRAM_POS
        iso = ins(db, "insert into infection.isolate (culture_id, organism_id, resistance_pattern) values (:c,:o,:p)",
                  c=cid, o=org_ids[organism], p=pattern)
        res = []
        for ab in panel:
            p = SUSC[organism].get(ab)
            if p is None:
                continue
            r = forced.get(ab) if forced and ab in forced else ("S" if rnd.random() < p else ("I" if rnd.random() < .12 else "R"))
            res.append((ab, r))
            run(db, "insert into infection.susceptibility (isolate_id, antibiotic_id, result) values (:i,:a,:r)", i=iso, a=ab_ids[ab], r=r)
        if pattern is None:
            rs = [a for a, r in res if r == "R"]
            pat = "MRSA" if organism == "SAU" and ("OXA", "R") in res else ("Carbapenem-resistant" if ("MEM", "R") in res else (f"Resistant to {len(rs)}" if rs else "Susceptible"))
            run(db, "update infection.isolate set resistance_pattern=:p where id=:i", p=pat, i=iso)
        return cid, iso

    # Year of background cultures for antibiogram and trends.
    ward_codes = list(wards.keys())
    org_weights = [("KPN", 26), ("ECO", 30), ("SAU", 16), ("PAE", 12), ("ABA", 9), ("EFM", 7)]
    for d in range(365, 7, -1):
        for _ in range(rnd.choice([0, 1, 1, 2])):
            wc = rnd.choice(ward_codes)
            if wc == "MW2" and d < 40:
                wc = "ORT"
            if wc == "SW1" and d < 20:
                wc = "URO"
            organism = rnd.choices([o for o, _ in org_weights], [w for _, w in org_weights])[0] if rnd.random() < .78 else None
            if organism == "KPN" and d < 120:  # rising carbapenem resistance in recent months (sample trend)
                forced = {"MEM": "R"} if rnd.random() < .5 else None
            else:
                forced = None
            culture(rnd.choice(pool), wc, rnd.choice(SAMPLES), at(d, rnd.randint(6, 20)), organism, forced=forced)

    # Recent line list (last 7 days) with flags.
    cluster_pattern = "R: ceftriaxone, meropenem, ciprofloxacin, pip-taz, gentamicin; S: amikacin"
    cforced = {"CRO": "R", "MEM": "R", "CIP": "R", "TZP": "R", "GEN": "R", "AMK": "S", "COL": "S"}
    cluster_isos = []
    for name_i, bed, sample, days in [(0, "12", "Urine", 6), (1, "14", "Blood", 3), (2, "9", "Sputum", 1)]:
        pid = pts[name_i]
        run(db, "delete from infection.patient_movement where patient_id=:p", p=pid)
        run(db, "delete from infection.patient_movement where ward_id=:w and bed=:b", w=wards["MW2"], b=bed)
        run(db, "insert into infection.patient_movement (org_id, patient_id, ward_id, bed, moved_in_at) values (:o,:p,:w,:b,:t)",
            o=org, p=pid, w=wards["MW2"], b=bed, t=at(days + 5 + name_i, 14))
        occupied["MW2"][bed] = pid
        _, iso = culture(pid, "MW2", sample, at(days, 8), "KPN", pattern=cluster_pattern, forced=cforced, lab_no=f"MDX-4B{1300 + name_i}")
        cluster_isos.append(iso)
    # MRSA x2 on SW1 (Watch)
    for k, (bed, days) in enumerate([("4", 4), ("7", 2)]):
        pid = pts[3 + k]
        run(db, "delete from infection.patient_movement where patient_id=:p or (ward_id=:w and bed=:b)", p=pid, w=wards["SW1"], b=bed)
        run(db, "insert into infection.patient_movement (org_id, patient_id, ward_id, bed, moved_in_at) values (:o,:p,:w,:b,:t)",
            o=org, p=pid, w=wards["SW1"], b=bed, t=at(days + 6, 10))
        occupied["SW1"][bed] = pid
        culture(pid, "SW1", "Wound swab", at(days, 9), "SAU", forced={"OXA": "R"}, lab_no=f"MDX-2A{1400 + k}")
    # ICU device cultures
    icu_cultures = []
    for k, (bed, sample, organism, days) in enumerate([("2", "Blood", "ABA", 2), ("5", "Urine", "ECO", 3), ("8", "Tracheal aspirate", "PAE", 1),
                                                         ("3", "Blood", "KPN", 20), ("6", "Urine", "EFM", 26)]):
        pid = pts[5 + k]
        run(db, "delete from infection.patient_movement where patient_id=:p or (ward_id=:w and bed=:b and :cur)", p=pid, w=wards["ICU"], b=bed, cur=days < 10)
        run(db, "insert into infection.patient_movement (org_id, patient_id, ward_id, bed, moved_in_at) values (:o,:p,:w,:b,:t)",
            o=org, p=pid, w=wards["ICU"], b=bed, t=at(days + 8, 10))
        if days < 10:
            occupied["ICU"][bed] = pid
        cid, _ = culture(pid, "ICU", sample, at(days, 7), organism, lab_no=f"MDX-IC{1500 + k}")
        icu_cultures.append((pid, cid, bed, days))
    # Assorted recent ones (no flag) and negatives
    for k in range(16):
        wc = rnd.choice(["MAT", "PED", "ORT", "URO", "SW1", "HDU", "DIA"])
        organism = rnd.choice(["ECO", "ECO", "SAU", "PAE", "EFM", None])
        culture(pts[(10 + k) % len(pts)], wc, rnd.choice(SAMPLES[:4]), at(rnd.randint(1, 9), rnd.randint(6, 20)), organism)

    # ---- Rule pack (limits stay placeholders) ----------------------------------------------------
    rp = ins(db, "insert into core.rule_pack (org_id, module, key, name, status) values (:o,'infection','cluster_limits','Cluster and alert limits','approved')", o=org)
    limits = {
        "cluster_min_isolates": "[LIMIT]", "cluster_window_days": "[LIMIT]", "baseline_weeks": "[LIMIT]",
        "antibiogram_min_isolates": "[LIMIT]", "use_above_baseline_pct": "[LIMIT]", "device_days_min": "[LIMIT]",
    }
    rpv = None
    for v in (1, 2, 3):
        rpv = ins(db, """insert into core.rule_pack_version (rule_pack_id, version_no, definition, change_note, changed_by_user_id, approved_by_user_id, approved_at)
                         values (:r,:v,cast(:d as jsonb),:n,:c,:a,:t)""", r=rp, v=v,
                  d=json.dumps({"limits": limits, "watch": [c for c, _, _, w in ORGANISMS if w]}),
                  n=["First limits", "Added Acinetobacter to watch list", "Window and baseline reviewed"][v - 1],
                  c=u["kaushik"], a=u["kaushik"], t=NOW - timedelta(days=200 - v * 50))
    run(db, "update core.rule_pack set current_version_id=:v where id=:r", v=rpv, r=rp)

    # ---- Definitions ----------------------------------------------------------------------------
    defs = {}
    for key, title, body, ver, signed in [
        ("clabsi", "Central line-associated bloodstream infection", "Central line in place more than [LIMIT] days on the date of event; recognised pathogen from blood; not related to another site.", 2, True),
        ("cauti", "Catheter-associated urinary tract infection", "Urinary catheter in place more than [LIMIT] days; positive urine culture with no more than two species; at least one listed sign.", 1, True),
        ("vae", "Ventilator-associated event", "Period of stable or improving oxygenation, then worsening sustained for [LIMIT] days.", 1, False),
    ]:
        defs[key] = ins(db, """insert into infection.definition (org_id, key, title, body, version_no, signed_off_by_user_id, signed_off_at)
              values (:o,:k,:t,:b,:v,:s,:at)""", o=org, k=key, t=title, b=body, v=ver, s=u["kaushik"] if signed else None,
              at=NOW - timedelta(days=90) if signed else None)

    # ---- Clusters ---------------------------------------------------------------------------------
    task = ins(db, """insert into core.task (org_id, module, kind, title, detail, priority, assigned_to_user_id, assigned_role_id, due_at, subject_table)
          values (:o,'infection','cluster_review','Review possible cluster in Medical ward 2','3 Klebsiella pneumoniae isolates, same resistance pattern','urgent',:u,:r,:d,'infection.cluster')""",
               o=org, u=u["rupa"], r=ctx["roles"]["infection_nurse"], d=NOW + timedelta(hours=4))
    cl = ins(db, """insert into infection.cluster (org_id, ward_id, organism_id, resistance_pattern, first_isolate_at, last_isolate_at, isolate_count, status, detected_at, rule_pack_version_id, task_id)
          values (:o,:w,:org,:p,:f,:l,3,'possible',:d,:rv,:t)""", o=org, w=wards["MW2"], org=org_ids["KPN"], p=cluster_pattern,
               f=at(6, 8), l=at(1, 8), d=NOW - timedelta(hours=2), rv=rpv, t=task)
    run(db, "update core.task set subject_id=:c where id=:t", c=cl, t=task)
    for iso in cluster_isos:
        run(db, "insert into infection.cluster_isolate (cluster_id, isolate_id) values (:c,:i)", c=cl, i=iso)
    run(db, """insert into infection.round_checklist (org_id, cluster_id, ward_id, items) values (:o,:c,:w,cast(:i as jsonb))""",
        o=org, c=cl, w=wards["MW2"], i=json.dumps([
            {"key": "hand_hygiene", "label": "Hand rub at every bed", "done": True},
            {"key": "contact_precautions", "label": "Contact precautions signs up", "done": True},
            {"key": "cohort", "label": "Patients cohorted or in side rooms", "done": True},
            {"key": "dedicated_equipment", "label": "Dedicated equipment per bed", "done": False},
            {"key": "environment_clean", "label": "Enhanced cleaning booked", "done": False},
            {"key": "staff_briefed", "label": "Ward staff briefed", "done": False},
            {"key": "screening", "label": "Contacts screened", "done": False}]))
    # A decided (confirmed) cluster and a dismissed one, for the Decided tab.
    for wc, oc, status, days, reason in [("ICU", "ABA", "confirmed", 34, "Same pattern, overlapping stays; committee informed"),
                                         ("URO", "ECO", "dismissed", 18, "Different admission dates; isolates came in from outside")]:
        run(db, """insert into infection.cluster (org_id, ward_id, organism_id, resistance_pattern, first_isolate_at, last_isolate_at, isolate_count, status, detected_at, rule_pack_version_id, reviewed_by_user_id, reviewed_at, review_reason)
              values (:o,:w,:org,'Carbapenem-resistant',:f,:l,3,:s,:d,:rv,:u,:r,:why)""", o=org, w=wards[wc], org=org_ids[oc],
            f=at(days + 5), l=at(days), s=status, d=at(days, 3), rv=rpv, u=u["rupa"], r=at(days, 11), why=reason)

    # ---- Ward states today ----------------------------------------------------------------------
    notes = {"MW2": ("review_required", "Possible cluster, 3 patients"), "ICU": ("review_required", "3 device candidates"),
             "HDU": ("watch", "Meropenem use is up"), "SW1": ("watch", "2 MRSA isolates")}
    for code, wid in wards.items():
        st, note = notes.get(code, ("routine", "No match to baseline"))
        for back in range(0, 14):
            s2 = st if back < 2 else "routine"
            run(db, "insert into infection.ward_state (org_id, ward_id, as_of, state, note) values (:o,:w,:d,:s,:n)",
                o=org, w=wid, d=TODAY - timedelta(days=back), s=s2, n=note if back < 2 else None)

    # ---- Baselines ------------------------------------------------------------------------------
    for code, wid in wards.items():
        for oc in org_ids:
            run(db, "insert into infection.ward_baseline (org_id, ward_id, organism_id, window_days, baseline_rate) values (:o,:w,:g,84,:r)",
                o=org, w=wid, g=org_ids[oc], r=round(rnd.uniform(0.2, 1.4), 2))

    # ---- Devices and candidates ------------------------------------------------------------------
    for code in ("ICU", "HDU", "MW2", "SW1"):
        for k in range(rnd.randint(3, 6)):
            run(db, """insert into infection.device_use (org_id, patient_id, ward_id, device_kind, inserted_at, removed_at)
                       values (:o,:p,:w,:k,:i,:r)""", o=org, p=rnd.choice(pool), w=wards[code],
                k=rnd.choice(["central_line", "urinary_catheter", "ventilator"]), i=at(rnd.randint(3, 25)),
                r=None if rnd.random() < .5 else at(rnd.randint(0, 2)))
    dai_specs = [  # culture index, device, days in place, definition, status, evidence
        (0, "central_line", 9, "clabsi", "candidate", [
            {"label": "Central line in place 9 days", "source": "Hospital system, device log", "check": False},
            {"label": "Acinetobacter baumannii in blood", "source": "Lab report, blood culture", "check": False},
            {"label": "Fever 38.6 °C on day 8", "source": "Nursing chart", "check": True}]),
        (1, "urinary_catheter", 6, "cauti", "candidate", [
            {"label": "Urinary catheter in place 6 days", "source": "Hospital system, device log", "check": False},
            {"label": "E. coli more than [LIMIT] CFU/mL", "source": "Lab report, urine culture", "check": False},
            {"label": "Suprapubic tenderness noted", "source": "Doctor's note", "check": True}]),
        (2, "ventilator", 5, "vae", "candidate", [
            {"label": "Ventilated 5 days", "source": "Hospital system, device log", "check": False},
            {"label": "Pseudomonas in tracheal aspirate", "source": "Lab report, tracheal aspirate", "check": False},
            {"label": "Oxygen needs rose on day 4", "source": "ICU chart", "check": True}]),
        (3, "central_line", 12, "clabsi", "meets_definition", [
            {"label": "Central line in place 12 days", "source": "Hospital system, device log", "check": False},
            {"label": "Klebsiella pneumoniae in blood", "source": "Lab report, blood culture", "check": False}]),
        (4, "urinary_catheter", 4, "cauti", "does_not_meet", [
            {"label": "Urinary catheter in place 4 days", "source": "Hospital system, device log", "check": False},
            {"label": "Enterococcus, two species grown", "source": "Lab report, urine culture", "check": False}]),
    ]
    for idx, kind, dd, dkey, status, ev in dai_specs:
        pid, cid, bed, days = icu_cultures[idx]
        du = ins(db, """insert into infection.device_use (org_id, patient_id, ward_id, device_kind, inserted_at, removed_at)
                        values (:o,:p,:w,:k,:i,:r)""", o=org, p=pid, w=wards["ICU"], k=kind, i=at(days + dd),
                 r=None if status == "candidate" else at(days - 1))
        decided = status != "candidate"
        run(db, """insert into infection.dai_candidate (org_id, device_use_id, culture_id, definition_id, status, evidence, decided_by_user_id, decided_at)
                   values (:o,:d,:c,:df,:s,cast(:e as jsonb),:u,:t)""", o=org, d=du, c=cid, df=defs[dkey], s=status,
            e=json.dumps({"items": ev, "bed": bed}), u=u["rupa"] if decided else None, t=at(days - 1, 15) if decided else None)

    # ---- Patient-days and antibiotic issues -------------------------------------------------------
    month0 = TODAY.replace(day=1)
    months = []
    m = month0
    for _ in range(12):
        months.append(m)
        m = (m - timedelta(days=1)).replace(day=1)
    for code, wid in wards.items():
        beds = ward_beds.get(code) or 10
        for mm in months:
            run(db, "insert into infection.patient_days (org_id, ward_id, month, days) values (:o,:w,:m,:d)",
                o=org, w=wid, m=mm, d=int(beds * 30 * rnd.uniform(.6, .9)))
    use_profile = {"ICU": 3.0, "HDU": 2.2, "MW2": 1.4, "SW1": 1.3, "URO": 1.0, "ORT": .8, "PED": .5, "MAT": .5, "DIA": .4, "NIC": .4}
    for code, wid in wards.items():
        for back in range(1, 200, 3):  # every third day, last ~6.5 months; pharmacy one day behind
            d = TODAY - timedelta(days=back)
            for ab in ("MEM", "TZP", "CRO", "AMK", "VAN", "COL"):
                base = {"MEM": 2.2, "TZP": 10, "CRO": 3, "AMK": .8, "VAN": 1.5, "COL": 1}[ab] * use_profile[code]
                if code == "HDU" and ab == "MEM" and back < 30:
                    base *= 1.9
                if code == "ICU" and ab == "COL" and back < 30:
                    base *= 1.4
                run(db, "insert into infection.antibiotic_issue (org_id, ward_id, antibiotic_id, issued_on, quantity_grams) values (:o,:w,:a,:d,:q)",
                    o=org, w=wid, a=ab_ids[ab], d=d, q=round(base * rnd.uniform(.8, 1.2), 1))

    # ---- Committee report -----------------------------------------------------------------------
    sections = [
        {"key": "summary", "title": "Month at a glance", "status": "approved", "source": "Ward map, all wards"},
        {"key": "clusters", "title": "Clusters reviewed", "status": "ready", "source": "Cluster reviews"},
        {"key": "antibiogram", "title": "Antibiogram", "status": "waiting", "source": "Antibiogram, waiting for approval"},
        {"key": "trends", "title": "Resistance trends", "status": "ready", "source": "Resistance trends"},
        {"key": "use", "title": "Antibiotic use", "status": "waiting", "source": "Pharmacy import, one day behind"},
        {"key": "devices", "title": "Device-associated infections", "status": "approved", "source": "Device candidates"},
    ]
    run(db, """insert into infection.committee_report (org_id, month, status, body, prepared_by_user_id) values (:o,:m,'draft',cast(:b as jsonb),:u)""",
        o=org, m=month0, b=json.dumps({"sections": sections}), u=u["rupa"])
    prev = months[1]
    run(db, """insert into infection.committee_report (org_id, month, status, body, prepared_by_user_id, finalised_at, export_uri) values (:o,:m,'final',cast(:b as jsonb),:u,:f,:x)""",
        o=org, m=prev, b=json.dumps({"sections": [dict(s, status="approved") for s in sections]}), u=u["rupa"],
        f=NOW - timedelta(days=15), x=f"reports/committee-{prev:%Y-%m}.pdf")

    # ---- Other tasks for the suite queue --------------------------------------------------------
    for kind, title, detail, pri, who, role in [
        ("device_review", "Three device-associated candidates in ICU", "Judge each against the adopted definition", "high", "rupa", "infection_nurse"),
        ("import_failed", "Pharmacy import failed last night", "Antibiotic use is one day behind", "normal", "rupa", "infection_nurse"),
        ("antibiogram_approval", "Approve this month's antibiogram", "Waiting for the microbiologist", "normal", "kaushik", "microbiologist"),
        ("committee_report", "December committee report: two sections to check", "Four of six sections are ready", "normal", "kaushik", "microbiologist"),
    ]:
        run(db, """insert into core.task (org_id, module, kind, title, detail, priority, assigned_to_user_id, assigned_role_id, due_at)
                   values (:o,'infection',:k,:t,:d,:p,:u,:r,:due)""", o=org, k=kind, t=title, d=detail, p=pri, u=u[who],
            r=ctx["roles"][role], due=NOW + timedelta(days=1))
    ctx["infection_cluster"] = cl
