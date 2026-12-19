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


@pytest.fixture
def count_queries():
    """`with count_queries() as n: ...; n[0]` is the number of SQL statements run inside the block."""
    from contextlib import contextmanager

    from sqlalchemy import event

    from app.db import engine

    @contextmanager
    def counting():
        n = [0]

        def bump(*_args, **_kw):
            n[0] += 1
        event.listen(engine, "before_cursor_execute", bump)
        try:
            yield n
        finally:
            event.remove(engine, "before_cursor_execute", bump)
    return counting
