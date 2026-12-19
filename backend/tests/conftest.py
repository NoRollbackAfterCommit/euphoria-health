import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client():
    return TestClient(app)


def login(client, phone: str) -> dict:
    client.post("/api/auth/request-code", json={"login": phone})
    token = client.post("/api/auth/verify", json={"login": phone, "code": "123456"}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def admin(client):
    """Headers for the demo admin, who holds every staff role."""
    return login(client, "9000000000")
