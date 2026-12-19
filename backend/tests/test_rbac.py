"""Role-based access: core.role_permission decides which modules each person can open, change and approve."""
import pytest

from .conftest import login

ADMIN, SOMA, ARUP, LABTECH, PATHOLOGIST, NURSE = "9000000000", "9000000005", "9000000006", "9000000003", "9000000004", "9000000007"
COORD, HEAD, DOCTOR, RUPA, DEBJANI, AGENCY, INSTALLER, IT = (
    "9000000008", "9000000009", "9000000010", "9000000012", "9000000014", "9000000015", "9000000016", "9000000002")
PATIENT, FAMILY = "9100000001", "9100000002"

# A read-only screen for each module
HOME = {"platform": "/api/platform/users", "reports": "/api/reports/summary", "claims": "/api/claims/summary",
        "aftercare": "/api/aftercare/summary", "scribe": "/api/scribe/summary", "infection": "/api/infection/overview",
        "physio": "/api/physio/overview", "eldercare": "/api/eldercare/homes"}


@pytest.fixture(scope="module")
def h(client):
    cache: dict[str, dict] = {}

    def get(phone: str) -> dict:
        if phone not in cache:
            cache[phone] = login(client, phone)
        return cache[phone]
    return get


def test_admin_can_open_everything(client, h):
    me = client.get("/api/auth/me", headers=h(ADMIN)).json()
    assert set(me["permissions"]) == set(HOME)
    assert all(set(a) == {"view", "edit", "approve"} for a in me["permissions"].values())
    for module, path in HOME.items():
        assert client.get(path, headers=h(ADMIN)).status_code == 200, module


def test_soma_reads_claims_but_not_infection(client, h):
    me = client.get("/api/auth/me", headers=h(SOMA)).json()
    assert me["permissions"] == {"claims": ["edit", "view"], "reports": ["view"]}
    assert client.get("/api/claims/summary", headers=h(SOMA)).status_code == 200
    assert client.get("/api/claims/queue", headers=h(SOMA)).status_code == 200
    r = client.get("/api/infection/overview", headers=h(SOMA))
    assert r.status_code == 403 and "Infection Watch" in r.json()["detail"]
    for module in ("platform", "aftercare", "scribe", "physio", "eldercare"):
        assert client.get(HOME[module], headers=h(SOMA)).status_code == 403, module


def test_view_only_cannot_change(client, h):
    # Soma can read Lab Reports but not change a result; the lab technician can.
    assert client.get("/api/reports/summary", headers=h(SOMA)).status_code == 200
    assert client.put("/api/reports/settings/lab", json={}, headers=h(SOMA)).status_code == 403
    # A ward nurse sees Infection Watch but cannot decide on a cluster.
    clusters = client.get("/api/infection/clusters", headers=h(NURSE))
    assert clusters.status_code == 200
    r = client.post("/api/infection/clusters/00000000-0000-0000-0000-000000000000/decision",
                    json={"decision": "confirm", "reasons": ["x"]}, headers=h(NURSE))
    assert r.status_code == 403 and "Infection Watch" in r.json()["detail"]


def test_approve_needs_approve_permission(client, h):
    claims = client.get("/api/claims/queue", headers=h(ADMIN)).json()
    cid = claims[0]["id"]
    # Soma (edit) and a doctor (view) cannot approve a claim file; the billing manager holds "approve".
    assert client.post(f"/api/claims/{cid}/approve", headers=h(SOMA)).status_code == 403
    assert client.post(f"/api/claims/{cid}/approve", headers=h(DOCTOR)).status_code == 403
    assert "approve" in client.get("/api/auth/me", headers=h(ARUP)).json()["permissions"]["claims"]
    # Care coordinator edits aftercare but cannot sign off a script.
    scripts = client.get("/api/aftercare/scripts", headers=h(HEAD)).json()["items"]
    s = client.get(f"/api/aftercare/scripts/{scripts[0]['id']}", headers=h(HEAD)).json()
    r = client.post(f"/api/aftercare/scripts/{s['id']}/versions/{s['version']['id']}/sign-off", headers=h(COORD))
    assert r.status_code == 403 and "approve" in r.json()["detail"]


def test_every_persona_opens_their_own_module(client, h):
    own = {LABTECH: "reports", PATHOLOGIST: "reports", SOMA: "claims", ARUP: "claims", COORD: "aftercare", HEAD: "aftercare",
           DOCTOR: "scribe", RUPA: "infection", DEBJANI: "physio", AGENCY: "eldercare", INSTALLER: "eldercare", IT: "platform"}
    for phone, module in own.items():
        assert client.get(HOME[module], headers=h(phone)).status_code == 200, (phone, module)
    # The suite home and personal task list stay open to all staff
    for phone in own:
        assert client.get("/api/platform/home", headers=h(phone)).status_code == 200
    # Ward nurse scans claim documents from the staff phone app
    assert client.get("/api/claims/app/documents", headers=h(NURSE)).status_code == 200


def test_task_list_only_shows_permitted_modules(client, h):
    tasks = client.get("/api/platform/tasks", headers=h(SOMA)).json()["items"]
    me = client.get("/api/auth/me", headers=h(SOMA)).json()
    assert tasks and all(t["module"] in me["permissions"] or t["module"] == "platform" for t in tasks)
    admin_tasks = client.get("/api/platform/tasks", headers=h(ADMIN)).json()["items"]
    foreign = next(t for t in admin_tasks if t["module"] == "infection")
    assert client.get(f"/api/platform/tasks/{foreign['id']}", headers=h(SOMA)).status_code == 403
    assert client.post(f"/api/platform/tasks/{foreign['id']}/approve", json={}, headers=h(SOMA)).status_code == 403


def test_patient_sees_only_linked_people(client, h):
    assert client.get("/api/auth/me", headers=h(PATIENT)).json()["permissions"] == {}
    sent = client.get("/api/reports/queue?status=sent", headers=h(ADMIN)).json()
    stranger = next(r for r in sent if r["patient"]["name"] not in ("Mitali Das", "Gopal Biswas"))
    r = client.get(f"/api/reports/app/reports/{stranger['id']}", headers=h(PATIENT))
    assert r.status_code == 403
    assert client.post(f"/api/reports/app/reports/{stranger['id']}/share", headers=h(PATIENT)).status_code == 403
    own = client.get("/api/reports/app/reports", headers=h(PATIENT)).json()
    assert own["patient"]["name"] == "Mitali Das"
    other_pid = stranger["patient"]["id"]
    assert client.get(f"/api/reports/app/reports?patient_id={other_pid}", headers=h(PATIENT)).status_code == 403
    # family home: only linked people, and staff screens are closed to patients and family
    assert client.get(f"/api/platform/family-home?patient_id={other_pid}", headers=h(FAMILY)).json()["person"]["id"] != other_pid
    assert client.post("/api/platform/family-home/all-fine", json={"patient_id": other_pid}, headers=h(FAMILY)).status_code == 403
    for path in HOME.values():
        assert client.get(path, headers=h(PATIENT)).status_code == 403, path
