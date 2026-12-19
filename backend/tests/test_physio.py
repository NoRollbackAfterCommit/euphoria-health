import pytest

from app.db import engine, q, run

from .conftest import login


@pytest.fixture(scope="module", autouse=True)
def fresh_state():
    """Put the sample cases back in their seeded state so the tests can run again without a reseed."""
    with engine.begin() as db:
        run(db, """update physio.exercise_setting set angle_min=null, angle_max=null, default_target_angle=null, default_hold_seconds=null
                   where exercise_id in (select id from physio.exercise where key in ('hip_side_lift','elbow_bend'))""")
        run(db, "update physio.clinic_setting set languages='{bn,en,hi}'")
        mit = q(db, """select pr.id from physio.programme pr join core.patient p on p.id=pr.patient_id where p.full_name='Mitali Das'""")
        for m in mit:
            run(db, "delete from physio.session where programme_id=:p and started_at::date = current_date", p=m["id"])
            run(db, "delete from physio.patient_message where programme_id=:p and body like 'Your programme has been updated%'", p=m["id"])
            run(db, "update physio.patient_message set read_at=null where programme_id=:p and body like 'Well done this week%'", p=m["id"])
            pes = q(db, """select pe.id, e.key from physio.programme_exercise pe join physio.exercise e on e.id=pe.exercise_id
                           where pe.programme_id=:p""", p=m["id"])
            order = ["knee_bend_seated", "straight_leg_raise", "heel_slide"]
            for pe in pes:
                run(db, "update physio.programme_exercise set position=:pos, days_of_week='{1,2,3,4,5,6}', target_angle=case when :k='knee_bend_seated' then 110 else target_angle end where id=:id",
                    pos=order.index(pe["key"]) + 1 if pe["key"] in order else 9, k=pe["key"], id=pe["id"])
            run(db, "update physio.programme set status='active' where id=:p", p=m["id"])
        run(db, "delete from core.task where module='physio' and subject_table='physio.session' and subject_id not in (select id from physio.session)")
        run(db, "delete from core.approval where module='physio' and subject_table='physio.programme'")
    yield


def test_overview_and_tasks(client):
    h = login(client, "9000000014")
    d = client.get("/api/physio/overview", headers=h).json()
    kinds = {t["kind"] for t in d["tasks"]}
    assert {"high_pain", "range_drop", "missed_sessions"} <= kinds
    flags = {p["flag"] for p in d["patients"]}
    assert "no_sessions" in flags and "on_track" in flags
    t = client.get("/api/physio/tasks", headers=h).json()
    assert t["items"][0]["kind"] == "high_pain" and t["items"][0]["evidence"]


def test_progress_session_and_library(client):
    h = login(client, "9000000014")
    d = client.get("/api/physio/overview", headers=h).json()
    mitali = next(p for p in d["patients"] if p["name"] == "Mitali Das")
    prog = client.get(f"/api/physio/patients/{mitali['patient_id']}", headers=h).json()
    assert prog["last_angle"] > prog["first_angle"]
    states = {day["state"] for w in prog["grid"] for day in w["days"]}
    assert "high_pain" in states and "today" in states
    sid = next(day["session_id"] for w in prog["grid"] for day in w["days"] if day["state"] == "high_pain")
    s = client.get(f"/api/physio/sessions/{sid}", headers=h).json()
    assert s["high_pain"] and any(e["state"] == "not_done" for e in s["exercises"])
    lib = client.get("/api/physio/exercises", headers=h).json()
    assert {"ready", "limits_not_set", "not_in_use"} <= {e["state"] for e in lib["items"]}
    ex = next(e for e in lib["items"] if e["state"] == "limits_not_set")
    assert client.put(f"/api/physio/exercises/{ex['id']}", json={"angle_min": 90, "angle_max": 10}, headers=h).status_code == 400
    r = client.put(f"/api/physio/exercises/{ex['id']}", json={"angle_min": 0, "angle_max": 45, "default_target_angle": 30}, headers=h).json()
    assert r["state"] == "ready"


def test_prescribe_and_send(client):
    h = login(client, "9000000014")
    d = client.get("/api/physio/overview", headers=h).json()
    mitali = next(p for p in d["patients"] if p["name"] == "Mitali Das")
    pr = client.get(f"/api/physio/patients/{mitali['patient_id']}/programme", headers=h).json()
    ex = [{"exercise_id": e["exercise_id"], "sets": e["sets"], "repetitions": e["repetitions"], "hold_seconds": e["hold_seconds"],
           "target_angle": e["target_angle"], "side": e["side"], "days_of_week": e["days_of_week"], "enabled": i != 2}
          for i, e in enumerate(pr["exercises"])]
    ex[0]["target_angle"] = 100
    r = client.put(f"/api/physio/programmes/{pr['programme']['id']}", json={"exercises": ex}, headers=h)
    assert r.status_code == 200
    sent = client.post(f"/api/physio/programmes/{pr['programme']['id']}/send", json={}, headers=h).json()
    assert sent["status"] == "sent"
    assert client.get(f"/api/physio/patients/{mitali['patient_id']}/programme", headers=h).json()["sent"]["by"] == "Debjani Mitra"


def test_patient_phone_flow(client):
    h = login(client, "9100000001")
    today = client.get("/api/physio/me/today", headers=h).json()
    assert today["state"] in ("due", "rest_day") and today["new_message"]
    pe = today["exercises"][0]["programme_exercise_id"] if today["exercises"] else None
    sid = client.post("/api/physio/me/sessions", json={}, headers=h).json()["id"]
    if pe:
        info = client.get(f"/api/physio/me/exercises/{pe}", headers=h).json()
        assert info["cues"]
        r = client.post(f"/api/physio/me/sessions/{sid}/sets", json={"programme_exercise_id": pe, "set_no": 1, "repetitions": [
            {"rep_no": 1, "side": "right", "peak_angle": 96.5, "hold_ms": 4800, "within_limits": True},
            {"rep_no": 2, "side": "right", "peak_angle": None, "hold_ms": 900, "within_limits": False}]}, headers=h)
        assert r.json()["counted"] == 1
    done = client.post(f"/api/physio/me/sessions/{sid}/done", json={"pain_score": 8, "difficulty": "hard"}, headers=h).json()
    assert done["task_opened"]
    assert client.post(f"/api/physio/me/sessions/{sid}/done", json={"pain_score": 11, "difficulty": "hard"}, headers=h).status_code == 422
    prog = client.get("/api/physio/me/progress", headers=h).json()
    assert prog["enough_data"]
    msgs = client.get("/api/physio/me/messages", headers=h).json()
    assert client.post(f"/api/physio/me/messages/{msgs['items'][0]['id']}/read", headers=h).json()["ok"]


def test_results_and_settings(client):
    h = login(client, "9000000014")
    res = client.get("/api/physio/results", headers=h).json()
    assert res["weekly"][-1].get("in_progress")
    assert client.put("/api/physio/settings", json={"languages": []}, headers=h).status_code == 400
    s = client.put("/api/physio/settings", json={"languages": ["bn", "en"], "default_reminder_time": "09:00"}, headers=h).json()
    assert s["languages"] == ["bn", "en"]
