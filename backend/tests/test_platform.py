from .conftest import login


def test_home(client, admin):
    r = client.get("/api/platform/home", headers=admin).json()
    assert r["greeting"].startswith("Good")
    assert len(r["modules"]) == 7 and all(len(m["trend"]) == 7 for m in r["modules"])
    assert r["stats"]["waiting"] >= 5 and r["stats"]["urgent"] >= 1
    assert r["queue"][0]["priority"] == "urgent"
    assert {e["status"] for e in r["engines"]} >= {"ready", "busy"}
    assert r["queue"][0]["wait_status"] in ("critical", "watch", "neutral")


def test_tasks_filters_and_detail(client, admin):
    all_ = client.get("/api/platform/tasks", headers=admin).json()
    assert all_["counts"]["all"] >= all_["counts"]["mine"] >= 1
    urgent = client.get("/api/platform/tasks?filter=urgent", headers=admin).json()["items"]
    assert urgent and all(t["priority"] == "urgent" for t in urgent)
    claim = next(t for t in all_["items"] if t["kind"] == "approve_claim")
    d = client.get(f"/api/platform/tasks/{claim['id']}", headers=admin).json()
    assert len(d["fields"]) >= 5 and any(f["needs_check"] for f in d["fields"])
    assert all(f["source"] for f in d["fields"])


def test_task_create_approve_send_back(client, admin):
    t = client.post("/api/platform/tasks", headers=admin, json={"module": "claims", "title": "Test task", "priority": "high", "role_key": "billing_manager"}).json()
    r = client.post(f"/api/platform/tasks/{t['id']}/approve", headers=admin, json={})
    assert r.status_code == 200 and r.json()["status"] == "done"
    assert client.post(f"/api/platform/tasks/{t['id']}/approve", headers=admin, json={}).status_code == 409
    t2 = client.post("/api/platform/tasks", headers=admin, json={"module": "scribe", "title": "Test 2"}).json()
    assert client.post(f"/api/platform/tasks/{t2['id']}/send-back", headers=admin, json={}).status_code == 422
    assert client.post(f"/api/platform/tasks/{t2['id']}/send-back", headers=admin, json={"reason": "Wrong patient"}).json()["outcome"] == "sent_back"
    log = client.get("/api/platform/audit?action=task.send_back", headers=admin).json()
    assert log["items"][0]["subject_id"] == t2["id"]


def test_task_visibility_scoped(client):
    h = login(client, "9000000014")  # physiotherapist
    items = client.get("/api/platform/tasks", headers=h).json()["items"]
    assert items and all(t["module"] in ("physio",) or t["mine"] for t in items)


def test_alerts_and_read_all(client, admin):
    a = client.get("/api/platform/alerts", headers=admin).json()
    assert a["counts"]["unread"] >= 1 and a["counts"]["urgent"] >= 1 and a["earlier"]
    first = (a["today"] or a["earlier"])[0]  # seeded alerts can fall on yesterday in India time just after midnight
    assert client.post(f"/api/platform/alerts/{first['id']}/read", headers=admin).json()["read"]
    client.post("/api/platform/alerts/read-all", headers=admin)
    assert client.get("/api/platform/alerts?filter=unread", headers=admin).json()["counts"]["unread"] == 0


def test_settings(client):
    h = login(client, "9000000007")
    s = client.get("/api/platform/me/settings?platform=ios", headers=h).json()
    assert s["app_lock_label"] == "Face ID or passcode"
    s = client.put("/api/platform/me/settings", headers=h, json={"language": "bn", "text_size": "extra_large", "app_lock": True, "platform": "ios"}).json()
    assert s["language"] == "bn" and s["text_size"] == "extra_large" and s["app_lock"] is True
    client.put("/api/platform/me/settings", headers=h, json={"language": "en", "platform": "ios"})


def test_family_home(client):
    h = login(client, "9100000002")
    r = client.get("/api/platform/family-home", headers=h).json()
    assert r["person"]["full_name"] and len(r["linked"]) == 2 and r["exercises"]["total"] >= 1
    assert client.get("/api/platform/home", headers=h).status_code == 403
    assert client.post("/api/platform/family-home/all-fine", headers=h, json={"patient_id": r["person"]["id"]}).json()["ok"]


def test_users_and_roles(client, admin):
    u = client.get("/api/platform/users", headers=admin).json()
    assert u["counts"]["invited"] >= 1 and u["counts"]["suspended"] >= 1
    assert any(x["needs_role"] for x in u["items"])
    new = client.post("/api/platform/users", headers=admin, json={"full_name": "Test Person", "phone": "9000009999", "role_keys": []}).json()
    assert new["status"] == "invited"
    assert client.post("/api/platform/users", headers=admin, json={"full_name": "Dup", "phone": "9000009999"}).status_code == 409
    upd = client.patch(f"/api/platform/users/{new['id']}", headers=admin, json={"role_keys": ["doctor"], "status": "active"}).json()
    assert [r["key"] for r in upd["roles"]] == ["doctor"] and upd["status"] == "active"
    assert client.post(f"/api/platform/users/{new['id']}/suspend", headers=admin).json()["status"] == "suspended"
    roles = client.get("/api/platform/roles", headers=admin).json()
    doc = next(r for r in roles["items"] if r["key"] == "doctor")
    assert doc["access"]["scribe"] == "approve" and doc["access"]["infection"] == "none"
    r = client.put(f"/api/platform/roles/{doc['id']}/permissions", headers=admin, json={"access": {"infection": "view"}}).json()
    assert r["access"]["infection"] == "view"
    client.put(f"/api/platform/roles/{doc['id']}/permissions", headers=admin, json={"access": {"infection": "none"}})


def test_non_admin_blocked(client):
    h = login(client, "9000000010")
    assert client.get("/api/platform/audit", headers=h).status_code == 403
    assert client.post("/api/platform/users", headers=h, json={"full_name": "X", "phone": "1"}).status_code == 403


def test_rules_and_templates(client, admin):
    r = client.get("/api/platform/rules", headers=admin).json()
    assert r["counts"]["draft"] and r["counts"]["in_review"] and r["counts"]["approved"]
    t = next(i for i in r["items"] if i["kind"] == "template" and i["status"] == "in_review" and i["version"] == 4)
    d = client.get(f"/api/platform/rules/template/{t['id']}?language=bn", headers=admin).json()
    assert d["compare"]["before"] and d["compare"]["after"] and d["steps"][0]["done"] and not d["steps"][1]["done"]
    a = client.post(f"/api/platform/rules/template/{t['id']}/approve", headers=admin, json={}).json()
    assert a["status"] == "approved" and a["version_no"] == 4
    pack = next(i for i in r["items"] if i["kind"] == "pack" and i["status"] == "draft")
    assert client.post(f"/api/platform/rules/pack/{pack['id']}/submit", headers=admin).json()["status"] == "in_review"
    assert client.post(f"/api/platform/rules/pack/{pack['id']}/send-back", headers=admin, json={"reason": "Limits"}).json()["status"] == "draft"
    nv = client.post(f"/api/platform/rules/pack/{pack['id']}/versions", headers=admin, json={"definition": {"x": 1}, "change_note": "t"}).json()
    assert nv["version_no"] == 2
    assert len(client.get(f"/api/platform/rules/pack/{pack['id']}", headers=admin).json()["versions"]) == 2
    new = client.post("/api/platform/rules", headers=admin, json={"kind": "template", "module": "physio", "key": "t_test", "name": "T", "bodies": {"en": "Hi", "bn": "হাই"}}).json()
    assert new["id"]


def test_audit_filters_and_csv(client, admin):
    ai = client.get("/api/platform/audit?actor=ai", headers=admin).json()
    assert ai["items"] and all(i["actor"] == "ai" for i in ai["items"])
    sysr = client.get("/api/platform/audit?actor=system", headers=admin).json()
    assert any(i["failed"] for i in sysr["items"])
    page = client.get("/api/platform/audit?limit=5", headers=admin).json()
    older = client.get(f"/api/platform/audit?limit=5&before_id={page['items'][-1]['id']}", headers=admin).json()
    assert older["items"][0]["occurred_at"] <= page["items"][-1]["occurred_at"]
    assert not {i["id"] for i in older["items"]} & {i["id"] for i in page["items"]}
    csv = client.get("/api/platform/audit.csv?module=reports", headers=admin)
    assert csv.status_code == 200 and csv.text.startswith("id,when,who")
    assert len(client.get("/api/platform/audit/facets", headers=admin).json()["per_day"]) == 7


def test_ai_system(client, admin):
    r = client.get("/api/platform/ai", headers=admin).json()
    assert r["cloud_calls"] == 0 and r["backup"] and r["connections"]["total"] >= 7
    busy = next(e for e in r["engines"] if e["status"] == "busy")
    assert busy["queue"] >= 1
    assert client.post(f"/api/platform/ai/engines/{busy['id']}/restart", headers=admin).json()["status"] == "ready"
    assert client.post("/api/platform/ai/backup", headers=admin).json()["status"] == "complete"


def test_consent_and_requests(client, admin):
    c = client.get("/api/platform/consent", headers=admin).json()
    assert c["counts"]["active"] and c["counts"]["withdrawn"] and c["counts"]["asked_to_stop"]
    reqs = client.get("/api/platform/data-requests", headers=admin).json()
    stages = {r["stage"] for r in reqs}
    assert {"waiting", "with_other", "deleted"} <= stages
    waiting = next(r for r in reqs if r["stage"] == "waiting")
    assert client.post(f"/api/platform/data-requests/{waiting['id']}", headers=admin, json={"decision": "approve", "note": "Checked"}).json()["status"] == "done"
    ret = client.get("/api/platform/retention", headers=admin).json()
    assert any(i["label"] == "Not kept" for i in ret["items"]) and any(i["label"] == "[RETENTION PERIOD]" for i in ret["items"])
    pid = ret["items"][0]["id"]
    assert client.put(f"/api/platform/retention/{pid}", headers=admin, json={"keep_days": None, "reason": "test"}).status_code == 200
    assert client.get("/api/platform/retention", headers=admin).json()["history"]


def test_connections(client, admin):
    r = client.get("/api/platform/connections", headers=admin).json()
    assert r["counts"]["failing"] == 1 and r["counts"]["ok"] >= 6
    bad = r["items"][0]
    assert bad["status"] == "failing" and len(bad["fix_steps"]) == 3 and bad["recent"]
    runs = client.get(f"/api/platform/connections/{bad['id']}/runs", headers=admin).json()
    assert any(x["status"] == "failed" for x in runs)
    t = client.post(f"/api/platform/connections/{bad['id']}/test", headers=admin).json()
    assert t["ok"] and t["connection"]["status"] == "ok"
    client.patch(f"/api/platform/connections/{bad['id']}", headers=admin, json={"status": "failing"})
    new = client.post("/api/platform/connections", headers=admin, json={"name": "Radiology", "system_kind": "his", "method": "hl7", "config": {"direction": "in"}}).json()
    assert new["status"] == "off"


def test_device_register_upsert_and_sign_out(client):
    from app.db import engine, q1, scalar
    fam = login(client, "9100000002")
    body = {"platform": "android", "push_token": "fcm-test-token-1", "app_version": "1.4.0", "app_lock_enabled": True}
    first = client.post("/api/platform/devices", headers=fam, json=body)
    assert first.status_code == 200, first.text
    did = first.json()["id"]
    again = client.post("/api/platform/devices", headers=fam, json={**body, "app_version": "1.4.1", "app_lock_enabled": False}).json()
    assert again["id"] == did  # one row per user + platform + token
    with engine.begin() as db:
        d = q1(db, "select app_version, app_lock_enabled, push_token from core.device where id=:d", d=did)
        assert d == {"app_version": "1.4.1", "app_lock_enabled": False, "push_token": "fcm-test-token-1"}
        assert scalar(db, "select count(*) from core.audit_log where subject_id=:d and action like 'device.%'", d=did) == 2
    # the same token signed in by someone else moves to them; the first user's row loses it
    pat = login(client, "9100000001")
    other = client.post("/api/platform/devices", headers=pat, json=body).json()["id"]
    assert other != did
    with engine.begin() as db:
        assert scalar(db, "select push_token from core.device where id=:d", d=did) is None
    assert client.post("/api/platform/devices", headers=pat, json={"platform": "desktop"}).status_code == 422
    assert client.delete(f"/api/platform/devices/{other}", headers=fam).status_code == 404  # own devices only
    assert client.delete(f"/api/platform/devices/{other}", headers=pat).json() == {"id": other, "removed": True}
    with engine.begin() as db:
        assert scalar(db, "select count(*) from core.device where id=:d", d=other) == 0
