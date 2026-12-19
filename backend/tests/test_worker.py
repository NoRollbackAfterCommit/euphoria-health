"""Background worker: outbox and call scheduler ticks, safe claiming with SKIP LOCKED, and the API runs no loops."""
import os
import subprocess
import sys
from pathlib import Path

from app import outbox, worker
from app import telephony as tel
from app.db import engine, q1, scalar
from app.main import app
from app.modules import aftercare_calls

from .test_telephony import _due_call


def _queued_whatsapp(db) -> str:
    org = scalar(db, "select id from core.organisation limit 1")
    pid = scalar(db, "select id from core.patient where org_id=:o limit 1", o=org)
    return scalar(db, """insert into core.notification (org_id, patient_id, channel, title, body, status)
                         values (:o, :p, 'whatsapp', 'Worker test', 'Hello', 'queued') returning id""", o=org, p=pid)


def test_outbox_sends_queued_and_skips_rows_another_worker_holds():
    with engine.begin() as db:
        nid = _queued_whatsapp(db)
    with engine.connect() as other:  # another worker has claimed the row and is still sending it
        tx = other.begin()
        other.exec_driver_sql("select id from core.notification where id = %s for update", (str(nid),))
        outbox.send_queued()  # does not wait for the lock and does not send it twice
        with engine.begin() as db:
            assert scalar(db, "select status from core.notification where id=:n", n=nid) == "queued"
        tx.rollback()
    assert worker.tick()["outbox"] >= 1
    with engine.begin() as db:
        n = q1(db, "select status, sent_at from core.notification where id=:n", n=nid)
    assert n["status"] == "sent" and n["sent_at"]


def test_worker_places_due_calls_only_when_scheduler_on(monkeypatch):
    monkeypatch.setattr(tel, "_provider", tel.Simulated(seed="w", answer_rate=1, red_flag_rate=0, unclear_rate=0))
    monkeypatch.setattr(aftercare_calls, "in_hours", lambda s, at=None: True)
    with engine.begin() as db:
        c = _due_call(db)
    monkeypatch.setattr(tel.cfg, "call_scheduler", "off")
    assert "calls" not in worker.tick()
    monkeypatch.setattr(tel.cfg, "call_scheduler", "on")
    with engine.connect() as other:  # a call another worker is placing is skipped, not double-dialled
        tx = other.begin()
        other.exec_driver_sql("select id from aftercare.scheduled_call where id = %s for update", (str(c["id"]),))
        worker.tick()
        with engine.begin() as db:
            assert scalar(db, "select count(*) from aftercare.call_attempt where scheduled_call_id=:c", c=c["id"]) == 0
        tx.rollback()
    assert worker.tick()["calls"] >= 1
    with engine.begin() as db:
        assert scalar(db, "select count(*) from aftercare.call_attempt where scheduled_call_id=:c", c=c["id"]) == 1


def test_api_runs_no_background_loop_and_worker_cli_runs_once():
    assert app.router.lifespan_context.__name__ != "_scheduler" and not hasattr(aftercare_calls, "_loop")
    backend = Path(__file__).resolve().parents[1]
    out = subprocess.run([sys.executable, "-m", "app.worker", "--once"], cwd=backend, env={**os.environ, "EH_CALL_SCHEDULER": "off"},
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    assert "worker started: jobs outbox" in out.stderr and "worker stopped" in out.stderr
