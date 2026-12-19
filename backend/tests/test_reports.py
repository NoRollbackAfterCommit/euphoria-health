"""Lab Reports API: queue, check, hold/release, explanation approval, catalogue/wording, deliveries, activity, settings, app."""
from tests.conftest import login


def test_queue_and_summary(client, admin):
    s = client.get("/api/reports/summary", headers=admin).json()
    assert s["holds"] >= 2 and s["total_today"] >= 8
    assert any(i["state"] == "error" for i in s["intake"])
    rows = client.get("/api/reports/queue", headers=admin).json()
    states = {r["status"] for r in rows}
    assert {"reading", "needs_check", "on_hold", "ready", "sent", "failed"} <= states
    held = client.get("/api/reports/queue?status=on_hold", headers=admin).json()
    assert held and all(r["status"] == "on_hold" for r in held)
    assert "critical limit" in held[0]["note"]


def test_check_correct_and_confirm(client, admin):
    rows = client.get("/api/reports/queue?status=needs_check", headers=admin).json()
    rep = next(r for r in rows if r["patient"]["name"] == "Mitali Das")
    d = client.get(f"/api/reports/{rep['id']}", headers=admin).json()
    assert d["counts"]["unsure"] == 2 and d["counts"]["total"] == 18
    unsure = [x for x in d["results"] if x["needs_check"]]
    assert unsure[0]["reason"] and unsure[0]["page_no"] == 1
    hb = next(x for x in d["results"] if x["code"] == "HB")
    assert hb["flag"] == "low"
    c = client.patch(f"/api/reports/results/{unsure[0]['id']}", json={"value_text": "16"}, headers=admin).json()
    assert c["flag"] == "normal"
    r = client.post(f"/api/reports/{rep['id']}/confirm", headers=admin).json()
    assert r["status"] == "ready"
    e = client.get(f"/api/reports/{rep['id']}/explanation?lang=bn", headers=admin).json()
    assert e["explanation"]["status"] == "draft"
    keys = [p["template_key"] for p in e["parts"]]
    assert keys[0] == "opening" and keys[-1] == "closing" and "trend.lower" in keys
    en = client.get(f"/api/reports/{rep['id']}/explanation?lang=en", headers=admin).json()
    assert en["parts"][0]["text"].startswith("Namaskar Mitali Das")
    a = client.post(f"/api/reports/{rep['id']}/explanation/approve", json={}, headers=admin).json()
    assert a["status"] == "sent"


def test_hold_release(client, admin):
    holds = client.get("/api/reports/holds/list?state=held", headers=admin).json()
    assert len(holds) >= 2
    released = client.get("/api/reports/holds/list?state=released", headers=admin).json()
    assert released and released[0]["released_by"]
    h = client.get(f"/api/reports/holds/{holds[0]['id']}", headers=admin).json()
    assert len(h["history"]) >= 3 and h["critical_limit"] == "[LIMIT]"
    client.post(f"/api/reports/holds/{h['id']}/call", json={"note": "Told Dr. Bose"}, headers=admin)
    assert client.get(f"/api/reports/holds/{h['id']}", headers=admin).json()["calls"]
    # a technician may not release
    tech = login(client, "9000000003")
    assert client.post(f"/api/reports/holds/{h['id']}/release", json={}, headers=tech).status_code == 403
    r = client.post(f"/api/reports/holds/{h['id']}/release", json={"note": "Repeat confirmed"}, headers=admin).json()
    assert r["status"] == "released" and r["report_status"] == "ready"
    assert client.post(f"/api/reports/holds/{h['id']}/release", json={}, headers=admin).status_code == 409


def test_history_catalogue_wording(client, admin):
    pts = client.get("/api/reports/patients?q=Mitali", headers=admin).json()
    h = client.get(f"/api/reports/patients/{pts[0]['id']}/history", headers=admin).json()
    assert len(h["reports"]) >= 6
    hb = next(t for t in h["tests"] if t["name"] == "Haemoglobin")
    assert hb["rule"] == "Three falls in a row" and hb["band"] == [12.0, 15.0]
    cat = client.get("/api/reports/catalogue/tests", headers=admin).json()
    by = {t["code"]: t for t in cat}
    assert by["HB"]["wording"]["state"] == "approved" and by["HB"]["wording"]["draft"]
    assert by["TSH"]["wording"]["state"] == "missing"
    assert by["VITD"]["wording"]["state"] == "none" and by["VITD"]["critical"] is None
    assert by["HBA1C"]["wording"]["state"] == "waiting"
    w = client.get(f"/api/reports/catalogue/tests/{by['HB']['id']}/wording?case=below", headers=admin).json()
    assert w["has_draft"] and set(w["languages"]) == {"en", "bn", "hi"}
    assert w["languages"]["en"]["new_questions"]
    r = client.post(f"/api/reports/catalogue/tests/{by['HB']['id']}/wording/submit", json={"case": "below"}, headers=admin)
    assert r.json()["status"] == "in_review"
    new = client.post("/api/reports/catalogue/tests", json={"code": "B12", "name": "Vitamin B12", "unit": "pg/mL", "group": "Vitamins"}, headers=admin)
    assert new.status_code == 200
    s = client.put(f"/api/reports/catalogue/tests/{new.json()['id']}/wording",
                   json={"case": "below", "texts": {"en": {"result": "Your {test} is {value}.", "questions": []}}}, headers=admin).json()
    assert s["version"] == 1


def test_deliveries_activity_settings(client, admin):
    d = client.get("/api/reports/deliveries/list", headers=admin).json()
    assert d["counts"].get("failed") and d["items"][0]["status"] == "failed"
    f = d["items"][0]
    r = client.post(f"/api/reports/deliveries/{f['id']}/resend", json={"recipient": "9100000099"}, headers=admin).json()
    assert r["status"] == "sent"
    a = client.get("/api/reports/activity/summary?days=7", headers=admin).json()
    assert len(a["per_day"]) == 7 and a["sent"] > 30 and a["corrections"]
    s = client.get("/api/reports/settings/lab", headers=admin).json()
    s["sender_name"] = "Meghna Diagnostics Lab"
    s["branding"]["hold_rules"]["critical"] = False
    out = client.put("/api/reports/settings/lab", json={k: s[k] for k in ("sender_name", "intake_methods", "languages", "branding")}, headers=admin).json()
    assert out["sender_name"] == "Meghna Diagnostics Lab" and out["branding"]["hold_rules"]["critical"] is True


def test_patient_app(client):
    me = login(client, "9100000001")
    prof = client.get("/api/reports/app/profiles", headers=me).json()
    assert prof[0]["relation"] == "self"
    lst = client.get("/api/reports/app/reports?lang=bn", headers=me).json()
    assert len(lst["reports"]) >= 5 and lst["reports"][0]["is_new"]
    rid = lst["reports"][0]["id"]
    rep = client.get(f"/api/reports/app/reports/{rid}?lang=bn", headers=me).json()
    assert rep["flagged"] and rep["voice_note"] and rep["parts"]
    hb = rep["flagged"][0]
    t = client.get(f"/api/reports/app/reports/{rid}/tests/{hb['id']}?lang=en", headers=me).json()
    assert t["trend_word"] == "falling" and len(t["trend"]) >= 4 and t["questions"]
    faq = client.get(f"/api/reports/app/tests/{t['lab_test_id']}/questions?lang=bn", headers=me).json()
    assert faq["items"]
    link = client.post(f"/api/reports/app/reports/{rid}/share", headers=me).json()
    assert link["url"].startswith("https://")
    links = [x for r in lst["reports"] for x in client.get(f"/api/reports/app/reports/{r['id']}/share", headers=me).json()]
    assert any(x["opened_count"] for x in links) and any(x["id"] == link["id"] and x["active"] for x in links)
    assert client.delete(f"/api/reports/app/share/{link['id']}", headers=me).json()["active"] is False
    # family member sees two profiles, cannot see an unlinked patient's report
    fam = login(client, "9100000002")
    assert len(client.get("/api/reports/app/profiles", headers=fam).json()) == 2
    other = client.get("/api/reports/queue?status=sent", headers=login(client, "9000000000")).json()
    stranger = next(r for r in other if r["patient"]["name"] not in ("Mitali Das", "Gopal Biswas"))
    assert client.get(f"/api/reports/app/reports/{stranger['id']}", headers=fam).status_code == 403
    assert client.post("/api/reports/app/family/confirm", json={"phone": "9100000012", "code": "123456"}, headers=fam).json()["name"] == "Sabita Ghosh"
    # patients cannot use staff endpoints
    assert client.get("/api/reports/queue", headers=me).status_code == 403
