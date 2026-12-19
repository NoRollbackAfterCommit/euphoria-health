"""Deliver one-time sign-in codes by SMS (console, MSG91, Twilio) or email (console, SMTP).

Chosen by settings: EH_SMS_PROVIDER and EH_EMAIL_PROVIDER. Keys, sender ids and templates come from
environment variables only (see README "Sign-in codes by SMS"). The code itself is never stored or returned
by the API; only these senders see it.
"""
import logging
import re
import smtplib
from email.message import EmailMessage

import httpx

from .config import settings

log = logging.getLogger("euphoria.sms")


class DeliveryError(RuntimeError):
    """The provider refused or could not be reached. The message is safe to store (no code, no keys)."""


def sign_in_text(code: str) -> str:
    mins = max(1, settings.otp_ttl_seconds // 60)
    return f"{code} is your Euphoria Health sign-in code. It expires in {mins} minutes. Do not share it with anyone."


def to_e164(phone: str) -> str:
    digits = re.sub(r"\D", "", phone)
    if len(digits) == 10:
        digits = settings.sms_country_code + digits
    return "+" + digits


# ------------------------------------------------------------------ SMS providers

def _console_sms(phone: str, code: str) -> str:
    # Development: the code goes to the server log instead of a phone.
    log.warning("[sms:console] to %s: %s", phone, sign_in_text(code))
    return "console"


def _msg91(phone: str, code: str) -> str:
    if not (settings.msg91_auth_key and settings.msg91_template_id):
        raise DeliveryError("MSG91 is not configured (EH_MSG91_AUTH_KEY, EH_MSG91_TEMPLATE_ID)")
    params = {"template_id": settings.msg91_template_id, "mobile": to_e164(phone).lstrip("+"), "otp": code}
    if settings.msg91_sender_id:
        params["sender"] = settings.msg91_sender_id
    try:
        r = httpx.post(settings.msg91_url, params=params, headers={"authkey": settings.msg91_auth_key, "accept": "application/json"},
                       timeout=settings.sms_timeout_seconds)
    except httpx.HTTPError as e:
        raise DeliveryError(f"MSG91 unreachable: {type(e).__name__}") from None
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code >= 400 or body.get("type") == "error":
        raise DeliveryError(f"MSG91 refused the message ({r.status_code}): {str(body.get('message', ''))[:200]}")
    return str(body.get("request_id") or "msg91")


def _twilio(phone: str, code: str) -> str:
    sid, token, sender = settings.twilio_account_sid, settings.twilio_auth_token, settings.twilio_from
    if not (sid and token and sender):
        raise DeliveryError("Twilio is not configured (EH_TWILIO_ACCOUNT_SID, EH_TWILIO_AUTH_TOKEN, EH_TWILIO_FROM)")
    data = {"To": to_e164(phone), "Body": sign_in_text(code)}
    data["MessagingServiceSid" if sender.startswith("MG") else "From"] = sender
    try:
        r = httpx.post(f"{settings.twilio_url}/Accounts/{sid}/Messages.json", data=data, auth=(sid, token), timeout=settings.sms_timeout_seconds)
    except httpx.HTTPError as e:
        raise DeliveryError(f"Twilio unreachable: {type(e).__name__}") from None
    if r.status_code >= 400:
        msg = r.json().get("message", "") if r.headers.get("content-type", "").startswith("application/json") else ""
        raise DeliveryError(f"Twilio refused the message ({r.status_code}): {str(msg)[:200]}")
    return str(r.json().get("sid") or "twilio")


SMS_PROVIDERS = {"console": _console_sms, "msg91": _msg91, "twilio": _twilio}


def send_sms_code(phone: str, code: str) -> str:
    """Send the code; returns a provider reference. Raises DeliveryError on failure."""
    fn = SMS_PROVIDERS.get(settings.sms_provider.strip().lower())
    if fn is None:
        raise DeliveryError(f"Unknown SMS provider {settings.sms_provider!r} (use console, msg91 or twilio)")
    return fn(phone, code)


# ------------------------------------------------------------------ Email providers

def _console_email(email: str, code: str) -> str:
    log.warning("[email:console] to %s: %s", email, sign_in_text(code))
    return "console"


def _smtp(email: str, code: str) -> str:
    if not (settings.smtp_host and settings.smtp_from):
        raise DeliveryError("SMTP is not configured (EH_SMTP_HOST, EH_SMTP_FROM)")
    msg = EmailMessage()
    msg["Subject"] = "Your Euphoria Health sign-in code"
    msg["From"], msg["To"] = settings.smtp_from, email
    msg.set_content(sign_in_text(code))
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=settings.sms_timeout_seconds) as s:
            if settings.smtp_starttls:
                s.starttls()
            if settings.smtp_user:
                s.login(settings.smtp_user, settings.smtp_password)
            s.send_message(msg)
    except (OSError, smtplib.SMTPException) as e:
        raise DeliveryError(f"Email not sent: {type(e).__name__}") from None
    return "smtp"


EMAIL_PROVIDERS = {"console": _console_email, "smtp": _smtp}


def send_email_code(email: str, code: str) -> str:
    fn = EMAIL_PROVIDERS.get(settings.email_provider.strip().lower())
    if fn is None:
        raise DeliveryError(f"Unknown email provider {settings.email_provider!r} (use console or smtp)")
    return fn(email, code)


def send_code(login: str, code: str) -> str:
    return send_email_code(login, code) if "@" in login else send_sms_code(login, code)
