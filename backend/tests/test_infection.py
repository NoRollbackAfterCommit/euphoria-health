import json

import pytest

from app.db import engine, q, run

from .conftest import login


@pytest.fixture(scope="module", autouse=True)
def fresh_state():
    """Put the sample cases back in their seeded state so the tests can run again without a reseed."""
    with engine.begin() as db:
        run(db, "update infection.cluster set status='possible', reviewed_by_user_id=null, reviewed_at=null, review_reason=null where task_id is not null")
        run(db, """update core.task set status='open', closed_at=null, closed_by_user_id=null, outcome=null
                   where module='infection' and kind in ('cluster_review','device_review','import_failed','antibiogram_approval')""")
        run(db, "delete from core.approval where module='infection' and subject_table like 'infection.%'")
        run(db, """update infection.dai_candidate set status='candidate', decided_by_user_id=null, decided_at=null
                   where culture_id in (select id from infection.culture where lab_no in ('MDX-IC1500','MDX-IC1501','MDX-IC1502'))""")
        run(db, "delete from core.connection_run r using core.connection c where r.connection_id=c.id and c.config->>'feed'='pharmacy' and r.rows_read=412")
        run(db, "update core.connection set status='failing', last_error='File not found in watched folder' where config->>'feed'='pharmacy'")
        for r in q(db, "select id, items from infection.round_checklist"):
            items = [dict(i, done=n < 3) for n, i in enumerate(i for i in r["items"] if i.get("key") != "_note")]
            run(db, "update infection.round_checklist set items=cast(:i as jsonb), done_at=null where id=:id", i=json.dumps(items), id=r["id"])
        for r in q(db, "select id, body from infection.committee_report where status='draft'"):
            body = r["body"]
            for s in body.get("sections", []):
                if s["key"] in ("antibiogram", "use"):
                    s["status"] = "waiting"
            run(db, "update infection.committee_report set body=cast(:b as jsonb) where id=:id", b=json.dumps(body), id=r["id"])
    yield


def _rupa(client):
    return login(client, "9000000012")


def test_overview_ward_map(client):
    h = _rupa(client)
    d = client.get("/api/infection/overview", headers=h).json()
    assert d["stats"]["review_required"] >= 1
    states = {b["state"] for f in d["floors"] for w in f["wards"] for b in w["beds_list"]}
    assert "cluster" in states and "empty" in states
    assert d["urgent"]["organism"] == "Klebsiella pneumoniae"
    assert d["last_import"]["status"] == "failed"


def test_lists_and_charts(client):
    h = _rupa(client)
    ll = client.get("/api/infection/line-list?flag=possible_cluster", headers=h).json()
    assert ll["total"] == 3
    ab = client.get("/api/infection/antibiogram", headers=h).json()
    states = {c["state"] for o in ab["organisms"] for c in o["cells"]}
    assert {"ok", "not_tested"} <= states
    tr = client.get("/api/infection/trends", headers=h).json()
    assert len(tr["months"]) == 12
    use = client.get("/api/infection/antibiotic-use", headers=h).json()
    assert use["pharmacy_late"] and any(w["state"] == "above" for w in use["wards"])
    assert client.get("/api/infection/report", headers=h).json()["total"] == 6
    assert client.get("/api/infection/settings", headers=h).json()["limits"][0]["value"] == "[LIMIT]"


def test_phone_alerts_and_cluster_decision(client):
    h = _rupa(client)
    alerts = client.get("/api/infection/alerts", headers=h).json()
    cl = next(a for a in alerts["items"] if a["kind"] == "cluster")
    cid = cl["id"]
    detail = client.get(f"/api/infection/clusters/{cid}", headers=h).json()
    assert len(detail["patients"]) == 3 and detail["status"] == "possible"
    chk = client.get(f"/api/infection/clusters/{cid}/checklist", headers=h).json()
    assert chk["done_count"] == 3 and chk["total"] == 7
    items = chk["items"]
    items[3]["done"] = True
    chk = client.put(f"/api/infection/clusters/{cid}/checklist", json={"items": items, "note": "Side room ready"}, headers=h).json()
    assert chk["done_count"] == 4 and chk["note"] == "Side room ready"
    # telling the team before confirming is refused; a reason is required
    assert client.post(f"/api/infection/clusters/{cid}/notify", json={}, headers=h).status_code == 409
    assert client.post(f"/api/infection/clusters/{cid}/decision", json={"decision": "confirm", "reasons": []}, headers=h).status_code == 400
    r = client.post(f"/api/infection/clusters/{cid}/decision", json={"decision": "confirm", "reasons": ["same_pattern", "overlapping_stay"]}, headers=h)
    assert r.status_code == 200 and r.json()["status"] == "confirmed"
    sent = client.post(f"/api/infection/clusters/{cid}/notify", json={}, headers=h).json()
    assert len(sent["sent_to"]) == 2
    decided = client.get("/api/infection/alerts?tab=decided", headers=h).json()
    assert any(i["id"] == cid for i in decided["items"])


def test_device_decision_and_rerun(client):
    h = _rupa(client)
    dev = client.get("/api/infection/devices?status=waiting", headers=h).json()
    did = dev["items"][0]["id"]
    r = client.post(f"/api/infection/devices/{did}/decision", json={"status": "does_not_meet"}, headers=h)
    assert r.status_code == 200
    assert client.post(f"/api/infection/devices/{did}/decision", json={"status": "meets_definition"}, headers=h).status_code == 409
    conns = client.get("/api/infection/connections", headers=h).json()
    pharm = next(c for c in conns["connections"] if c["feed"] == "pharmacy")
    assert client.post(f"/api/infection/connections/{pharm['id']}/rerun", headers=h).json()["status"] == "ok"


def test_antibiogram_approval_and_report(client):
    h = login(client, "9000000013")
    assert client.post("/api/infection/antibiogram/decision", json={"decision": "sent_back"}, headers=h).status_code == 400
    assert client.post("/api/infection/antibiogram/decision", json={"decision": "approved"}, headers=h).json()["status"] == "approved"
    rep = client.post("/api/infection/report/sections/use/approve", headers=h).json()
    assert rep["can_finalise"]


def test_patient_cannot_use_staff_api(client):
    h = login(client, "9100000001")
    assert client.get("/api/infection/overview", headers=h).status_code == 403
