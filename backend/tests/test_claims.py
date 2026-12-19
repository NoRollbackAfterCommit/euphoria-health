"""Claims API: queue, start a claim, file, readiness check, compare, bill, approve, queries, outcomes, rules, ward-nurse app."""
from datetime import date, timedelta

from tests.conftest import login


def _queue(client, h):
    return {c["patient"]["name"]: c for c in client.get("/api/claims/queue", headers=h).json()}


def test_queue_and_summary(client, admin):
    s = client.get("/api/claims/summary", headers=admin).json()
    assert s["not_ready"] >= 2 and s["needs_fixes"] >= 3 and s["ready"] >= 2 and s["discharge_today"] >= 2
    assert s["next"]["patient"]["name"] == "Shefali Dey" and s["next"]["fix_count"] == 6
    rows = client.get("/api/claims/queue", headers=admin).json()
    assert rows[0]["readiness"] == "not_ready"
    assert {r["readiness"] for r in rows} == {"not_ready", "needs_fixes", "ready"}
    assert any(r["next_step"] == "Reference not recorded" for r in rows)
    gov = client.get("/api/claims/queue?scheme=private", headers=admin).json()
    assert gov and all(r["scheme"]["payer_kind"] != "government" for r in gov)
    assert all(r["package"]["code"] == "[PACKAGE CODE]" for r in rows)


def test_start_claim(client, admin):
    sch = client.get("/api/claims/schemes", headers=admin).json()
    pm = next(s for s in sch["schemes"] if s["key"] == "pmjay")
    pkg = next(p for p in pm["packages"] if p["name"].startswith("Thigh"))
    pre = client.post("/api/claims/checklist-preview", json={"package_id": pkg["id"]}, headers=admin).json()
    assert pre["version"] == 7 and len(pre["items"]) == 12 and pre["items"][0]["who"]
    pts = client.get("/api/claims/patients", headers=admin).json()
    p = next(x for x in pts if not x["has_claim"])
    r = client.post("/api/claims", json={"patient_id": p["id"], "encounter_id": p["encounter_id"], "scheme_id": pm["id"], "package_id": pkg["id"],
                                         "expected_discharge_on": str(date.today() + timedelta(days=3))}, headers=admin).json()
    assert r["documents"] == 12
    f = client.get(f"/api/claims/{r['id']}", headers=admin).json()
    assert f["counts"]["missing"] == 12 and f["step"] == 0


def test_file_check_compare_bill(client, admin):
    c = _queue(client, admin)["Shefali Dey"]
    f = client.get(f"/api/claims/{c['id']}", headers=admin).json()
    assert f["counts"]["missing"] == 1 and f["counts"]["unreadable"] == 1 and f["counts"]["present"] == 10
    assert f["documents"][0]["state"] == "missing" and f["documents"][0]["with_ward"]
    chk = client.get(f"/api/claims/{c['id']}/check", headers=admin).json()
    assert chk["check"]["verdict"] == "not_ready" and chk["total"] == 6 and chk["fixed"] == 0
    kinds = {x["kind"] for x in chk["findings"]}
    assert kinds == {"missing_document", "unreadable", "mismatch", "bill_outside_package"}
    mm = next(x for x in chk["findings"] if x["title"] == "The admission date differs")
    assert len(mm["sources"]) == 2
    cmp = client.get(f"/api/claims/findings/{mm['id']}/compare", headers=admin).json()
    assert len(cmp["sides"]) == 2 and cmp["sides"][0]["agrees_with"] >= 2 and cmp["sides"][1]["check_this"]
    assert cmp["total"] == 6 and len(cmp["choices"]) == 2
    d = client.post(f"/api/claims/findings/{mm['id']}/decide", json={"value": cmp["sides"][0]["value"], "send_to": "Billing"}, headers=admin).json()
    assert d["sent_to"] == "Billing"
    b = client.get(f"/api/claims/{c['id']}/bill", headers=admin).json()
    assert b["counts"]["outside_package"] == 2 and b["counts"]["unclear"] == 1 and b["totals"]["package_rate"] == "[RATE]"
    assert client.post(f"/api/claims/{c['id']}/bill/remove-request", json={}, headers=admin).json()["requested"] == 2
    doc = next(x for x in f["documents"] if x["document_id"])
    v = client.get(f"/api/claims/documents/{doc['document_id']}", headers=admin).json()
    assert v["pages"] >= 1
    # upload the missing document, take the photo again, then re-run the check
    missing = f["documents"][0]
    up = client.post(f"/api/claims/{c['id']}/documents/{missing['id']}/upload", files={"file": ("sticker.jpg", b"x" * 4000, "image/jpeg")}, headers=admin)
    assert up.json()["state"] == "present"
    chk2 = client.post(f"/api/claims/{c['id']}/check", headers=admin).json()
    assert chk2["total"] == 5


def test_approve_and_reference(client, admin):
    q = _queue(client, admin)
    ready = q["Sabita Ghosh"]
    p = client.get(f"/api/claims/{ready['id']}/pack", headers=admin).json()
    assert p["can_approve"] and p["fixed"] and p["documents"] and any(d["changed"] for d in p["documents"])
    soma = login(client, "9000000005")
    assert client.post(f"/api/claims/{ready['id']}/approve", headers=soma).status_code == 403
    assert client.post(f"/api/claims/{ready['id']}/reference", json={"reference": "X"}, headers=admin).status_code == 409
    a = client.post(f"/api/claims/{ready['id']}/approve", headers=admin).json()
    assert a["status"] == "approved"
    r = client.post(f"/api/claims/{ready['id']}/reference", json={"reference": "[REFERENCE] 123"}, headers=soma).json()
    assert r["status"] == "submitted"
    not_ready = q["Shefali Dey"]
    assert client.post(f"/api/claims/{not_ready['id']}/approve", headers=admin).status_code == 409
    lst = client.get("/api/claims/approvals/list", headers=admin).json()
    assert any(x["status"] == "approved" for x in lst)


def test_queries(client, admin):
    qs = client.get("/api/claims/queries/list", headers=admin).json()
    assert len([x for x in qs if x["status"] == "open"]) >= 3 and qs[0]["due_soon"]
    d = client.get(f"/api/claims/queries/{qs[0]['id']}", headers=admin).json()
    assert d["reply"]["checks"] == 1 and len(d["attachments"]) == 3
    assert any(s["type"] == "source" for s in d["reply"]["segments"])
    other = next(x for x in qs if x["id"] != qs[0]["id"])
    dr = client.post(f"/api/claims/queries/{other['id']}/draft", json={"template_key": "query.document_again"}, headers=admin).json()
    assert dr["reply"]["status"] == "draft" and "[Local AI draft]" not in dr["reply"]["body"]
    page = d["available_pages"][0]["page_id"]
    e = client.put(f"/api/claims/replies/{d['reply']['id']}", json={"add_page_ids": [page]}, headers=admin).json()
    assert len(e["attachments"]) >= 3
    ap = client.post(f"/api/claims/replies/{d['reply']['id']}/approve", headers=admin).json()
    assert ap["reply"]["status"] == "approved" and ap["reply"]["checks"] == 0 and ap["query"]["status"] == "replied"


def test_outcomes_and_rules(client, admin):
    o = client.get("/api/claims/outcomes/summary?period=90", headers=admin).json()
    assert o["sent"] > 50 and o["came_back"] >= 10 and o["reasons"][0]["code"] == "missing_doc"
    assert o["focus"]["department"] and o["departments"][0]["amount_at_risk"] == "[AMOUNT]"
    gov = client.get("/api/claims/outcomes/summary?period=90&payer=government", headers=admin).json()
    assert gov["sent"] < o["sent"]
    rules = client.get("/api/claims/rules/list", headers=admin).json()
    states = {r["state"] for r in rules}
    assert {"draft", "waiting", "in_use"} <= states
    draft = next(r for r in rules if r["state"] == "draft")
    d = client.get(f"/api/claims/rules/{draft['id']}", headers=admin).json()
    assert d["version"] == 8 and d["in_use_version"] == 7
    implant = next(i for i in d["items"] if i["doc_type"] == "implant_invoice")
    assert implant["changed"].get("ask_at") == "At discharge"
    items = [{k: v for k, v in i.items() if k not in ("changed", "new", "label")} for i in d["items"]]
    s = client.put(f"/api/claims/rules/{draft['id']}/draft", json={"items": items, "change_note": "edit"}, headers=admin).json()
    assert s["version"] == 8
    assert client.post(f"/api/claims/rules/{draft['id']}/submit", headers=admin).json()["state"] == "waiting"
    assert client.post(f"/api/claims/rules/{draft['id']}/approve", headers=admin).json()["version"] == 8


def test_nurse_app(client):
    nurse = login(client, "9000000007")
    docs = client.get("/api/claims/app/documents", headers=nurse).json()
    assert docs["groups"] and docs["groups"][0]["urgent"]
    items = [i for g in docs["groups"] for i in g["items"]]
    assert any(i["take_again"] for i in items) and any(i["from_query"] for i in items)
    item = next(i for i in items if not i["from_query"])
    bad = client.post("/api/claims/app/capture", data={"request_id": item["request_id"], "simulate": "blurred"},
                      files={"file": ("p.jpg", b"x" * 5000, "image/jpeg")}, headers=nurse).json()
    assert bad["result"] == "failed" and not bad["sent"] and bad["tip"]
    ok = client.post("/api/claims/app/capture", data={"request_id": item["request_id"]}, files={"file": ("p.jpg", b"x" * 5000, "image/jpeg")}, headers=nurse).json()
    assert ok["result"] == "passed" and ok["sent"]
    sent = client.get("/api/claims/app/documents?tab=sent", headers=nurse).json()
    assert sent["counts"]["sent_today"] >= 1
    g = docs["groups"][0]
    pr = client.get(f"/api/claims/app/claims/{g['claim_id']}/progress", headers=nurse).json()
    assert pr["total"] >= 9 and pr["timeline"] and len(pr["segments"]) == pr["total"]
    qt = next(i for i in items if i["from_query"])
    t = client.get(f"/api/claims/app/query-tasks/{qt['task_id']}", headers=nurse).json()
    assert t["query"]["query_text"] and t["where"]
    assert client.post(f"/api/claims/app/query-tasks/{qt['task_id']}/cannot-find", json={}, headers=nurse).json()["status"] == "dismissed"
    patient = login(client, "9100000001")
    assert client.get("/api/claims/app/documents", headers=patient).status_code == 403


def test_rules_add_document(client, admin):
    rules = client.get("/api/claims/rules/list", headers=admin).json()
    in_use = [r for r in rules if r["state"] == "in_use"]
    pack, other = in_use[0], in_use[1]
    d = client.get(f"/api/claims/rules/{pack['id']}", headers=admin).json()
    assert d["catalogue"] and all(c["doc_type"] not in {i["doc_type"] for i in d["items"]} for c in d["catalogue"])
    assert any(o["id"] == other["id"] for o in d["other_packs"])
    body = {"label": "GP referral letter", "stage": "preauth", "mandatory": False, "who": "Treating doctor", "ask_at": "At admission",
            "if_missing": "needs_fixes", "trigger": "Referred from outside", "also_pack_ids": [other["id"]]}
    r = client.post(f"/api/claims/rules/{pack['id']}/documents", json=body, headers=admin)
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["state"] == "draft" and s["version"] == d["version"] + 1 and s["change_note"] == "Added: GP referral letter"
    new = next(i for i in s["items"] if i["doc_type"] == "gp_referral_letter")
    assert new["new"] and new["label"] == "GP referral letter" and new["mandatory"] is False and new["stage"] == "preauth"
    assert new["who"] == "Treating doctor" and new["if_missing"] == "needs_fixes" and new["trigger"] == "Referred from outside"
    assert sum(1 for i in s["items"] if i["new"] or i["changed"]) == 1  # only the added document is highlighted
    assert [a["id"] for a in s["added_to"]] == [pack["id"], other["id"]]
    o = client.get(f"/api/claims/rules/{other['id']}", headers=admin).json()
    assert o["state"] == "draft" and any(i["doc_type"] == "gp_referral_letter" and i["new"] for i in o["items"])
    # a catalogue document keeps its standard label; a duplicate is refused
    s2 = client.post(f"/api/claims/rules/{pack['id']}/documents", json={"label": d["catalogue"][0]["label"]}, headers=admin).json()
    assert s2["version"] == s["version"] and any(i["doc_type"] == d["catalogue"][0]["doc_type"] and i["new"] for i in s2["items"])
    assert client.post(f"/api/claims/rules/{pack['id']}/documents", json={"label": "GP referral letter"}, headers=admin).status_code == 409
    # editing the draft afterwards keeps the custom label
    items = [{k: v for k, v in i.items() if k not in ("changed", "new")} for i in s2["items"]]
    s3 = client.put(f"/api/claims/rules/{pack['id']}/draft", json={"items": items}, headers=admin).json()
    assert next(i for i in s3["items"] if i["doc_type"] == "gp_referral_letter")["label"] == "GP referral letter"
    from sqlalchemy import text

    from app.db import engine
    with engine.connect() as c:
        n = c.execute(text("select count(*) from core.audit_log where action = 'rules.document_added' and subject_id = any(cast(:ids as uuid[]))"),
                      {"ids": [pack["id"], other["id"]]}).scalar()
    assert n == 3
    # a version waiting for approval cannot take new documents
    waiting = next(r for r in rules if r["state"] == "waiting")
    assert client.post(f"/api/claims/rules/{waiting['id']}/documents", json={"label": "Extra"}, headers=admin).status_code == 409
    client.delete(f"/api/claims/rules/{pack['id']}/draft", headers=admin)
    client.delete(f"/api/claims/rules/{other['id']}/draft", headers=admin)
