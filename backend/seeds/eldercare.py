"""Elder Care sample data: nine monitored homes in Kolkata covering every state (possible fall in progress, check-in,
all well, paused by the resident, offline, learning, being installed), rooms and sensors (one low battery, one
offline), a day of room activity, medicine reminders, people to alert with a night gap, past alerts marked Real/False
or not yet marked, sixty days of daily summaries and consent with pause history. Limits stay [LIMIT].
"""
import json
import random
from datetime import date, datetime, time, timedelta, timezone

from app.db import run, scalar

NOW = datetime.now(timezone.utc)
TODAY = NOW.date()

ROOMS = [("Bedroom", "bedroom"), ("Bathroom", "bathroom"), ("Kitchen", "kitchen"), ("Living room", "living"), ("Front door", "entrance")]
SENSORS = [("Bedroom", "radar_fall"), ("Bedroom", "help_button"), ("Bathroom", "radar_fall"), ("Kitchen", "motion"),
           ("Living room", "motion"), ("Living room", "speaker"), ("Front door", "door")]
# key, patient index or new name, address, state, family-linked (core links Ritwik Das to Mitali and Gopal)
HOMES = [
    ("gopal", 5, "14 Rashbehari Avenue, Ballygunge", "alert", True),
    ("bimal", 9, "7B Lake Gardens", "check_in", False),
    ("mitali", 0, "22 Jodhpur Park", "all_well", True),
    ("rekha", 6, "3 Hindustan Park", "all_well", False),
    ("shefali", 10, "55 Southern Avenue", "paused", False),
    ("haripada", 1, "9 Golf Green", "offline", False),
    ("kamala", "Kamala Chatterjee", "18 Bondel Road", "learning", False),
    ("tapas", 11, "41 Salt Lake, Sector 2", "all_well", False),
    ("nirmala", "Nirmala Basu", "6 Dover Lane", "installing", False),
]
MEDS = [("Blood pressure tablet", "08:00"), ("Sugar tablet", "13:30"), ("Calcium and vitamin D", "21:00")]


def ins(db, sql, **p):
    return scalar(db, sql + " returning id", **p)


def dt(d: date, hh: int, mm: int = 0) -> datetime:
    return datetime.combine(d, time(hh, mm), tzinfo=timezone.utc)


IST = timezone(timedelta(hours=5, minutes=30))
# When each kind of alert tends to happen, in local (IST) hours: falls early morning and at night, no movement late morning.
ALERT_HOURS = {"possible_fall": [5, 6, 6, 7, 21, 22, 23, 1, 3], "inactivity": [9, 10, 11, 14, 15, 16],
               "help_request": [8, 12, 13, 18, 19, 20], "missed_routine": [8, 9, 13, 21]}
NOTES = {
    ("possible_fall", "real"): ["Slipped in bathroom, son visited, no injury", "Fell getting out of bed, bruised knee, doctor informed",
                                "Sat down hard in kitchen, neighbour helped her up"],
    ("possible_fall", "false"): ["Dropped a towel near the radar", "Sat on the bathroom floor to wash clothes", "Grandchild playing on the floor"],
    ("inactivity", "real"): ["Felt dizzy and stayed in bed, family took her to OPD"],
    ("inactivity", "false"): ["Out at the temple with family", "Long afternoon nap in the living room chair", "Visiting daughter, forgot to press away"],
    ("help_request", "real"): ["Chest discomfort, ambulance called, admitted for observation", "Could not reach medicines on top shelf"],
    ("help_request", "false"): ["Pressed by mistake while dusting", "Testing the button after the installer visit"],
    ("missed_routine", "false"): ["Ate late after a power cut"],
}


def past_alerts(arnd: random.Random, key: str) -> list[tuple]:
    """A realistic, home-specific history: a few alerts on different days and at different times over 60 days."""
    busy = key in ("gopal", "bimal", "rekha", "tapas")
    backs = sorted(arnd.sample(range(3, 59), arnd.randint(4, 6) if busy else arnd.randint(1, 3)), reverse=True)
    out = []
    for i, back in enumerate(backs):
        kind = arnd.choices(["possible_fall", "inactivity", "help_request", "missed_routine"], weights=[4, 3, 2, 1])[0]
        latest = i == len(backs) - 1
        if busy and latest:
            kind, outcome = "possible_fall", None  # most recent alert still to be marked Real or False
        elif back <= 6 and arnd.random() < 0.5:
            outcome = None
        else:
            outcome = arnd.choices(["real", "false", "unknown"], weights=[3, 6, 1])[0]
        if key == "bimal" and i < 2:
            kind, outcome = "inactivity", "false"  # repeated false "no movement" alerts suggest a limit review
        local = datetime.combine(TODAY - timedelta(days=back), time(arnd.choice(ALERT_HOURS[kind]), arnd.randint(0, 59)), tzinfo=IST)
        vc = ("asked_for_help" if outcome == "real" and arnd.random() < 0.6 else "no_reply") if outcome == "real" else \
             arnd.choice(["replied_ok", "replied_ok", "no_reply"])
        answer_min = arnd.randint(2, 6) if outcome == "real" else arnd.randint(3, 25)
        out.append((back, local.astimezone(timezone.utc), kind, outcome, vc, answer_min, answer_min + arnd.randint(15, 95)))
    return out


def past_note(arnd: random.Random, kind: str, outcome: str | None) -> str | None:
    if outcome in (None, "unknown"):
        return None if outcome is None else "Family could not say what happened"
    return arnd.choice(NOTES.get((kind, outcome), ["Checked by the family"]))


def seed(db, ctx: dict) -> None:
    rnd = random.Random(7)
    org, u, pts = ctx["org"], ctx["users"], ctx["patients"]
    family = u["family"]
    agency = u["agency"]
    ctx["homes"] = {}
    for key, who, address, state, linked in HOMES:
        if isinstance(who, str):
            pid = ins(db, """insert into core.patient (org_id, mrn, full_name, date_of_birth, sex, phone, preferred_language)
                             values (:o,:m,:n,:d,'female',:p,'bn')""", o=org, m=f"MH-EC{len(ctx['homes']):03d}", n=who,
                      d=date(1943, 6, 2) if key == "kamala" else date(1947, 2, 19), p=f"910000050{len(ctx['homes'])}")
        else:
            pid = pts[who]
        installing = state == "installing"
        learning = state == "learning"
        installed_at = NOW - timedelta(days=9 if learning else (0 if installing else 120 + rnd.randint(0, 90)))
        consent = None
        if not installing:
            consent = ins(db, """insert into core.consent (org_id, patient_id, purpose, given_by, method, language, wording_shown, given_at, recorded_by_user_id)
                  values (:o,:p,'eldercare_monitoring','patient','spoken','bn',:w,:t,:u)""", o=org, p=pid,
                          w="ঘরে সেন্সর থাকবে, কোনো ক্যামেরা নয়। পড়ে গেলে পরিবারকে জানানো হবে। আমি যে কোনো সময় বন্ধ করতে পারি।",
                          t=installed_at, u=u["installer"])
        db_status = {"alert": "alert", "check_in": "active", "all_well": "active", "paused": "paused", "offline": "offline",
                     "learning": "learning", "installing": "learning"}[state]
        home = ins(db, """insert into eldercare.home (org_id, resident_patient_id, address_line, city, status, installed_at, installed_by_user_id, baseline_ready_at, consent_id)
                          values (:o,:p,:a,'Kolkata',:s,:i,:u,:b,:c)""", o=org, p=pid, a=address, s=db_status,
                   i=None if installing else installed_at, u=u["installer"], b=None if (learning or installing) else installed_at + timedelta(days=14), c=consent)
        ctx["homes"][key] = home

        rooms = {name: ins(db, "insert into eldercare.room (home_id, name, kind) values (:h,:n,:k)", h=home, n=name, k=kind) for name, kind in ROOMS}
        box = ins(db, """insert into eldercare.edge_box (home_id, serial_no, firmware, sim_number, status, last_seen_at)
                         values (:h,:s,'2.4.1',:sim,:st,:ls)""", h=home, s=f"EHB-{1000 + len(ctx['homes'])}", sim=f"98300{rnd.randint(10000, 99999)}",
                  st="offline" if state == "offline" else "online", ls=NOW - (timedelta(hours=2, minutes=10) if state == "offline" else timedelta(minutes=1)))
        sensors = {}
        for i, (room, kind) in enumerate(SENSORS):
            if installing and i >= 7:
                continue
            status, batt, last = "ok", rnd.randint(62, 98), NOW - timedelta(minutes=rnd.randint(1, 9))
            if key == "tapas" and kind == "door":
                status, batt = "low_battery", 9
            if key == "gopal" and kind == "help_button":
                status, batt = "low_battery", 14
            if key == "bimal" and room == "Kitchen":
                status, last = "offline", NOW - timedelta(hours=7)
            if state == "offline":
                last = NOW - timedelta(hours=2, minutes=10)
            sid = ins(db, """insert into eldercare.sensor (home_id, room_id, edge_box_id, kind, serial_no, battery_pct, signal_pct, status, last_seen_at)
                             values (:h,:r,:b,:k,:s,:bat,:sig,:st,:ls)""", h=home, r=rooms[room], b=box, k=kind, s=f"S{kind[:2].upper()}-{rnd.randint(1000, 9999)}",
                      bat=None if kind == "speaker" else batt, sig=rnd.randint(55, 96) if status != "offline" else 0, st=status, ls=last)
            sensors[(room, kind)] = sid
            if not installing or i < 3:
                run(db, "insert into eldercare.sensor_test (sensor_id, tested_at, passed, tested_by_user_id) values (:s,:t,true,:u)",
                    s=sid, t=installed_at if not installing else NOW - timedelta(minutes=40 - i * 8), u=u["installer"])

        # Install checklist
        for step in ("rooms", "pair_sensors", "test_sensors", "consent", "contacts"):
            done = not installing or step in ("rooms", "pair_sensors")
            run(db, """insert into eldercare.install_step (home_id, step_key, status, done_by_user_id, done_at)
                       values (:h,:k,:s,:u,:t)""", h=home, k=step, s="done" if done else "todo", u=u["installer"] if done else None,
                t=(installed_at if not installing else NOW - timedelta(hours=1)) if done else None)
        if installing:
            continue

        # Routine baseline + limits (placeholders shown in UI; numbers here are sample internals)
        if not learning:
            run(db, """insert into eldercare.routine_baseline (home_id, usual_wake, usual_sleep, quiet_periods, inactivity_limit_min, sensitivity, set_by_user_id)
                       values (:h,'06:15','22:00',cast(:q as jsonb),120,'normal',:u)""", h=home,
                q=json.dumps([{"from": "13:30", "to": "15:30", "label": "Afternoon rest"}]), u=agency)

        # Contacts (care desk always last)
        contacts = []
        people = [("Ritwik Das" if linked else ["Arnab Sarkar", "Sumit Paul", "Rohan Dey", "Abhijit Chatterjee", "Kunal Majumdar"][len(ctx["homes"]) % 5], "Son", "98300 11223", ["app", "call"], {"from": "07:00", "to": "23:00"}, family if linked else None),
                  ("Sutapa Mitra", "Daughter", "98310 44556", ["app", "call", "sms"], {"from": "08:00", "to": "22:00"}, None),
                  ("Mr. Halder", "Neighbour", "98315 77889", ["call"], {"from": "09:00", "to": "21:00"}, None),
                  ("Meghna care desk", "Care agency", "033 4000 1234", ["call", "sms"], {"from": "00:00", "to": "23:59"}, agency)]
        for pos, (name, rel, phone, reach, hours, uid) in enumerate(people, start=1):
            contacts.append(ins(db, """insert into eldercare.contact (home_id, user_id, full_name, relation, phone, position, reach_by, available_hours)
                                      values (:h,:u,:n,:r,:p,:pos,:rb,cast(:ah as jsonb))""", h=home, u=uid, n=name, r=rel, p=phone, pos=pos,
                                   rb=reach, ah=json.dumps(hours)))

        # Medicines + 7 days of reminder events
        for label, tod in MEDS:
            mr = ins(db, "insert into eldercare.medicine_reminder (home_id, label, time_of_day) values (:h,:l,:t)", h=home, l=label, t=tod)
            hh, mm = map(int, tod.split(":"))
            for back in range(7, -1, -1):
                d = TODAY - timedelta(days=back)
                due = dt(d, hh, mm)
                if due > NOW and back == 0:
                    run(db, "insert into eldercare.reminder_event (medicine_reminder_id, due_at, status) values (:m,:d,'pending')", m=mr, d=due)
                    continue
                missed = (back in (2, 5) and label.startswith("Sugar")) or (key == "bimal" and back == 0)
                run(db, """insert into eldercare.reminder_event (medicine_reminder_id, due_at, confirmed_at, confirmed_by, status)
                           values (:m,:d,:c,:by,:s)""", m=mr, d=due, c=None if missed else due + timedelta(minutes=rnd.randint(2, 20)),
                    by=None if missed else rnd.choice(["voice", "button"]), s="missed" if missed else "taken")

        # Sensor events: yesterday and today, room activity by hour
        for back in (1, 0):
            d = TODAY - timedelta(days=back)
            last_hour = NOW.hour if back == 0 else 23
            if state == "offline" and back == 0:
                last_hour = max(0, NOW.hour - 3)
            for hh in range(0, last_hour + 1):
                if state == "paused" and back == 0 and hh >= NOW.hour - 3:
                    break
                if hh < 6 or hh >= 22:
                    plan = [("Bedroom", "presence")] + ([("Bathroom", "motion")] if hh in (2, 4) else [])
                else:
                    plan = [(rnd.choice(["Kitchen", "Living room", "Living room", "Bedroom"]), "motion") for _ in range(rnd.randint(2, 5))]
                    if hh in (7, 13, 19):
                        plan.append(("Bathroom", "motion"))
                    if hh in (10, 17):
                        plan += [("Front door", "door_open"), ("Front door", "door_close")]
                for room, kind in plan:
                    sk = "door" if room == "Front door" else ("radar_fall" if room in ("Bathroom",) or kind == "presence" else "motion")
                    sid = sensors.get((room, sk)) or sensors.get((room, "radar_fall"))
                    t = dt(d, hh, rnd.randint(0, 59))
                    if t > NOW - timedelta(minutes=12):
                        t = NOW - timedelta(minutes=rnd.randint(12, 40))
                    run(db, "insert into eldercare.sensor_event (home_id, sensor_id, occurred_at, kind) values (:h,:s,:t,:k)",
                        h=home, s=sid, t=t, k=kind)

        # Past alerts for this home (used by the daily summaries and the alert history below)
        arnd = random.Random(f"eldercare-alerts-{key}")
        past = [] if learning else past_alerts(arnd, key)

        # Daily summaries, 60 days
        days = 9 if learning else 60
        for back in range(days, 0, -1):
            d = TODAY - timedelta(days=back)
            sleep = round(rnd.uniform(5.6, 7.8) - (1.2 if key == "gopal" and back < 8 else 0), 1)
            missed = 1 if back in (2, 5) else 0
            run(db, """insert into eldercare.daily_summary (home_id, day, active_minutes, sleep_hours, reminders_taken, reminders_missed, alerts_count, summary_bn, summary_en)
                       values (:h,:d,:a,:s,:t,:m,:al,:bn,:en)""", h=home, d=d, a=rnd.randint(150, 260), s=sleep, t=3 - missed, m=missed,
                al=sum(1 for a in past if a[0] == back), bn="মা স্বাভাবিকভাবে চলাফেরা করেছেন। ঘুম ভালো হয়েছে।",
                en="Up and moving as usual. Slept well." if sleep > 6 else "Up and moving as usual. Sleep was shorter than usual.")

        # Past alerts (closed): marked Real/False or not yet marked, spread over the last 60 days
        for back, raised, kind, outcome, vc, answer_min, close_min in past:
            al = ins(db, """insert into eldercare.alert (org_id, home_id, kind, raised_at, voice_check, status, outcome, outcome_note, closed_by_user_id, closed_at)
                            values (:o,:h,:k,:r,:v,'closed',:out,:n,:u,:c)""", o=org, h=home, k=kind, r=raised,
                     v=vc, out=outcome, n=past_note(arnd, kind, outcome), u=agency, c=raised + timedelta(minutes=close_min))
            run(db, "insert into eldercare.alert_step (alert_id, step_no, contact_id, channel, sent_at, responded_at, response) values (:a,1,:c,'app',:s,:r,'acknowledged')",
                a=al, c=contacts[0], s=raised + timedelta(seconds=50), r=raised + timedelta(minutes=answer_min))

        # Open alerts
        if state == "alert":
            ev = scalar(db, "insert into eldercare.sensor_event (home_id, sensor_id, occurred_at, kind, value) values (:h,:s,:t,'fall_suspected',cast(:v as jsonb)) returning id",
                        h=home, s=sensors[("Bathroom", "radar_fall")], t=NOW - timedelta(minutes=9),
                        v=json.dumps({"height_drop": "floor level", "still_seconds": 75, "room": "Bathroom"}))
            al = ins(db, """insert into eldercare.alert (org_id, home_id, kind, raised_at, trigger_event_id, voice_check, status)
                            values (:o,:h,'possible_fall',:r,:e,'no_reply','open')""", o=org, h=home, r=NOW - timedelta(minutes=8), e=ev)
            run(db, "insert into eldercare.alert_step (alert_id, step_no, contact_id, channel, sent_at, responded_at, response) values (:a,1,:c,'app',:s,:r,'no_response')",
                a=al, c=contacts[0], s=NOW - timedelta(minutes=8), r=NOW - timedelta(minutes=5))
            run(db, "insert into eldercare.alert_step (alert_id, step_no, contact_id, channel, sent_at) values (:a,2,:c,'call',:s)",
                a=al, c=contacts[1], s=NOW - timedelta(minutes=4))
            run(db, """insert into core.task (org_id, module, kind, title, detail, priority, patient_id, subject_table, subject_id, assigned_role_id, due_at)
                       values (:o,'eldercare','open_alert','Possible fall at 14 Rashbehari Avenue','No reply to the spoken check','urgent',:p,'eldercare.alert',:a,:r,:d)""",
                o=org, p=pid, a=al, r=ctx["roles"]["care_agency_coordinator"], d=NOW + timedelta(minutes=10))
            ctx["eldercare_alert"] = al
        if state == "check_in":
            al = ins(db, """insert into eldercare.alert (org_id, home_id, kind, raised_at, voice_check, status)
                            values (:o,:h,'missed_routine',:r,'not_done','open')""", o=org, h=home, r=NOW - timedelta(minutes=35))
            run(db, "insert into eldercare.alert_step (alert_id, step_no, contact_id, channel, sent_at) values (:a,1,:c,'app',:s)",
                a=al, c=contacts[0], s=NOW - timedelta(minutes=34))
            run(db, """insert into core.task (org_id, module, kind, title, detail, priority, patient_id, subject_table, subject_id, assigned_role_id, due_at)
                       values (:o,'eldercare','check_in','Check in: morning medicine missed','7B Lake Gardens','high',:p,'eldercare.alert',:a,:r,:d)""",
                o=org, p=pid, a=al, r=ctx["roles"]["care_agency_coordinator"], d=NOW + timedelta(hours=1))
        if state == "offline":
            run(db, """insert into eldercare.alert (org_id, home_id, kind, raised_at, voice_check, status) values (:o,:h,'device_offline',:r,'not_done','open')""",
                o=org, h=home, r=NOW - timedelta(hours=2))
            run(db, """insert into core.task (org_id, module, kind, title, detail, priority, patient_id, subject_table, subject_id, assigned_role_id, due_at)
                       values (:o,'eldercare','home_offline','Home box offline','9 Golf Green, SMS fallback on','high',:p,'eldercare.home',:h,:r,:d)""",
                o=org, p=pid, h=home, r=ctx["roles"]["care_agency_coordinator"], d=NOW + timedelta(hours=2))

        # Pauses
        if key == "shefali":
            run(db, "insert into eldercare.pause (home_id, paused_by, started_at, ends_at, reason) values (:h,'resident',:s,:e,'Daughter visiting')",
                h=home, s=NOW - timedelta(hours=3), e=NOW + timedelta(hours=5))
            for back, hrs, early in [(12, 4, False), (30, 6, True), (47, 3, False)]:
                run(db, "insert into eldercare.pause (home_id, paused_by, started_at, ends_at, reason) values (:h,'resident',:s,:e,:r)",
                    h=home, s=dt(TODAY - timedelta(days=back), 11), e=dt(TODAY - timedelta(days=back), 11 + (hrs // 2 if early else hrs)),
                    r="Ended early by her" if early else "Prayer at home")
        elif not learning:
            run(db, "insert into eldercare.pause (home_id, paused_by, started_at, ends_at, reason) values (:h,'resident',:s,:e,'Guests at home')",
                h=home, s=dt(TODAY - timedelta(days=20), 17), e=dt(TODAY - timedelta(days=20), 21))

    for kind, title, pri in [("low_battery", "Door sensor battery low, 41 Salt Lake", "normal"),
                             ("alert_review", "Mark past alerts Real or False", "normal"),
                             ("install", "Finish install at 6 Dover Lane", "normal")]:
        run(db, """insert into core.task (org_id, module, kind, title, priority, assigned_role_id, due_at) values (:o,'eldercare',:k,:t,:p,:r,:d)""",
            o=org, k=kind, t=title, p=pri, r=ctx["roles"]["care_agency_coordinator" if kind != "install" else "installer"], d=NOW + timedelta(days=1))
