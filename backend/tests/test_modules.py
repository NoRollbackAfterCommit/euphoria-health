"""Per-customer module switches (EH_MODULES): only enabled module routers mount; /auth/me and /health report them."""
from fastapi.testclient import TestClient

from app.config import MODULES, settings
from app.main import create_app

from .conftest import login


def test_all_modules_by_default(client, admin):
    assert client.get("/api/health").json()["modules"] == list(MODULES)
    assert client.get("/api/auth/me", headers=admin).json()["modules"] == list(MODULES)


def test_only_enabled_modules_mount(monkeypatch):
    monkeypatch.setattr(settings, "modules", "claims, Reports,unknown")
    c = TestClient(create_app())
    h = login(c, "9000000000")
    assert c.get("/api/health").json()["modules"] == ["reports", "claims"]  # canonical order, unknown names ignored
    assert c.get("/api/auth/me", headers=h).json()["modules"] == ["reports", "claims"]
    assert c.get("/api/claims/summary", headers=h).status_code == 200
    for off in ("/api/scribe/today", "/api/aftercare/summary", "/api/eldercare/homes", "/api/physio/overview", "/api/infection/overview"):
        assert c.get(off, headers=h).status_code == 404, off
    # platform and auth are always on; the suite home lists only enabled modules
    home = c.get("/api/platform/home", headers=h).json()
    assert {m["key"] for m in home["modules"]} == {"reports", "claims"}
