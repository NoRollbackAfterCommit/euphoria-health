"""Automated aftercare calls: simulated provider, retries, webhook auth, Asterisk ARI request shape."""
import httpx
import pytest

from app import telephony as tel
from app.db import engine, q, q1, run, scalar
from app.modules import aftercare_calls as calls

from .conftest import login

HEAD = "9000000009"  # Sr. Anjali Sen, nursing head (aftercare approve)
COORD = "9000000008"


def _due_call(db) -> dict:
    """Put one active enrolment's next scheduled call in the past, with no attempts yet."""
    c = q1(db, """select c.id, c.enrolment_id from aftercare.scheduled_call c join aftercare.enrolment e on e.id=c.enrolment_id
                  where e.status='active' and c.status='scheduled' and c.channel='call' order by c.due_at limit 1""")
    run(db, "delete from aftercare.call_attempt where scheduled_call_id=:c", c=c["id"])
    run(db, "update aftercare.scheduled_call set due_at=now() - interval '1 minute', attempts=0 where id=:c", c=c["id"])
    return c


@pytest.fixture
def sim(monkeypatch):
    def use(**rates):
        monkeypatch.setattr(tel, "_provider", tel.Simulated(seed="t", **rates))
    return use


def test_simulated_run_records_answers_and_red_flag_tasks(client, sim):
    sim(answer_rate=1, red_flag_rate=1, unclear_rate=0)
    with engine.begin() as db:
        c = _due_call(db)
    r = client.post("/api/aftercare/calls/run-due", headers=login(client, HEAD), json={"call_ids": [str(c["id"])], "ignore_hours": True})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["provider"] == "simulated" and out["placed"] == 1 and out["calls"][0]["status"] == "reached"
    with engine.begin() as db:
        answers = q(db, "select is_red_flag, call_attempt_id from aftercare.answer where scheduled_call_id=:c", c=c["id"])
        flags = scalar(db, "select count(*) from aftercare.red_flag rf join aftercare.answer a on a.id=rf.answer_id where a.scheduled_call_id=:c", c=c["id"])
        tasks = q(db, "select kind, priority from core.task where subject_id=:c and module='aftercare'", c=c["id"])
        att = q1(db, "select result, duration_s, recording_uri from aftercare.call_attempt where scheduled_call_id=:c", c=c["id"])
    assert answers and all(a["call_attempt_id"] for a in answers)
    assert flags >= 1 and any(t["kind"] == "red_flag" and t["priority"] == "urgent" for t in tasks)
    assert att["result"] == "answered" and att["recording_uri"]


def test_missed_call_retries_then_falls_back(client, sim):
    sim(answer_rate=0)
    h = login(client, HEAD)
    with engine.begin() as db:
        c = _due_call(db)
        retries = scalar(db, "select max_retries from aftercare.calling_setting")
    body = {"call_ids": [str(c["id"])], "ignore_hours": True}
    for n in range(retries):
        out = client.post("/api/aftercare/calls/run-due", headers=h, json=body).json()
        assert out["calls"][0]["status"] == "retry" and out["calls"][0]["attempt"] == n + 1
        with engine.begin() as db:  # retry is due after retry_wait_min; bring it forward
            run(db, "update aftercare.scheduled_call set due_at=now() - interval '1 minute' where id=:c", c=c["id"])
    out = client.post("/api/aftercare/calls/run-due", headers=h, json=body).json()
    assert out["calls"][0]["status"] in ("moved_to_whatsapp", "no_answer")
    with engine.begin() as db:
        assert scalar(db, "select count(*) from aftercare.call_attempt where scheduled_call_id=:c and result in ('no_answer','busy')", c=c["id"]) == retries + 1
        assert scalar(db, "select count(*) from core.notification where subject_id=:c and title like '%missed%'", c=c["id"]) >= 1


def test_run_due_needs_approve_and_respects_hours(client, sim, monkeypatch):
    sim()
    assert client.post("/api/aftercare/calls/run-due", headers=login(client, "9100000001")).status_code == 403
    monkeypatch.setattr(calls, "in_hours", lambda s, at=None: False)
    out = client.post("/api/aftercare/calls/run-due", headers=login(client, HEAD)).json()
    assert out["skipped"] == "outside_calling_hours" and out["placed"] == 0
    st = client.get("/api/aftercare/telephony/status", headers=login(client, COORD)).json()
    assert st["provider"] == "simulated" and st["scheduler"] is False and "due_now" in st


def test_webhook_rejects_bad_secret_and_applies_events(client, monkeypatch):
    monkeypatch.setattr(tel.cfg, "telephony_webhook_secret", "s3cret")
    monkeypatch.setattr(tel, "_provider", tel.Asterisk())
    assert client.post("/api/aftercare/telephony/webhook", json={}).status_code == 401
    assert client.post("/api/aftercare/telephony/webhook", json={}, headers={"X-Telephony-Secret": "nope"}).status_code == 401
    sent = []
    monkeypatch.setattr(tel, "http", lambda method, url, **kw: sent.append((method, url, kw)) or {})
    with engine.begin() as db:
        c = _due_call(db)
        aid = str(calls.place(db, c["id"])["attempt_id"])  # asynchronous: stays on the line
    h = {"X-Telephony-Secret": "s3cret"}
    for ev in ({"type": "StasisStart", "channel": {"id": aid}}, {"type": "ChannelDtmfReceived", "channel": {"id": aid}, "digit": "2"},
               {"type": "ChannelDestroyed", "channel": {"id": aid}, "cause": 16}):
        assert client.post("/api/aftercare/telephony/webhook", json=ev, headers=h).json()["handled"]
    with engine.begin() as db:
        assert scalar(db, "select count(*) from aftercare.answer where call_attempt_id=:a", a=aid) == 1
        assert scalar(db, "select result from aftercare.call_attempt where id=:a", a=aid) == "answered"
    assert [m for m, *_ in sent].count("POST") >= 3  # originate, play, record...


def test_asterisk_request_shape(monkeypatch):
    seen = []

    def fake(method, url, **kw):
        seen.append((method, url, kw))
        return httpx.Response(200, json={"id": "x"}, request=httpx.Request(method, url))

    monkeypatch.setattr(httpx, "request", fake)
    monkeypatch.setattr(tel.cfg, "asterisk_url", "http://pbx:8088")
    monkeypatch.setattr(tel.cfg, "asterisk_user", "eh")
    monkeypatch.setattr(tel.cfg, "asterisk_password", "pw")
    monkeypatch.setattr(tel.cfg, "asterisk_endpoint", "PJSIP/{number}@jio")
    a = tel.Asterisk()
    assert a.originate("att-1", "98300 12345", "k") == []
    m, url, kw = seen[0]
    assert (m, url) == ("POST", "http://pbx:8088/ari/channels") and kw["auth"] == ("eh", "pw")
    assert kw["params"]["endpoint"] == "PJSIP/919830012345@jio" and kw["params"]["channelId"] == "att-1"
    a.prompt("att-1", tel.Prompt("fever", "Fever?", "bn", "https://cdn/fever_bn.wav"))
    assert seen[1][1].endswith("/channels/att-1/play") and seen[1][2]["params"]["media"] == "sound:https://cdn/fever_bn.wav"
    assert seen[2][1].endswith("/channels/att-1/record") and seen[2][2]["params"]["name"] == "att-1_fever"
    a.hangup("att-1")
    assert seen[3][:2] == ("DELETE", "http://pbx:8088/ari/channels/att-1")
    monkeypatch.setattr(httpx, "request", lambda *a, **k: httpx.Response(500, text="boom", request=httpx.Request("POST", "http://pbx")))
    with pytest.raises(tel.TelephonyError):
        a.hangup("att-1")
