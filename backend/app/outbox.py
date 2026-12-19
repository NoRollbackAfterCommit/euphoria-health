"""Outbox: notifications queued in core.notification (WhatsApp, SMS, push) are delivered by the worker, not the API.

Each tick claims a batch with `FOR UPDATE SKIP LOCKED`, so several workers never send the same message twice.
EH_OUTBOX_PROVIDER=console (default) logs each message instead of sending it; a real WhatsApp/SMS/push sender plugs into
SENDERS. Sign-in codes are not queued here: app/modules/auth.py sends them inline.
"""
import logging
from collections.abc import Callable

from .config import settings
from .db import engine, q, run

log = logging.getLogger("euphoria.outbox")
CHANNELS = ("whatsapp", "sms", "push")


class DeliveryError(RuntimeError):
    """The message could not be sent; the text is stored on the notification (no keys)."""


def _console(n: dict) -> None:
    log.info("outbox[console] %s notification %s: %s", n["channel"], n["id"], n["title"])


SENDERS: dict[str, Callable[[dict], None]] = {"console": _console}


def send_queued(limit: int = 50) -> int:
    """Deliver up to `limit` queued notifications; returns how many were handled (sent or failed)."""
    send = SENDERS.get(settings.outbox_provider.strip().lower(), _console)
    with engine.begin() as db:
        rows = q(db, """select id, org_id, user_id, patient_id, channel, title, body, subject_table, subject_id from core.notification
                        where status = 'queued' and channel = any(:ch) and subject_table is distinct from 'core.app_user'
                        order by created_at limit :n for update skip locked""", ch=list(CHANNELS), n=limit)
        for n in rows:
            try:
                send(n)
            except DeliveryError as e:
                run(db, "update core.notification set status = 'failed', error = :e where id = :id", e=str(e)[:500], id=n["id"])
            else:
                run(db, "update core.notification set status = 'sent', sent_at = now(), error = null where id = :id", id=n["id"])
    return len(rows)
