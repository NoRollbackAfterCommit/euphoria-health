from .conftest import login


def test_health(client):
    assert client.get("/api/health").json()["ok"]


def test_sign_in_and_me(client):
    h = login(client, "9000000010")
    me = client.get("/api/auth/me", headers=h).json()
    assert me["full_name"] == "Dr. Arindam Bose"
    assert "doctor" in me["roles"]


def test_wrong_code(client):
    r = client.post("/api/auth/verify", json={"login": "9000000010", "code": "000000"})
    assert r.status_code == 401
