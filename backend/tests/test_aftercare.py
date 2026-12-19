"""Aftercare API: queue, red-flag task, enrolment, scripts, follow-ups, results, settings and the patient app."""
from datetime import date, timedelta

from .conftest import login

COORD = "9000000008"   # Rina Banerjee, care coordinator
HEAD = "9000000009"    # Sr. Anjali Sen, nursing head
PATIENT = "9100000001"  # Mitali Das
FAMILY = "9100000002"  # Ritwik Das


def test_summary_and_queue_order(client):
    h = login(client, COORD)
    s = client.get("/api/aftercare/summary", headers=h).json()
    assert {"red_flags", "unclear", "routine", "calls_today"} <= s.keys()
    qd = client.get("/api/aftercare/queue", headers=h).json()
    kinds = [i["kind"] for i in qd["items"]]
    order = {"red_flag": 0, "unclear_reply": 1, "routine": 2}
    assert kinds == sorted(kinds, key=lambda k: order.get(k, 9)), "red flags first, then unclear, then routine"
    assert qd["counts"]["all"] == len(qd["items"])
    only = client.get("/api/aftercare/queue?kind=unclear_reply", headers=h).json()["items"]
    assert all(i["kind"] == "unclear_reply" for i in only)


def test_patient_cannot_open_staff_queue(client):
    assert client.get("/api/aftercare/queue", headers=login(client, PATIENT)).status_code == 403


def test_red_flag_task_detail_and_close(client):
    h = login(client, COORD)
    items = client.get("/api/aftercare/queue?kind=red_flag", headers=h).json()["items"]
    assert items, "seed has open red flags"
    t = client.get(f"/api/aftercare/tasks/{items[-1]['task_id']}", headers=h).json()
    assert t["flagged_answer_id"] and t["call_detail"]["answers"]
    flagged = next(a for a in t["call_detail"]["answers"] if a["id"] == t["flagged_answer_id"])
    assert flagged["is_red_flag"] and flagged["heard"]
    assert client.post(f"/api/aftercare/tasks/{t['task_id']}/call-back", headers=h).json()["status"] == "in_progress"
    bad = client.post(f"/api/aftercare/tasks/{t['task_id']}/outcome", headers=h, json={"spoke_to": "patient"})
    assert bad.status_code == 422
    r = client.post(f"/api/aftercare/tasks/{t['task_id']}/outcome", headers=h,
                    json={"spoke_to": "family", "advice": "emergency_now", "note": "Daughter bringing him in", "send_to_consultant": True})
    assert r.status_code == 200 and r.json()["outcome"] == "admitted"
    again = client.get(f"/api/aftercare/tasks/{t['task_id']}", headers=h).json()
    assert again["status"] == "done" and again["red_flag"]["closed_by"] == "Rina Banerjee"
    assert client.post(f"/api/aftercare/tasks/{t['task_id']}/outcome", headers=h, json={"spoke_to": "no_answer"}).status_code == 409


def test_todays_calls_states(client):
    h = login(client, COORD)
    d = client.get("/api/aftercare/calls/today", headers=h).json()
    states = {i["state"] for i in d["items"]}
    assert {"reached", "to_call", "no_answer"} <= states
    assert "connected" in d["line"]


def test_record_and_pause(client):
    h = login(client, COORD)
    call = client.get("/api/aftercare/calls/today", headers=h).json()["items"][0]
    rec = client.get(f"/api/aftercare/enrolments/{call['enrolment_id']}", headers=h).json()
    assert rec["calls"] and rec["patient"]["name"]
    r = client.post(f"/api/aftercare/enrolments/{rec['id']}/pause", headers=h, json={"paused": True}).json()
    assert r["paused"] is True
    client.post(f"/api/aftercare/enrolments/{rec['id']}/pause", headers=h, json={"paused": False})


def test_enrol_at_discharge(client):
    h = login(client, COORD)
    cands = client.get("/api/aftercare/enrol/candidates", headers=h).json()
    protos = client.get("/api/aftercare/protocols", headers=h).json()
    assert cands and protos
    body = {"encounter_id": cands[0]["encounter_id"], "language": "bn", "phone": "[PHONE]", "protocol_id": protos[0]["id"],
            "best_time": "morning", "follow_up_on": str(date.today() + timedelta(days=10))}
    assert client.post("/api/aftercare/enrolments", headers=h, json=body).status_code == 422  # no consent
    body["consent"] = {"given_by": "patient", "method": "spoken", "language": "bn"}
    r = client.post("/api/aftercare/enrolments", headers=h, json=body).json()
    assert [s["day"] for s in r["schedule"]] == protos[0]["call_days"]
    assert client.post("/api/aftercare/enrolments", headers=h, json=body).status_code == 409


def test_scripts_compare_edit_and_sign_off(client):
    h = login(client, HEAD)
    lst = client.get("/api/aftercare/scripts?filter=waiting", headers=h).json()["items"]
    if not lst:  # already signed off in an earlier run
        return
    s = client.get(f"/api/aftercare/scripts/{lst[0]['id']}", headers=h).json()
    changes = {x["key"]: x.get("change") for x in s["questions"]}
    assert "new" in changes.values() and "changed" in changes.values()
    qid = next(x["id"] for x in s["questions"] if x["change"] == "new")
    qd = client.get(f"/api/aftercare/questions/{qid}", headers=h).json()
    assert qd["translations"]["hi"]["state"] == "drafted"
    test = client.post(f"/api/aftercare/questions/{qid}/test-reply", headers=h, json={"text": "হ্যাঁ, পা ফুলে আছে"}).json()
    assert test["result"] == "red_flag"
    nomatch = client.post(f"/api/aftercare/questions/{qid}/test-reply", headers=h, json={"text": "hmm"}).json()
    assert nomatch["result"] == "no_match"
    answers = [{k: a[k] for k in ("id", "key", "label_en", "label_bn", "label_hi", "is_red_flag", "then_action")} for a in qd["answers"]]
    put = client.put(f"/api/aftercare/questions/{qid}", headers=h, json={"text_en": qd["text_en"], "text_bn": qd["text_bn"],
                     "text_hi": qd["translations"]["hi"]["text"], "answers": answers, "reason": ""})
    assert put.status_code == 422
    put = client.put(f"/api/aftercare/questions/{qid}", headers=h, json={"text_en": qd["text_en"], "text_bn": qd["text_bn"],
                     "text_hi": qd["translations"]["hi"]["text"], "answers": answers, "reason": "Hindi checked"})
    assert put.status_code == 200 and put.json()["translations"]["hi"]["state"] == "checked"
    coord = login(client, COORD)
    assert client.post(f"/api/aftercare/scripts/{s['id']}/versions/{s['version']['id']}/sign-off", headers=coord).status_code == 403
    r = client.post(f"/api/aftercare/scripts/{s['id']}/versions/{s['version']['id']}/sign-off", headers=h)
    assert r.status_code == 200 and r.json()["signed_by"] == "Sr. Anjali Sen"


def test_follow_ups_and_book(client):
    h = login(client, COORD)
    d = client.get("/api/aftercare/follow-ups", headers=h).json()
    assert {"missed", "to_book", "confirmed"} <= d["counts"].keys()
    tb = client.get("/api/aftercare/follow-ups?state=to_book", headers=h).json()["items"]
    if tb:
        r = client.post(f"/api/aftercare/follow-ups/{tb[0]['id']}/book", headers=h, json={"due_on": str(date.today() + timedelta(days=3))})
        assert r.json()["status"] == "confirmed"


def test_results_and_csv(client):
    h = login(client, COORD)
    r = client.get("/api/aftercare/results?days=30", headers=h).json()
    assert r["reach_by_condition"] and r["lowest_reach"]
    csv = client.get("/api/aftercare/results.csv", headers=h)
    assert csv.status_code == 200 and "Condition" in csv.text


def test_settings_line_and_save(client):
    h = login(client, COORD)
    s = client.get("/api/aftercare/settings", headers=h).json()
    assert s["line"]["connected"] is False and s["line"]["steps"]
    assert client.post("/api/aftercare/settings/test-line", headers=h).json()["ok"] is False
    body = {k: s[k] for k in ("days", "start", "end", "retry_wait_min", "max_retries", "after_last_try", "caller_number", "emergency_number")}
    bad = {**body, "start": "20:00"}
    assert client.put("/api/aftercare/settings", headers=h, json=bad).status_code == 422
    assert client.put("/api/aftercare/settings", headers=h, json=body).status_code == 200


def test_patient_checkin_plan_and_missed_call(client):
    h = login(client, PATIENT)
    c = client.get("/api/aftercare/me/checkin?lang=bn", headers=h).json()
    assert c["call_id"] and c["questions"][0]["text"]
    for qn in c["questions"]:
        pref = ["yes", "no"] if qn["key"] in ("feeding", "visit", "walk") else ["no", "yes_all", "yes"]
        safe = next(a for k in pref for a in qn["answers"] if a["key"] == k)
        r = client.post(f"/api/aftercare/me/checkin/{c['call_id']}/answer", headers=h, json={"question_id": qn["id"], "answer_id": safe["id"]})
        assert r.status_code == 200
    done = client.get(f"/api/aftercare/me/checkin/{c['call_id']}/done", headers=h).json()
    assert done["all_received"] is True
    plan = client.get("/api/aftercare/me/plan", headers=h).json()
    assert plan["medicines"] and plan["warning_signs"] and plan["emergency_number"]
    assert client.post("/api/aftercare/me/plan/medicines/night/taken", headers=h).json()["status"] == "taken"
    fam = login(client, FAMILY)
    m = client.get("/api/aftercare/me/missed-call", headers=fam).json()
    assert m["slots"]
    if m["call"]:
        assert client.post("/api/aftercare/me/missed-call", headers=fam, json={"call_id": m["call"]["id"], "slot": "evening"}).json()["ok"]


def test_app_callbacks(client):
    h = login(client, COORD)
    d = client.get("/api/aftercare/app/callbacks?view=to_call", headers=h).json()
    assert "counts" in d and "items" in d
