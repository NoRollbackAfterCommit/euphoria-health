"""Physio sample data: an exercise library with line-figure drawings, programmes for six patients (improving and
worsening range of motion, high pain, missed sessions, a brand-new programme), five weeks of home sessions with
repetition-level numbers, messages, reminders and physiotherapist tasks. Angles are sample numbers only.
"""
import json
import random
from datetime import datetime, time, timedelta, timezone

from app.db import run, scalar

NOW = datetime.now(timezone.utc)
TODAY = NOW.date()

EXERCISES = [  # key, name, name_bn, region, joints, drawing, limits(min,max,target,hold) or None, camera, active
    ("knee_bend_seated", "Seated knee bend", "বসে হাঁটু ভাঁজ", "Knee", ["knee"], "knee_bend", (0, 130, 110, 5), "Side, hip height, 2 m away", True),
    ("straight_leg_raise", "Straight leg raise", "সোজা পা তোলা", "Knee", ["knee", "hip"], "leg_raise", (0, 60, 45, 5), "Side, floor level, 2.5 m away", True),
    ("heel_slide", "Heel slide", "গোড়ালি টেনে আনা", "Knee", ["knee"], "heel_slide", (0, 120, 95, 3), "Side, bed height, 2 m away", True),
    ("arm_raise_forward", "Arm raise forward", "হাত সামনে তোলা", "Shoulder", ["shoulder"], "arm_forward", (0, 180, 150, 3), "Side, chest height, 2 m away", True),
    ("arm_raise_side", "Arm raise sideways", "হাত পাশে তোলা", "Shoulder", ["shoulder"], "arm_side", (0, 180, 140, 3), "Front, chest height, 2 m away", True),
    ("sit_to_stand", "Sit to stand", "বসা থেকে দাঁড়ানো", "Hip", ["hip", "knee"], "sit_stand", (0, 110, 90, 0), "Side, hip height, 2.5 m away", True),
    ("hip_side_lift", "Side-lying hip lift", "পাশ ফিরে পা তোলা", "Hip", ["hip"], "hip_lift", None, "Front, floor level, 2.5 m away", True),
    ("ankle_pump", "Ankle pump", "গোড়ালি ওঠানামা", "Ankle", ["ankle"], "ankle_pump", (0, 50, 35, 2), "Side, floor level, 1.5 m away", False),
    ("elbow_bend", "Elbow bend with bottle", "বোতল নিয়ে কনুই ভাঁজ", "Elbow", ["elbow"], "elbow_bend", None, "Front, chest height, 2 m away", True),
]
CUES = [  # key, en, bn, hi
    ("start", "Get ready. Start when you hear the beep.", "তৈরি হন। বিপ শুনলে শুরু করুন।", "तैयार हो जाइए। बीप सुनकर शुरू करें।"),
    ("bend_more", "Bend a little more.", "আর একটু ভাঁজ করুন।", "थोड़ा और मोड़िए।"),
    ("hold", "Hold it there.", "এখানে ধরে রাখুন।", "वहीं रोक कर रखिए।"),
    ("slow_down", "Slowly, no rush.", "ধীরে, তাড়াহুড়ো নয়।", "धीरे, जल्दी नहीं।"),
    ("well_done", "Well done. Rest now.", "খুব ভালো। এখন বিশ্রাম নিন।", "बहुत बढ़िया। अब आराम कीजिए।"),
]

# patient index, condition, exercise keys, start angle, end angle trend, pain pattern, adherence, note
PROGRAMMES = [
    (0, "Right knee replacement, week 6", ["knee_bend_seated", "straight_leg_raise", "heel_slide"], 68, 98, "high_last", 0.9),
    (1, "Frozen shoulder, left", ["arm_raise_forward", "arm_raise_side"], 128, 108, "steady", 0.85),  # worsening
    (2, "Knee osteoarthritis, both", ["knee_bend_seated", "sit_to_stand"], 85, 96, "low", 0.45),  # missed sessions
    (3, "ACL repair, right, week 10", ["knee_bend_seated", "heel_slide", "straight_leg_raise"], 95, 118, "low", 0.95),
    (6, "Hip replacement, left, week 4", ["sit_to_stand", "hip_side_lift"], 60, 82, "low", 0.8),
]


def ins(db, sql, **p):
    return scalar(db, sql + " returning id", **p)


def seed(db, ctx: dict) -> None:
    rnd = random.Random(11)
    org, u, pts = ctx["org"], ctx["users"], ctx["patients"]
    debjani = u["debjani"]
    run(db, """insert into physio.clinic_setting (org_id, languages, default_reminder_time, on_phone_statement)
               values (:o,'{bn,en,hi}','08:30',:s)""", o=org,
        s="Video stays on the phone and is never saved or sent. Only the angles, counts and your pain score reach the clinic.")

    ex = {}
    for key, name, bn, region, joints, drawing, lim, camera, active in EXERCISES:
        eid = ins(db, """insert into physio.exercise (org_id, key, name, name_bn, body_region, joints_measured, drawing_key, is_active)
                         values (:o,:k,:n,:b,:r,:j,:d,:a)""", o=org, k=key, n=name, b=bn, r=region, j=joints, d=drawing, a=active)
        ex[key] = {"id": eid, "lim": lim}
        run(db, """insert into physio.exercise_setting (exercise_id, angle_min, angle_max, default_target_angle, default_hold_seconds, camera_position, updated_by_user_id)
                   values (:e,:mn,:mx,:t,:h,:c,:u)""", e=eid, mn=lim[0] if lim else None, mx=lim[1] if lim else None,
            t=lim[2] if lim else None, h=lim[3] if lim else None, c=camera, u=debjani)
        for ck, en, cbn, chi in CUES:
            empty_hi = key == "arm_raise_side" and ck == "slow_down"
            run(db, """insert into physio.exercise_cue (exercise_id, cue_key, text_en, text_bn, text_hi) values (:e,:k,:en,:bn,:hi)""",
                e=eid, k=ck, en=en, bn=cbn, hi=None if empty_hi else chi)

    for pidx, condition, keys, a0, a1, pain, adherence in PROGRAMMES:
        pid = pts[pidx]
        consent = ins(db, """insert into core.consent (org_id, patient_id, purpose, given_by, method, language, wording_shown, given_at, recorded_by_user_id)
                             values (:o,:p,'physio_tracking','patient','tap','bn',:w,:t,:u)""", o=org, p=pid,
                      w="ক্যামেরা শুধু ফোনে কোণ মাপে। ভিডিও রাখা বা পাঠানো হয় না।", t=NOW - timedelta(days=42), u=debjani)
        start = TODAY - timedelta(days=35)
        prog = ins(db, """insert into physio.programme (org_id, patient_id, prescribed_by_user_id, condition, starts_on, ends_on, status, consent_id, note)
                          values (:o,:p,:u,:c,:s,:e,'active',:cn,:n)""", o=org, p=pid, u=debjani, c=condition, s=start,
                   e=start + timedelta(days=84), cn=consent, n="Do these slowly. Stop if pain is sharp.")
        pes = []
        for pos, key in enumerate(keys):
            lim = ex[key]["lim"] or (0, 90, 70, 3)
            target = lim[2] if pidx != 0 or key != "knee_bend_seated" else 110
            pe = ins(db, """insert into physio.programme_exercise (programme_id, exercise_id, position, sets, repetitions, hold_seconds, target_angle, side, days_of_week)
                            values (:p,:e,:pos,:s,:r,:h,:t,:side,:d)""", p=prog, e=ex[key]["id"], pos=pos + 1, s=2 if pos else 3,
                     r=10, h=lim[3], t=target, side="left" if pidx in (1, 6) else ("right" if pidx in (0, 3) else "both"),
                     d=[1, 2, 3, 4, 5, 6] if pidx != 2 else [1, 3, 5])
            pes.append((pe, key, target))
        run(db, "insert into physio.reminder (programme_id, time_of_day, days_of_week) values (:p,'08:30','{1,2,3,4,5,6,7}')", p=prog)
        run(db, "insert into physio.reminder (programme_id, time_of_day, days_of_week) values (:p,'18:00','{1,2,3,4,5,6}')", p=prog)

        # Sessions: one per day, skip per adherence; nothing today yet.
        last_session = None
        week_stats: dict = {}
        for back in range(35, 0, -1):
            d = TODAY - timedelta(days=back)
            if d.isoweekday() == 7 and pidx != 2:
                continue
            ws = d - timedelta(days=d.weekday())
            wk = week_stats.setdefault(ws, {"planned": 0, "done": 0, "best": 0.0, "pain": []})
            wk["planned"] += 1
            missed = rnd.random() > adherence or (pidx == 2 and back < 6)
            if missed:
                continue
            frac = (35 - back) / 34
            if pidx == 1:  # worsening in the last ten days
                base = a0 + (6 * frac if back > 10 else 6 - (10 - back) * 2.6)
            else:
                base = a0 + (a1 - a0) * frac
            ps = 2 if pain != "high_last" else 3
            ps = max(0, min(10, ps + rnd.choice([-1, 0, 0, 1])))
            status = "completed"
            if pain == "high_last" and back == 1:
                ps, status = 8, "partial"
            started = datetime.combine(d, time(8, 40 + rnd.randint(0, 15)), tzinfo=timezone.utc)
            sess = ins(db, """insert into physio.session (programme_id, started_at, ended_at, status, pain_score, difficulty, synced_at)
                              values (:p,:s,:e,:st,:pain,:dif,:sy)""", p=prog, s=started, e=started + timedelta(minutes=18 if status == "completed" else 9),
                       st=status, pain=ps, dif="hard" if ps >= 6 else rnd.choice(["easy", "ok", "ok"]), sy=started + timedelta(minutes=25))
            last_session = sess
            wk["done"] += 1
            wk["pain"].append(ps)
            for pe, key, target in pes:
                if status == "partial" and key != pes[0][1]:
                    continue
                n_sets = 3 if pe == pes[0][0] else 2
                if status == "partial":
                    n_sets = 2
                for set_no in range(1, n_sets + 1):
                    reps = 10 if not (status == "partial" and set_no == 2) else 4
                    ss = ins(db, "insert into physio.session_set (session_id, programme_exercise_id, set_no, repetitions_done, rest_seconds) values (:s,:p,:n,:r,45)",
                             s=sess, p=pe, n=set_no, r=reps)
                    for r in range(1, reps + 1):
                        offset = 0 if key == pes[0][1] else -18
                        ang = round(base + offset + rnd.uniform(-5, 4) - (r * .25), 1)
                        ok = rnd.random() > .08
                        side = "left" if pidx in (1, 6) else "right"
                        run(db, """insert into physio.repetition (session_set_id, rep_no, side, peak_angle, hold_ms, within_limits, cue_key)
                                   values (:s,:n,:side,:a,:h,:ok,:c)""", s=ss, n=r, side=side, a=ang if ok else None,
                            h=rnd.randint(2500, 5200), ok=ok, c=rnd.choice(["bend_more", "hold", None, None, "slow_down"]) if ok else None)
                        if key == pes[0][1] and ok:
                            wk["best"] = max(wk["best"], ang)
        for ws, wk in sorted(week_stats.items()):
            run(db, """insert into physio.weekly_progress (programme_id, week_start, sessions_planned, sessions_done, best_angle, average_pain)
                       values (:p,:w,:pl,:d,:b,:ap)""", p=prog, w=ws, pl=wk["planned"], d=wk["done"], b=wk["best"] or None,
                ap=round(sum(wk["pain"]) / len(wk["pain"]), 1) if wk["pain"] else None)
        run(db, "insert into physio.therapist_note (programme_id, author_user_id, body, created_at) values (:p,:u,:b,:t)",
            p=prog, u=debjani, b="Reviewed week 4. Bend improving steadily; keep the same targets.", t=NOW - timedelta(days=9))

        # Tasks
        if pain == "high_last":
            run(db, """insert into core.task (org_id, module, kind, title, detail, priority, patient_id, subject_table, subject_id, assigned_to_user_id, assigned_role_id, due_at)
                       values (:o,'physio','high_pain','High pain after session','Pain 8 of 10, session ended early','urgent',:p,'physio.session',:s,:u,:r,:d)""",
                o=org, p=pid, s=last_session, u=debjani, r=ctx["roles"]["physiotherapist"], d=NOW + timedelta(hours=6))
            run(db, """insert into physio.patient_message (programme_id, from_user_id, body, body_bn, sent_at) values (:p,:u,:b,:bn,:t)""",
                p=prog, u=debjani, b="Well done this week. I have lowered the knee bend target to [ANGLE] for now and paused heel slides. Call the clinic if the pain stays above 6.",
                bn="এই সপ্তাহে খুব ভালো করেছেন। হাঁটু ভাঁজের লক্ষ্য আপাতত [ANGLE]-এ নামিয়েছি এবং গোড়ালি টেনে আনা বন্ধ রেখেছি। ব্যথা ৬-এর বেশি থাকলে ক্লিনিকে ফোন করুন।",
                t=NOW - timedelta(hours=3))
            run(db, """insert into physio.patient_message (programme_id, from_user_id, body, body_bn, sent_at, read_at) values (:p,:u,:b,:bn,:t,:t)""",
                p=prog, u=debjani, b="Your new programme is on your phone.", bn="আপনার নতুন ব্যায়াম ফোনে পাঠানো হয়েছে।", t=NOW - timedelta(days=35))
        if pidx == 1:
            run(db, """insert into core.task (org_id, module, kind, title, detail, priority, patient_id, subject_table, subject_id, assigned_to_user_id, assigned_role_id, due_at)
                       values (:o,'physio','range_drop','Drop in range of motion','Arm raise down 20° over 10 days','high',:p,'physio.programme',:s,:u,:r,:d)""",
                o=org, p=pid, s=prog, u=debjani, r=ctx["roles"]["physiotherapist"], d=NOW + timedelta(days=1))
        if pidx == 2:
            run(db, """insert into core.task (org_id, module, kind, title, detail, priority, patient_id, subject_table, subject_id, assigned_to_user_id, assigned_role_id, due_at)
                       values (:o,'physio','missed_sessions','Missed sessions','No session for 5 days','high',:p,'physio.programme',:s,:u,:r,:d)""",
                o=org, p=pid, s=prog, u=debjani, r=ctx["roles"]["physiotherapist"], d=NOW + timedelta(days=1))
        if pidx == 3:
            run(db, """insert into core.task (org_id, module, kind, title, detail, priority, status, patient_id, subject_table, subject_id, assigned_to_user_id, closed_at, closed_by_user_id, outcome)
                       values (:o,'physio','high_pain','High pain after session','Pain 6 of 10','normal','done',:p,'physio.programme',:s,:u,:c,:u,'Called. Pain settled with rest.')""",
                o=org, p=pid, s=prog, u=debjani, c=NOW - timedelta(days=12))

    # A new programme with no sessions yet.
    pid = pts[4]
    run(db, """insert into physio.programme (org_id, patient_id, prescribed_by_user_id, condition, starts_on, status, note)
               values (:o,:p,:u,'Ankle sprain, right',:s,'active','Start gently.')""", o=org, p=pid, u=debjani, s=TODAY)
    prog = scalar(db, "select id from physio.programme where patient_id=:p", p=pid)
    for pos, key in enumerate(["heel_slide", "straight_leg_raise"]):
        run(db, """insert into physio.programme_exercise (programme_id, exercise_id, position, sets, repetitions, hold_seconds, target_angle, side)
                   values (:p,:e,:pos,2,10,3,:t,'right')""", p=prog, e=ex[key]["id"], pos=pos + 1, t=ex[key]["lim"][2])
