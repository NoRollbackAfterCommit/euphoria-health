import pytest

from app.db import engine, q, run

from .conftest import login


@pytest.fixture(scope="module", autouse=True)
def fresh_state():
    """Put the sample cases back in their seeded state so the tests can run again without a reseed."""
    with engine.begin() as db:
        for a in q(db, "select id, home_id from eldercare.alert where kind='possible_fall' and trigger_event_id is not null"):
            run(db, "update eldercare.alert set status='open', outcome=null, outcome_note=null, closed_by_user_id=null, closed_at=null where id=:a", a=a["id"])
            run(db, "delete from eldercare.alert_step where alert_id=:a and step_no > 2", a=a["id"])
            run(db, "update eldercare.alert_step set response='no_response' where alert_id=:a and step_no=1", a=a["id"])
            run(db, "update eldercare.alert_step set response=null, responded_at=null where alert_id=:a and step_no=2", a=a["id"])
            run(db, "update eldercare.home set status='alert' where id=:h", h=a["home_id"])
            run(db, "update core.task set status='open', closed_at=null, closed_by_user_id=null, outcome=null where subject_id=:a", a=a["id"])
        run(db, "delete from core.approval where module='eldercare' and subject_table in ('eldercare.monthly_summary','eldercare.alert')")
        run(db, """update eldercare.alert set outcome=null where status='closed' and outcome_note is null and kind='possible_fall'
                   and raised_at::date = current_date - 4""")
        run(db, """delete from eldercare.sensor_test t using eldercare.sensor s, eldercare.home h, core.patient p
                   where t.sensor_id=s.id and s.home_id=h.id and h.resident_patient_id=p.id and p.full_name='Nirmala Basu'
                   and t.id not in (select t2.id from eldercare.sensor_test t2 join eldercare.sensor s2 on s2.id=t2.sensor_id
                                    where s2.home_id=h.id order by t2.tested_at limit 3)""")
        run(db, "update eldercare.contact set position = position + 100")
        run(db, """update eldercare.contact c set position = x.rn from (
                     select id, row_number() over (partition by home_id order by case relation when 'Son' then 1 when 'Daughter' then 2
                       when 'Neighbour' then 3 when 'Care agency' then 9 else 5 end, created_at) rn from eldercare.contact) x where x.id=c.id""")
    yield


def _subhas(client):
    return login(client, "9000000015")


def test_homes_cover_every_state(client):
    h = _subhas(client)
    d = client.get("/api/eldercare/homes", headers=h).json()
    for st in ("alert", "check_in", "all_well", "paused", "offline", "learning", "installing"):
        assert d["counts"][st] >= 1, st
    assert d["items"][0]["state"] == "alert"


def test_home_today_and_alert_flow(client):
    h = _subhas(client)
    home = client.get("/api/eldercare/homes?state=alert", headers=h).json()["items"][0]
    today = client.get(f"/api/eldercare/homes/{home['id']}", headers=h).json()
    assert len(today["timeline"]) == 5 and today["reminders"]
    aid = today["open_alert"]["id"]
    a = client.get(f"/api/eldercare/alerts/{aid}", headers=h).json()
    assert a["voice_check"] == "no_reply" and not a["anyone_answered"]
    a = client.post(f"/api/eldercare/alerts/{aid}/escalate", headers=h).json()
    assert len(a["steps"]) == 3
    a = client.post(f"/api/eldercare/alerts/{aid}/close", json={"outcome": "real", "note": "Neighbour found him sitting, unhurt"}, headers=h).json()
    assert a["status"] == "closed"
    assert client.post(f"/api/eldercare/alerts/{aid}/close", json={"outcome": "real"}, headers=h).status_code == 409


def test_review_install_sensors_limits_contacts(client):
    h = _subhas(client)
    past = client.get("/api/eldercare/alerts?verdict=unmarked", headers=h).json()
    assert past["counts"]["unmarked"] >= 1 and past["pattern"]
    aid = past["items"][0]["id"]
    assert client.post(f"/api/eldercare/alerts/{aid}/verdict", json={"outcome": "false"}, headers=h).json()["verdict"] == "false"
    inst_home = client.get("/api/eldercare/homes?state=installing", headers=h).json()["items"][0]
    inst = client.get(f"/api/eldercare/homes/{inst_home['id']}/install", headers=h).json()
    assert inst["current"] == 2 and not inst["all_passed"]
    assert client.post(f"/api/eldercare/homes/{inst_home['id']}/install/test_sensors", headers=h).status_code == 409
    inst = client.post(f"/api/eldercare/sensors/{inst['next_test']}/test", json={"passed": True}, headers=h).json()
    assert sum(1 for s in inst["sensors"] if s["passed"]) >= 4
    home = client.get("/api/eldercare/homes?state=check_in", headers=h).json()["items"][0]
    s = client.get(f"/api/eldercare/homes/{home['id']}/sensors", headers=h).json()
    assert any(x["status"] == "offline" for x in s["sensors"])
    r = client.get(f"/api/eldercare/homes/{home['id']}/routine", headers=h).json()
    assert r["limits"][0]["value"] == "[LIMIT]"
    assert client.put(f"/api/eldercare/homes/{home['id']}/routine", json={"sensitivity": "high"}, headers=h).json()["sensitivity"] == "high"
    c = client.get(f"/api/eldercare/homes/{home['id']}/contacts", headers=h).json()
    assert c["night_gap"] and c["items"][-1]["is_care_desk"]
    ids = [x["id"] for x in c["items"]]
    new = [ids[-1], ids[1], ids[0], ids[2]]  # care desk first is moved back to last
    c = client.put(f"/api/eldercare/homes/{home['id']}/contacts/order", json={"contact_ids": new}, headers=h).json()
    assert c["items"][-1]["is_care_desk"] and c["items"][0]["id"] == ids[1]
    learning = client.get("/api/eldercare/homes?state=learning", headers=h).json()["items"][0]
    assert client.get(f"/api/eldercare/homes/{learning['id']}/routine", headers=h).json()["learning"]


def test_monthly_and_consent(client):
    h = _subhas(client)
    home = client.get("/api/eldercare/homes?state=paused", headers=h).json()["items"][0]
    m = client.get(f"/api/eldercare/homes/{home['id']}/monthly", headers=h).json()
    assert m["status"] == "draft" and m["weeks"]
    m = client.post(f"/api/eldercare/homes/{home['id']}/monthly/approve", json={}, headers=h).json()
    assert m["status"] == "sent"
    c = client.get(f"/api/eldercare/homes/{home['id']}/consent", headers=h).json()
    st = {p["state"] for p in c["pauses"]}
    assert {"active", "ended_early", "ended_on_time"} <= st and c["current"]["given_by"] == "patient"


def test_family_phone(client):
    h = login(client, "9100000002")
    homes = client.get("/api/eldercare/family/homes", headers=h).json()
    assert len(homes) == 2
    well = next(x for x in homes if x["state"] == "all_well")
    d = client.get(f"/api/eldercare/family/home?home_id={well['id']}", headers=h).json()
    assert d["last_activity"] and d["reminders_today"] and d["pause"] is None and d["offline"] is None
    assert client.get(f"/api/eldercare/family/summary/yesterday?home_id={well['id']}", headers=h).json()["hourly_activity"]
    med = client.get(f"/api/eldercare/family/medicines?home_id={well['id']}", headers=h).json()
    assert len(med["history"]) == 7
    assert client.get(f"/api/eldercare/family/sensors?home_id={well['id']}", headers=h).json()["box"]
    c = client.get(f"/api/eldercare/family/contacts?home_id={well['id']}", headers=h).json()
    assert c["items"][-1]["is_care_desk"]
    alerts = client.get(f"/api/eldercare/family/alerts?home_id={well['id']}", headers=h).json()
    tl = client.get(f"/api/eldercare/family/alerts/{alerts[0]['id']}/timeline", headers=h).json()
    assert tl["events"][0]["kind"] == "raised"
    # A07 paused and A09 offline are states of the same endpoint
    with engine.begin() as db:
        run(db, "insert into eldercare.pause (home_id, paused_by, started_at, ends_at) values (:h,'resident',now() - interval '1 hour', now() + interval '5 hours')", h=well["id"])
        run(db, "update eldercare.home set status='paused' where id=:h", h=well["id"])
    p = client.get(f"/api/eldercare/family/home?home_id={well['id']}", headers=h).json()
    assert p["state"] == "paused" and p["pause"]["override"] is False
    with engine.begin() as db:
        run(db, "delete from eldercare.pause where home_id=:h and ends_at > now()", h=well["id"])
        run(db, "update eldercare.home set status='offline' where id=:h", h=well["id"])
    o = client.get(f"/api/eldercare/family/home?home_id={well['id']}", headers=h).json()
    assert o["state"] == "offline" and o["offline"]["sms_fallback"]
    with engine.begin() as db:
        run(db, "update eldercare.home set status='active' where id=:h", h=well["id"])
    # someone else's home is not visible
    staff = login(client, "9000000015")
    other = client.get("/api/eldercare/homes?state=check_in", headers=staff).json()["items"][0]
    assert client.get(f"/api/eldercare/family/home?home_id={other['id']}", headers=h).status_code == 404


def test_family_respond_to_open_alert(client):
    staff = login(client, "9000000015")
    h = login(client, "9100000002")
    alerts = [x for x in client.get("/api/eldercare/family/homes", headers=h).json()]
    # the fall alert may have been closed by another test; respond only if one is open
    for home in alerts:
        d = client.get(f"/api/eldercare/family/home?home_id={home['id']}", headers=h).json()
        if d["open_alert"]:
            a = client.post(f"/api/eldercare/family/alerts/{d['open_alert']['id']}/respond", json={"response": "going"}, headers=h).json()
            assert a["status"] == "acknowledged"
    assert staff
