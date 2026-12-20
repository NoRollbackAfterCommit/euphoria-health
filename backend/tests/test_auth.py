from .conftest import login


def test_health(client):
    assert client.get("/api/health").json()["ok"]


def test_health_reports_deployment_and_ai_mode(client, monkeypatch):
    """Public, so the sign-in page can word "nothing leaves the hospital" honestly."""
    from app.config import settings
    h = client.get("/api/health").json()
    assert h["deployment"] == "hospital" and h["ai_mode"] == "stub" and "engines" in h
    brief = client.get("/api/health?probe=false").json()
    assert brief["deployment"] == "hospital" and brief["ai_mode"] == "stub" and "engines" not in brief
    monkeypatch.setattr(settings, "deployment", " Cloud ")
    assert client.get("/api/health?probe=false").json()["deployment"] == "cloud"
    monkeypatch.setattr(settings, "deployment", "somewhere")  # unknown values count as hospital
    assert client.get("/api/health?probe=false").json()["deployment"] == "hospital"
    monkeypatch.setattr(settings, "stt_backend", "whisper")
    assert client.get("/api/health?probe=false").json()["ai_mode"] == "partial"
    for k, v in {"ai_backend": "ollama", "doc_backend": "paddleocr", "tts_backend": "http"}.items():
        monkeypatch.setattr(settings, k, v)
    assert client.get("/api/health?probe=false").json()["ai_mode"] == "local"


def test_sign_in_and_me(client):
    h = login(client, "9000000010")
    me = client.get("/api/auth/me", headers=h).json()
    assert me["full_name"] == "Dr. Arindam Bose"
    assert "doctor" in me["roles"]


def test_wrong_code(client):
    r = client.post("/api/auth/verify", json={"login": "9000000010", "code": "000000"})
    assert r.status_code == 401


# ------------------------------------------------------------------ one-time codes by SMS

import logging  # noqa: E402

import pytest  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app import sms  # noqa: E402
from app.config import settings  # noqa: E402
from app.db import engine  # noqa: E402
from app.modules import auth as auth_mod  # noqa: E402

PHONE = "9000000012"  # Sr. Rupa Saha


@pytest.fixture
def sent(monkeypatch):
    """Capture codes handed to the SMS provider (the console provider still runs)."""
    box: list[str] = []
    real = sms.SMS_PROVIDERS["console"]

    def capture(phone, code):
        box.append(code)
        return real(phone, code)
    monkeypatch.setitem(sms.SMS_PROVIDERS, "console", capture)
    monkeypatch.setattr(settings, "sms_provider", "console")
    return box


@pytest.fixture
def prod(monkeypatch):
    monkeypatch.setattr(settings, "env", "prod")
    monkeypatch.setattr(settings, "otp_rate_limit", False)  # rate limits have their own test


def _sql(sql, **p):
    with engine.begin() as c:
        return c.execute(text(sql), p).scalar()


def _uid(phone):
    return _sql("select id from core.app_user where phone = :p", p=phone)


def _audits(phone, action):
    return _sql("select count(*) from core.audit_log where user_id = :u and action = :a", u=_uid(phone), a=action)


def test_console_provider_sends_and_code_is_hashed(client, sent, prod, caplog):
    with caplog.at_level(logging.WARNING, logger="euphoria.sms"):
        r = client.post("/api/auth/request-code", json={"login": PHONE})
    assert r.status_code == 200 and r.json()["sent"] and r.json()["expires_in"] == 300
    code = sent[-1]
    assert len(code) == 6 and code.isdigit()
    assert code not in r.text  # never returned
    assert any(code in m and PHONE in m for m in caplog.messages)  # console provider logged it
    row = _sql("""select json_build_object('ch', channel, 'st', status, 'b', body, 'u', user_id) from core.notification
                  where subject_id = :u and title = 'Sign-in code' order by created_at desc limit 1""", u=_uid(PHONE))
    assert row["ch"] == "sms" and row["st"] == "sent" and row["u"] is None and row["b"].startswith("otp:") and code not in row["b"]
    before = _audits(PHONE, "sign_in.success")
    assert client.post("/api/auth/verify", json={"login": PHONE, "code": code}).status_code == 200
    assert _audits(PHONE, "sign_in.success") == before + 1
    # a used code cannot be used again
    assert client.post("/api/auth/verify", json={"login": PHONE, "code": code}).status_code == 401


def test_prod_rejects_fixed_dev_code(client, sent, prod, monkeypatch):
    monkeypatch.setattr(auth_mod, "new_code", lambda: "654321")
    client.post("/api/auth/request-code", json={"login": PHONE})
    assert client.post("/api/auth/verify", json={"login": PHONE, "code": "123456"}).status_code == 401
    assert client.post("/api/auth/verify", json={"login": PHONE, "code": "654321"}).status_code == 200
    # without any code requested the fixed code is refused too
    assert client.post("/api/auth/verify", json={"login": "9000000014", "code": "123456"}).status_code == 401


def test_dev_mode_keeps_fixed_code(client, monkeypatch):
    monkeypatch.setattr(settings, "env", "dev")
    assert client.post("/api/auth/verify", json={"login": "9000000014", "code": "123456"}).status_code == 200


def test_code_expires(client, sent, prod):
    client.post("/api/auth/request-code", json={"login": PHONE})
    _sql("""update core.notification set created_at = now() - interval '6 minutes'
            where subject_id = :u and title = 'Sign-in code' and status = 'sent' returning id""", u=_uid(PHONE))
    r = client.post("/api/auth/verify", json={"login": PHONE, "code": sent[-1]})
    assert r.status_code == 401 and "expired" in r.json()["detail"]


def test_wrong_code_attempt_limit(client, sent, prod):
    client.post("/api/auth/request-code", json={"login": PHONE})
    good = sent[-1]
    bad = "000000" if good != "000000" else "111111"
    before = _audits(PHONE, "sign_in.failed")
    codes = [client.post("/api/auth/verify", json={"login": PHONE, "code": bad}).status_code for _ in range(5)]
    assert codes == [401, 401, 401, 401, 429]
    assert _audits(PHONE, "sign_in.failed") == before + 5
    # the right code no longer works once the limit is reached
    assert client.post("/api/auth/verify", json={"login": PHONE, "code": good}).status_code == 401


def test_new_request_replaces_old_code(client, sent, prod):
    client.post("/api/auth/request-code", json={"login": PHONE})
    first = sent[-1]
    client.post("/api/auth/request-code", json={"login": PHONE})
    if sent[-1] != first:
        assert client.post("/api/auth/verify", json={"login": PHONE, "code": first}).status_code == 401
    assert client.post("/api/auth/verify", json={"login": PHONE, "code": sent[-1]}).status_code == 200


def test_rate_limit(client, sent, prod, monkeypatch):
    monkeypatch.setattr(settings, "otp_rate_limit", True)
    phone = "9000000014"
    _sql("delete from core.notification where subject_id = :u and title = 'Sign-in code' returning 1", u=_uid(phone))
    assert client.post("/api/auth/request-code", json={"login": phone}).status_code == 200
    r = client.post("/api/auth/request-code", json={"login": phone})
    assert r.status_code == 429 and int(r.headers["Retry-After"]) <= 30 and len(sent) == 1
    # past the 30-second wait, but at most 5 per hour
    for _ in range(4):
        _sql("update core.notification set created_at = created_at - interval '31 seconds' where subject_id = :u and title = 'Sign-in code' returning 1", u=_uid(phone))
        assert client.post("/api/auth/request-code", json={"login": phone}).status_code == 200
    _sql("update core.notification set created_at = created_at - interval '31 seconds' where subject_id = :u and title = 'Sign-in code' returning 1", u=_uid(phone))
    r = client.post("/api/auth/request-code", json={"login": phone})
    assert r.status_code == 429 and "hour" in r.json()["detail"]
    # rate limits are off by default in development
    monkeypatch.setattr(settings, "otp_rate_limit", None)
    monkeypatch.setattr(settings, "env", "dev")
    assert client.post("/api/auth/request-code", json={"login": phone}).status_code == 200


def test_provider_failure_and_config(client, monkeypatch, prod):
    monkeypatch.setattr(settings, "sms_provider", "twilio")
    monkeypatch.setattr(settings, "twilio_account_sid", "")
    r = client.post("/api/auth/request-code", json={"login": PHONE})
    assert r.status_code == 502
    err = _sql("select error from core.notification where subject_id = :u and title = 'Sign-in code' order by created_at desc limit 1", u=_uid(PHONE))
    assert "Twilio is not configured" in err


def test_twilio_and_msg91_requests(monkeypatch):
    calls = []

    class Resp:
        status_code, headers = 201, {"content-type": "application/json"}

        def json(self):
            return {"sid": "SM1", "request_id": "r1", "type": "success"}
    monkeypatch.setattr(sms.httpx, "post", lambda url, **kw: calls.append((url, kw)) or Resp())
    for k, v in {"twilio_account_sid": "AC1", "twilio_auth_token": "tok", "twilio_from": "+15550001111",
                 "msg91_auth_key": "key", "msg91_template_id": "tpl"}.items():
        monkeypatch.setattr(settings, k, v)
    monkeypatch.setattr(settings, "sms_provider", "twilio")
    assert sms.send_sms_code("9000000012", "424242") == "SM1"
    url, kw = calls[-1]
    assert url.endswith("/Accounts/AC1/Messages.json") and kw["data"]["To"] == "+919000000012" and "424242" in kw["data"]["Body"]
    monkeypatch.setattr(settings, "sms_provider", "msg91")
    assert sms.send_sms_code("9000000012", "424242") == "r1"
    url, kw = calls[-1]
    assert kw["params"]["otp"] == "424242" and kw["params"]["mobile"] == "919000000012" and kw["headers"]["authkey"] == "key"
