"""Telephony providers for automated aftercare calls. The call engine lives in app/modules/aftercare_calls.py.

EH_TELEPHONY=simulated  (default) answers in-process, deterministically from EH_TELEPHONY_SEED: some red flags, some missed.
EH_TELEPHONY=asterisk   Asterisk ARI over HTTP: originate to a SIP trunk, play prompts, record replies, hang up.
                        ARI events reach POST /api/aftercare/telephony/webhook through a small relay (docs/TELEPHONY.md).
EH_TELEPHONY=exotel     Exotel cloud telephony: connect the patient to an Exotel flow; the flow posts digits and status back.

A provider turns engine commands (originate, prompt, hangup) into provider calls, and provider callbacks into the
engine's normalised events: {"event": "answered" | "dtmf" | "speech" | "ended", "attempt_id", "digit", "text",
"recording_uri", "question_key", "result", "duration_s"}. Credentials come from environment variables only.
"""
import hashlib
import logging
import re
from dataclasses import dataclass, field

import httpx
from pydantic_settings import BaseSettings, SettingsConfigDict

log = logging.getLogger("euphoria.telephony")


class TelephonySettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EH_", env_file=".env", extra="ignore")

    telephony: str = "simulated"
    telephony_seed: str = "meghna"
    telephony_webhook_secret: str = ""
    telephony_timeout_seconds: float = 10.0
    call_scheduler: str = "off"  # "on" runs due calls every minute (asyncio task at startup)
    asterisk_url: str = "http://localhost:8088"  # ARI base, without /ari
    asterisk_user: str = ""
    asterisk_password: str = ""
    asterisk_app: str = "euphoria-aftercare"  # Stasis application name
    asterisk_endpoint: str = "PJSIP/{number}@trunk"  # dial string; {number} is the patient's E.164 number without +
    asterisk_caller_id: str = ""
    exotel_sid: str = ""
    exotel_api_key: str = ""
    exotel_api_token: str = ""
    exotel_subdomain: str = "api.exotel.com"  # api.in.exotel.com for the Mumbai cluster
    exotel_caller_id: str = ""  # ExoPhone
    exotel_flow_id: str = ""  # flow (app) with the check-in questions and a Passthru to our webhook
    exotel_status_callback: str = ""  # public URL of /api/aftercare/telephony/webhook
    # Public base URL of this API (e.g. https://api.example.org), from which the provider fetches synthesised prompts
    # (GET /api/aftercare/telephony/audio/<name>.wav). Empty: prompts are sent as that path alone.
    telephony_media_url: str = ""


cfg = TelephonySettings()


class TelephonyError(RuntimeError):
    """The provider refused or could not be reached. The message is safe to store (no keys)."""


def http(method: str, url: str, **kw) -> dict:
    """The one HTTP helper for every provider: JSON (or {}) back, TelephonyError on failure."""
    try:
        r = httpx.request(method, url, timeout=cfg.telephony_timeout_seconds, **kw)
    except httpx.HTTPError as e:
        raise TelephonyError(f"{httpx.URL(url).host} unreachable: {type(e).__name__}") from None
    if r.status_code >= 400:
        raise TelephonyError(f"{httpx.URL(url).host} refused ({r.status_code}): {r.text[:200]}")
    try:
        return r.json()
    except ValueError:
        return {}


def fetch(url: str, **kw) -> bytes:
    """Download a file (a call recording) from the provider; TelephonyError on failure."""
    try:
        r = httpx.get(url, timeout=cfg.telephony_timeout_seconds, follow_redirects=True, **kw)
    except httpx.HTTPError as e:
        raise TelephonyError(f"{httpx.URL(url).host} unreachable: {type(e).__name__}") from None
    if r.status_code >= 400:
        raise TelephonyError(f"{httpx.URL(url).host} refused ({r.status_code})")
    return r.content


def dial_number(phone: str, country: str = "91") -> str:
    digits = re.sub(r"\D", "", phone)
    return country + digits if len(digits) == 10 else digits


@dataclass
class Prompt:
    question_key: str
    text: str
    language: str
    audio_uri: str | None = None
    choices: list[dict] = field(default_factory=list)  # [{"digit": "1", "key": "yes", "is_red_flag": True, "then_action": "raise_task"}]


class Provider:
    name = "base"
    synchronous = False  # True: events come back from the calls themselves (no webhook)

    def originate(self, attempt_id: str, number: str, key: str) -> list[dict]:
        raise NotImplementedError

    def prompt(self, attempt_id: str, p: Prompt) -> list[dict]:
        return []

    def hangup(self, attempt_id: str) -> list[dict]:
        return []

    def normalize(self, payload: dict) -> dict | None:
        """Provider callback -> engine event. The engine's own event shape is always accepted."""
        return payload if payload.get("event") and payload.get("attempt_id") else None

    def missing(self) -> list[str]:
        return []

    def fetch_recording(self, uri: str) -> bytes | None:
        """Audio bytes of a reply recording named by a "speech" event, or None when this provider cannot fetch it."""
        return fetch(uri) if uri.startswith(("http://", "https://")) else None

    def status(self) -> dict:
        miss = self.missing()
        return {"provider": self.name, "synchronous": self.synchronous, "configured": not miss, "missing": miss}


class Simulated(Provider):
    """No phone line: answers in-process, the same way every time for the same seed, patient, day and attempt."""
    name = "simulated"
    synchronous = True

    def __init__(self, seed: str | None = None, answer_rate: float = 0.7, red_flag_rate: float = 0.05, unclear_rate: float = 0.05):
        self.seed = seed if seed is not None else cfg.telephony_seed
        self.answer_rate, self.red_flag_rate, self.unclear_rate = answer_rate, red_flag_rate, unclear_rate
        self._keys: dict[str, str] = {}

    def _roll(self, *parts: str) -> float:
        h = hashlib.sha256("|".join((self.seed, *parts)).encode()).digest()
        return int.from_bytes(h[:8], "big") / 2 ** 64

    def originate(self, attempt_id, number, key):
        if self._roll(key, "answer") >= self.answer_rate:
            return [{"event": "ended", "result": "busy" if self._roll(key, "busy") < 0.25 else "no_answer"}]
        self._keys[attempt_id] = key
        return [{"event": "answered"}]

    def prompt(self, attempt_id, p):
        r = self._roll(self._keys.get(attempt_id, attempt_id), p.question_key)
        red = [c for c in p.choices if c["is_red_flag"]]
        safe = sorted((c for c in p.choices if not c["is_red_flag"]), key=lambda c: c.get("then_action") != "continue")
        if red and r < self.red_flag_rate:
            return [{"event": "dtmf", "digit": red[0]["digit"]}]
        if r < self.red_flag_rate + self.unclear_rate or not safe:
            return [{"event": "speech", "text": "hmm, I cannot say", "question_key": p.question_key}]
        return [{"event": "dtmf", "digit": safe[0]["digit"]}]

    def hangup(self, attempt_id):
        key = self._keys.pop(attempt_id, attempt_id)
        return [{"event": "ended", "result": "answered", "duration_s": 60 + int(self._roll(key, "len") * 120),
                 "recording_uri": f"sim://recordings/{attempt_id}.wav"}]


class Asterisk(Provider):
    """Asterisk REST Interface. The channel id is the call attempt id, so every ARI event names its attempt."""
    name = "asterisk"
    CAUSE = {17: "busy", 18: "no_answer", 19: "no_answer", 21: "failed", 34: "failed", 38: "failed"}

    def _ari(self, method: str, path: str, **params) -> dict:
        return http(method, f"{cfg.asterisk_url.rstrip('/')}/ari{path}", params=params, auth=(cfg.asterisk_user, cfg.asterisk_password))

    def missing(self):
        return [n for n, v in (("EH_ASTERISK_USER", cfg.asterisk_user), ("EH_ASTERISK_PASSWORD", cfg.asterisk_password)) if not v]

    def originate(self, attempt_id, number, key):
        params = {"endpoint": cfg.asterisk_endpoint.format(number=dial_number(number)), "app": cfg.asterisk_app,
                  "appArgs": attempt_id, "channelId": attempt_id, "timeout": 30}
        if cfg.asterisk_caller_id:
            params["callerId"] = cfg.asterisk_caller_id
        self._ari("POST", "/channels", **params)
        return []

    def prompt(self, attempt_id, p):
        media = p.audio_uri if (p.audio_uri or "").startswith("sound:") else f"sound:{p.audio_uri}" if p.audio_uri else "sound:beep"
        self._ari("POST", f"/channels/{attempt_id}/play", media=media, lang=p.language)
        # Recording is queued after the playback; any key press stops it (the DTMF event answers the question).
        self._ari("POST", f"/channels/{attempt_id}/record", name=f"{attempt_id}_{p.question_key}", format="wav",
                  maxDurationSeconds=10, maxSilenceSeconds=3, ifExists="overwrite", terminateOn="any")
        return []

    def hangup(self, attempt_id):
        self._ari("DELETE", f"/channels/{attempt_id}")
        return []

    def fetch_recording(self, uri):
        if uri.startswith("recording:"):
            return fetch(f"{cfg.asterisk_url.rstrip('/')}/ari/recordings/stored/{uri.removeprefix('recording:')}/file",
                         auth=(cfg.asterisk_user, cfg.asterisk_password))
        return super().fetch_recording(uri)

    def normalize(self, payload):
        kind, ch = payload.get("type"), (payload.get("channel") or {}).get("id")
        if kind == "StasisStart":
            return {"event": "answered", "attempt_id": ch}
        if kind == "ChannelDtmfReceived":
            return {"event": "dtmf", "attempt_id": ch, "digit": payload.get("digit")}
        if kind == "RecordingFinished":
            name = (payload.get("recording") or {}).get("name", "")
            attempt, _, qkey = name.partition("_")
            return {"event": "speech", "attempt_id": attempt, "question_key": qkey, "recording_uri": f"recording:{name}"}
        if kind == "ChannelDestroyed":
            return {"event": "ended", "attempt_id": ch, "result": self.CAUSE.get(payload.get("cause"), "answered")}
        return super().normalize(payload)


class Exotel(Provider):
    """Exotel Connect-to-flow. The flow (built in Exotel) plays the questions and gathers digits; its Passthru and the
    status callback post here with CustomField = attempt id. Optional and basic: questions follow the flow's order."""
    name = "exotel"
    STATUS = {"completed": "answered", "no-answer": "no_answer", "busy": "busy", "failed": "failed", "canceled": "failed"}

    def missing(self):
        return [n for n, v in (("EH_EXOTEL_SID", cfg.exotel_sid), ("EH_EXOTEL_API_KEY", cfg.exotel_api_key),
                               ("EH_EXOTEL_API_TOKEN", cfg.exotel_api_token), ("EH_EXOTEL_CALLER_ID", cfg.exotel_caller_id),
                               ("EH_EXOTEL_FLOW_ID", cfg.exotel_flow_id)) if not v]

    def originate(self, attempt_id, number, key):
        http("POST", f"https://{cfg.exotel_subdomain}/v1/Accounts/{cfg.exotel_sid}/Calls/connect.json",
             auth=(cfg.exotel_api_key, cfg.exotel_api_token),
             data={"From": "0" + dial_number(number)[-10:], "CallerId": cfg.exotel_caller_id, "CustomField": attempt_id,
                   "Url": f"http://my.exotel.com/{cfg.exotel_sid}/exoml/start_voice/{cfg.exotel_flow_id}",
                   "StatusCallback": cfg.exotel_status_callback, "TimeLimit": 600})
        return []

    def normalize(self, payload):
        attempt = payload.get("CustomField")
        if attempt and payload.get("digits"):
            return {"event": "dtmf", "attempt_id": attempt, "digit": str(payload["digits"]).strip('"')[:1]}
        if attempt and payload.get("Status"):
            return {"event": "ended", "attempt_id": attempt, "result": self.STATUS.get(payload["Status"], "failed"),
                    "duration_s": int(payload.get("ConversationDuration") or 0) or None, "recording_uri": payload.get("RecordingUrl")}
        return super().normalize(payload)


PROVIDERS = {"simulated": Simulated, "asterisk": Asterisk, "exotel": Exotel}
_provider: Provider | None = None


def provider() -> Provider:
    global _provider
    if _provider is None:
        _provider = PROVIDERS.get(cfg.telephony.strip().lower(), Simulated)()
    return _provider
