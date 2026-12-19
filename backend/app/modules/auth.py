"""Sign in: hospital, phone or email, and a six-digit code. No passwords exist.

One-time codes
--------------
`request-code` makes a random 6-digit code, sends it (app/sms.py: console, MSG91 or Twilio; email by console or
SMTP) and stores only an HMAC of it. `verify` checks it. Rules: one active code per user (a new request replaces
the old one), valid for EH_OTP_TTL_SECONDS (300), at most EH_OTP_MAX_ATTEMPTS (5) wrong tries, and requests are
rate-limited (one per EH_OTP_RESEND_SECONDS, EH_OTP_MAX_PER_HOUR per hour) outside development.

Where codes live: core.notification, with no schema change. A code row is
    channel 'sms' (email logins: 'in_app', as the channel check has no 'email'), title 'Sign-in code',
    user_id NULL (so it never shows in anyone's alerts or unread counts, which all filter on user_id),
    subject_table 'core.app_user', subject_id = the user, body = 'otp:' + HMAC-SHA256(secret, row id + code),
    status queued -> sent (active) -> read (used) | failed (error: replaced, expired, too many wrong tries, or
    the provider's error), created_at = issue time (expiry is created_at + TTL).
Wrong tries are counted from core.audit_log ('sign_in.failed' rows whose subject is the code row), so every try is
audited and the count survives restarts and works across several API workers. A process-local store would not.

Development (EH_ENV=dev, the default) also accepts EH_DEV_OTP_CODE (123456) so demos, tests, e2e and the mobile
app work without a phone; any other EH_ENV rejects it. The code is never returned by the API.
"""
import hashlib
import hmac
import logging
import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.engine import Connection

from .. import sms
from ..audit import audit
from ..auth import CurrentUser, current_user, issue_token, load_user
from ..common import or_404
from ..config import settings
from ..db import engine, get_db, q, q1, run, scalar

router = APIRouter(prefix="/auth", tags=["auth"])
log = logging.getLogger("euphoria.auth")
CODE_TITLE = "Sign-in code"
WRONG = "That code is not right. Check it or send a new one."


class CodeRequest(BaseModel):
    login: str  # phone or email


class VerifyRequest(BaseModel):
    login: str
    code: str


def _find(db: Connection, login: str):
    return q1(db, """select id, org_id, phone, email from core.app_user
                     where (phone = :l or lower(email) = lower(:l)) and status = 'active' limit 1""", l=login.strip())


def new_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def code_hash(row_id, code: str) -> str:
    return "otp:" + hmac.new(settings.jwt_secret.encode(), f"{row_id}:{code}".encode(), hashlib.sha256).hexdigest()


def _active_code(db: Connection, user_id, lock: bool = False):
    return q1(db, f"""select id, body, created_at, created_at < now() - make_interval(secs => :ttl) as expired
                      from core.notification
                      where subject_table = 'core.app_user' and subject_id = :u and title = :t and user_id is null and status = 'sent'
                      order by created_at desc limit 1{" for update" if lock else ""}""",
              u=user_id, t=CODE_TITLE, ttl=settings.otp_ttl_seconds)


def _close(db: Connection, row_id, status: str, error: str | None = None) -> None:
    run(db, """update core.notification set status = :s, error = :e, read_at = case when :s = 'read' then now() else read_at end
               where id = :id""", s=status, e=error, id=row_id)


@router.get("/organisations")
def organisations(db: Connection = Depends(get_db)):
    return q(db, "select id, name, kind, city from core.organisation order by name")


@router.post("/request-code")
def request_code(body: CodeRequest):
    login = body.login.strip()
    with engine.begin() as db:
        u = or_404(_find(db, login), "We could not find that phone or email. Ask your administrator to invite you.")
        run(db, "select id from core.app_user where id = :id for update", id=u["id"])  # one request per user at a time
        if settings.otp_rate_limited:
            recent = q1(db, """select count(*) filter (where created_at > now() - make_interval(secs => :rs)) as burst,
                                      count(*) as hour, max(created_at) as last,
                                      ceil(extract(epoch from max(created_at) + make_interval(secs => :rs) - now()))::int as wait
                               from core.notification where subject_table = 'core.app_user' and subject_id = :u and title = :t
                                and created_at > now() - interval '1 hour'""",
                        u=u["id"], t=CODE_TITLE, rs=settings.otp_resend_seconds)
            if recent["burst"]:
                raise HTTPException(429, f"A code was just sent. Wait {max(1, recent['wait'])} seconds before asking again.",
                                    headers={"Retry-After": str(max(1, recent["wait"]))})
            if recent["hour"] >= settings.otp_max_per_hour:
                raise HTTPException(429, "Too many codes asked for this hour. Try again later.", headers={"Retry-After": "3600"})
        run(db, """update core.notification set status = 'failed', error = 'replaced by a newer code'
                   where subject_table = 'core.app_user' and subject_id = :u and title = :t and user_id is null and status in ('queued','sent')""",
            u=u["id"], t=CODE_TITLE)
        by_email = "@" in login
        to = (u["email"] if by_email else u["phone"]) or login
        rid, code = uuid.uuid4(), new_code()
        run(db, """insert into core.notification (id, org_id, channel, title, body, subject_table, subject_id, status)
                   values (:id, :o, :ch, :t, :b, 'core.app_user', :u, 'queued')""",
            id=rid, o=u["org_id"], ch="in_app" if by_email else "sms", t=CODE_TITLE, b=code_hash(rid, code), u=u["id"])
        try:
            sms.send_code(to, code)
        except sms.DeliveryError as e:
            log.error("sign-in code not delivered: %s", e)
            _close(db, rid, "failed", str(e)[:500])
            failed = True
        else:
            run(db, "update core.notification set status = 'sent', sent_at = now() where id = :id", id=rid)
            failed = False
    if failed:
        raise HTTPException(502, "We could not send the code just now. Try again in a minute.")
    return {"sent": True, "digits": 6, "channel": "email" if by_email else "sms",
            "expires_in": settings.otp_ttl_seconds, "resend_in": settings.otp_resend_seconds if settings.otp_rate_limited else 0}


@router.post("/verify")
def verify(body: VerifyRequest):
    code = body.code.strip()
    token, error = None, (401, WRONG)
    with engine.begin() as db:
        u = _find(db, body.login)
        if not u:
            raise HTTPException(401, WRONG)
        user: CurrentUser | None = load_user(db, u["id"])
        row = _active_code(db, u["id"], lock=True)
        if settings.is_dev and settings.dev_otp_code and hmac.compare_digest(code, settings.dev_otp_code):
            ok, method = True, "dev_code"
        elif row is None:
            ok, method, error = False, "no_code", (401, "There is no active code. Send a new one.")
        elif row["expired"]:
            _close(db, row["id"], "failed", "expired")
            ok, method, error = False, "expired", (401, "This code has expired. Send a new one.")
        else:
            ok, method = hmac.compare_digest(code_hash(row["id"], code), row["body"]), "code"
            if not ok:
                tries = scalar(db, "select count(*) from core.audit_log where action = 'sign_in.failed' and subject_id = :r", r=row["id"]) + 1
                left = settings.otp_max_attempts - tries
                if left <= 0:
                    _close(db, row["id"], "failed", "too many wrong tries")
                    error = (429, "Too many wrong tries. Send a new code.")
                else:
                    error = (401, f"That code is not right. {left} {'try' if left == 1 else 'tries'} left.")
        subject = ("core.notification", row["id"]) if row is not None and method != "dev_code" else ("core.app_user", u["id"])
        if ok:
            if row is not None and method == "code":
                _close(db, row["id"], "read")
            run(db, "update core.app_user set last_sign_in_at = now() where id = :id", id=u["id"])
            token = issue_token(u["id"])
        if user is not None:
            audit(db, user, "platform", "sign_in.success" if ok else "sign_in.failed", *subject,
                  after={"method": method, "channel": "email" if "@" in body.login else "sms"})
    if token is None:
        raise HTTPException(error[0], error[1])
    return {"token": token}


@router.get("/me")
def me(user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    org = q1(db, "select id, name, city from core.organisation where id = :id", id=user.org_id)
    return {"id": user.id, "full_name": user.full_name, "kind": user.kind, "roles": user.roles,
            "language": user.language, "organisation": org,
            # product modules switched on for this installation (EH_MODULES); the web and phone apps hide the rest.
            "modules": settings.enabled_modules,
            # module -> actions the user's roles allow ("view", "edit", "approve"); the web hides what is not allowed.
            "permissions": {m: sorted(a) for m, a in sorted(user.permissions.items())} if user.kind == "staff" else {}}
