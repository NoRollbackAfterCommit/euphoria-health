"""Aftercare call engine: places due check-in calls through app.telephony and turns replies into answers and tasks.

Flow per scheduled call: inside calling hours (P10) -> new call_attempt -> provider.originate -> "answered" -> each question
of the approved script version, in the patient's language (audio_uri, else local TTS via app.ai.speech, else text) ->
DTMF 1/2/3 or speech (the recording transcribed by local STT, app.ai.speech) -> fixed matching -> record_answer (red-flag / routine / unclear tasks) ->
hang up -> "ended": reached, or retry after retry_wait_min, and after the last retry WhatsApp / a callback task plus
"we missed your call" for the patient (app A06, where they can ask for a call back).
The simulated provider answers synchronously; Asterisk and Exotel post their events to /telephony/webhook.
"""
import asyncio
import hashlib
import hmac
import logging
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.engine import Connection

from .. import telephony as tel
from ..ai import Ctx, speech
from ..audit import audit
from ..auth import CurrentUser, require
from ..common import IST, add_task
from ..config import settings
from ..db import engine, get_db, q, q1, run, scalar
from .aftercare import DAY_SKIP, _lang_text, _questions, match_reply, record_answer

router = APIRouter(prefix="/aftercare", tags=["aftercare"])
log = logging.getLogger("euphoria.calls")
DTMF_ORDER = {"yes": 0, "yes_all": 0, "no": 1, "some": 1, "not_sure": 2, "none": 2}
PRESS = {"en": "Press {d} for {l}.", "bn": "{l} হলে {d} টিপুন।", "hi": "{l} के लिए {d} दबाएँ।"}
STALE = timedelta(minutes=5)  # an attempt with no "ended" event after this is closed as no answer
CALL_SQL = """select c.id, c.day_offset, c.attempts, c.status, e.id enrolment_id, e.org_id, e.patient_id, e.encounter_id, e.language,
                     e.phone, p.mrn, coalesce((select sv.id from aftercare.script_version sv where sv.id=e.script_version_id and sv.status='approved'),
                       (select sv.id from aftercare.script_version sv join aftercare.script s on s.id=sv.script_id
                        where s.protocol_id=e.protocol_id and sv.status='approved' order by sv.version_no desc limit 1)) version_id
              from aftercare.scheduled_call c join aftercare.enrolment e on e.id=c.enrolment_id join core.patient p on p.id=e.patient_id"""
ATTEMPT_SQL = CALL_SQL.replace("select c.id,", "select a.id attempt_id, a.result, c.id,").replace(
    "from aftercare.scheduled_call c", "from aftercare.call_attempt a join aftercare.scheduled_call c on c.id=a.scheduled_call_id")


def system(org) -> CurrentUser:
    return CurrentUser(None, org, "Call engine", "system", [], "en")


# ------------------------------------------------------------------ speech (app.ai.speech; the stub means "no audio / no transcript")

AUDIO_DIR = "calls"  # under settings.media_dir
AUDIO_NAME = re.compile(r"^[0-9a-f]{24}$")


def _speak(text: str, lang: str, ctx: Ctx | None = None) -> str | None:
    """Prompt audio the provider can play: synthesised once per (language, text), stored under media_dir and served at
    /api/aftercare/telephony/audio/<name>.wav. None when TTS is the stub or fails: the prompt then goes out as text."""
    name = hashlib.sha256(f"{lang}|{text}".encode()).hexdigest()[:24]
    path = Path(settings.media_dir, AUDIO_DIR, f"{name}.wav")
    if not path.is_file():
        res = speech.synthesize(text, lang, ctx=ctx)
        if res.stub or not res.value:
            return None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(res.value)
        except OSError as e:
            log.warning("prompt audio not stored: %s", e)
            return None
    return f"{tel.cfg.telephony_media_url.rstrip('/')}/api/aftercare/telephony/audio/{name}.wav"


def _hear(prov: tel.Provider, uri: str, lang: str | None, ctx: Ctx | None = None) -> str | None:
    """Text of a spoken reply: the provider's recording, transcribed locally. None if it cannot be fetched or STT is the stub."""
    try:
        audio = prov.fetch_recording(uri)
    except tel.TelephonyError as e:
        log.warning("recording %s not fetched: %s", uri, e)
        return None
    if not audio:
        return None
    res = speech.transcribe(audio, lang, uri.rsplit("/", 1)[-1].rsplit(":", 1)[-1] or "reply.wav", ctx=ctx)
    return None if res.stub else " ".join(s.text for s in res.value.segments).strip() or None


# ------------------------------------------------------------------ script walk

def _script(db, att: dict) -> list[dict]:
    qs = _questions(db, att["version_id"])
    return [x for x in qs if att["day_offset"] not in DAY_SKIP or att["day_offset"] in x["days"]]


def _next_question(db, att: dict, qs: list[dict]) -> dict | None:
    done = q(db, """select a.script_question_id, aa.then_action, aa.next_question_id from aftercare.answer a
                    left join aftercare.allowed_answer aa on aa.id=a.matched_answer_id where a.call_attempt_id=:a order by a.answered_at""",
             a=att["attempt_id"])
    if not done:
        return qs[0] if qs else None
    last = done[-1]
    if last["then_action"] == "end":
        return None
    seen = {d["script_question_id"] for d in done}
    if last["next_question_id"] and last["next_question_id"] not in seen:
        return next((x for x in qs if x["id"] == last["next_question_id"]), None)
    pos = next((x["position"] for x in qs if x["id"] == last["script_question_id"]), -1)
    return next((x for x in qs if x["position"] > pos and x["id"] not in seen), None)


def _choices(x: dict) -> list[dict]:
    ordered = sorted(x["answers"], key=lambda a: (DTMF_ORDER.get(a["key"], 9), a["key"]))
    return [{**a, "digit": str(i + 1)} for i, a in enumerate(ordered)]


def _prompt(x: dict, lang: str, ctx: Ctx | None = None) -> tel.Prompt:
    choices = _choices(x)
    text = " ".join([_lang_text(x, lang)] + [PRESS.get(lang, PRESS["en"]).format(d=c["digit"], l=_lang_text(c, lang, "label")) for c in choices])
    audio = x.get(f"audio_uri_{lang}") or _speak(text, lang, ctx)
    return tel.Prompt(x["key"], text, lang, audio, [{k: c[k] for k in ("digit", "key", "is_red_flag", "then_action")} for c in choices])


# ------------------------------------------------------------------ events

def _attempt(db, attempt_id) -> dict | None:
    try:
        UUID(str(attempt_id))
    except ValueError:
        return None
    return q1(db, ATTEMPT_SQL + " where a.id=:a", a=attempt_id)


def handle(db, prov: tel.Provider, ev: dict) -> list[dict]:
    """Apply one normalised event to its attempt; returns follow-up events (synchronous providers only)."""
    att = _attempt(db, ev.get("attempt_id"))
    if not att or att["result"] is not None:
        return []  # unknown or already finished: callbacks are idempotent
    aid, kind = str(att["attempt_id"]), ev.get("event")
    ctx = Ctx(db, att["org_id"], "aftercare", "aftercare.call_attempt", att["attempt_id"])
    if kind == "ended":
        finish(db, att, ev.get("result"), ev.get("duration_s"), ev.get("recording_uri"))
        return []
    qs = _script(db, att)
    x = _next_question(db, att, qs)
    if kind in ("dtmf", "speech") and x and ev.get("question_key") in (None, x["key"]):
        choices = _choices(x)
        if kind == "dtmf":
            matched = next((c for c in choices if c["digit"] == str(ev.get("digit"))), None)
            heard = f"key {ev.get('digit')}"
        else:
            heard = ev.get("text") or (_hear(prov, ev["recording_uri"], att["language"], ctx) if ev.get("recording_uri") else None) or ""
            matched = match_reply(choices, heard) if heard else None
        transcript = (f"{_lang_text(matched, att['language'], 'label')} || {matched['label_en']} ({heard})" if matched
                      else heard or "(no reply)")
        record_answer(db, att["org_id"], att, x["id"], matched, transcript, x["text_en"], f"Day {att['day_offset']} automated call",
                      attempt_id=att["attempt_id"], confidence=0.99 if kind == "dtmf" else 0.85)
        x = _next_question(db, att, qs)
    elif kind != "answered":
        return []
    return prov.prompt(aid, _prompt(x, att["language"], ctx)) if x else prov.hangup(aid)


def pump(db, prov: tel.Provider, attempt_id: str, events: list[dict]) -> None:
    queue = [{**e, "attempt_id": e.get("attempt_id") or attempt_id} for e in events]
    while queue:
        e = queue.pop(0)
        queue += [{**f, "attempt_id": f.get("attempt_id") or e["attempt_id"]} for f in handle(db, prov, e)]


def _settings(db, org) -> dict:
    s = q1(db, "select calling_hours, max_retries, whatsapp_fallback, caller_number from aftercare.calling_setting where org_id=:o", o=org) or {}
    return {"max_retries": 2, **s, **(s.get("calling_hours") or {})}


def finish(db, att: dict, result: str | None, duration_s=None, recording_uri=None) -> str:
    answered = bool(scalar(db, "select 1 from aftercare.answer where call_attempt_id=:a limit 1", a=att["attempt_id"]))
    result = "answered" if answered else result if result in ("no_answer", "busy", "failed") else "no_answer"
    run(db, "update aftercare.call_attempt set ended_at=now(), result=:r, duration_s=:d, recording_uri=:u where id=:a",
        r=result, d=duration_s, u=recording_uri if answered else None, a=att["attempt_id"])
    s = _settings(db, att["org_id"])
    if answered:
        status = "reached"
    elif att["attempts"] <= s["max_retries"]:
        status = "retry"
    else:
        status = "moved_to_whatsapp" if s.get("after_last_try", "whatsapp") == "whatsapp" and s.get("whatsapp_fallback", True) else "no_answer"
    run(db, f"""update aftercare.scheduled_call set status=:s, updated_at=now()
                {", due_at = now() + make_interval(mins => :w)" if status == "retry" else ""} where id=:c""",
        s=status, w=int(s.get("retry_wait_min", 60)), c=att["id"])
    if status in ("moved_to_whatsapp", "no_answer"):
        _missed(db, att, status, s)
    audit(db, system(att["org_id"]), "aftercare", "call.ended", "aftercare.call_attempt", att["attempt_id"],
          after={"result": result, "call_status": status, "attempt": att["attempts"]})
    return status


def _missed(db, att: dict, status: str, s: dict) -> None:
    """Every try failed: tell the patient (app A06 offers a call-back slot), and WhatsApp or a callback task per P10."""
    bn, en = "আমরা আপনাকে ফোনে পাইনি", "We missed you on the phone"
    body = "Answer today's questions in the app or choose a time for us to call back."
    run(db, """insert into core.notification (org_id, user_id, patient_id, channel, title, body, subject_table, subject_id, status, sent_at)
               select :o, l.user_id, :p, 'in_app', :t, :b, 'aftercare.scheduled_call', :c, 'sent', now()
               from core.patient_app_link l where l.patient_id=:p""", o=att["org_id"], p=att["patient_id"], t=f"{bn} · {en}", b=body, c=att["id"])
    if status == "moved_to_whatsapp":
        run(db, """insert into core.notification (org_id, patient_id, channel, title, body, subject_table, subject_id, status)
                   values (:o,:p,'whatsapp',:t,:b,'aftercare.scheduled_call',:c,'queued')""", o=att["org_id"], p=att["patient_id"],
            t=f"{bn} · {en}", b=body, c=att["id"])
    elif s.get("after_last_try") == "task":
        add_task(db, att["org_id"], "aftercare", "routine", f"Not reached after {att['attempts']} calls", detail="Call back by hand",
                 patient_id=att["patient_id"], encounter_id=att["encounter_id"], subject_table="aftercare.scheduled_call",
                 subject_id=att["id"], role="care_coordinator", due_in="4 hours")


# ------------------------------------------------------------------ placing calls

def in_hours(s: dict, at: datetime | None = None) -> bool:
    at = at or datetime.now(IST)
    days, start, end = s.get("days"), s.get("start"), s.get("end")
    return (not days or at.strftime("%a").lower() in days) and (not start or start <= at.strftime("%H:%M")) and (not end or at.strftime("%H:%M") < end)


def place(db, call_id, prov: tel.Provider | None = None) -> dict:
    prov = prov or tel.provider()
    c = q1(db, CALL_SQL + " where c.id=:c", c=call_id)
    n = c["attempts"] + 1
    aid = scalar(db, "insert into aftercare.call_attempt (scheduled_call_id) values (:c) returning id", c=call_id)
    run(db, "update aftercare.scheduled_call set attempts=:n, last_attempt_at=now(), updated_at=now() where id=:c", n=n, c=call_id)
    try:
        events = prov.originate(str(aid), c["phone"], f"{c['mrn']}:{c['day_offset']}:{n}")
    except tel.TelephonyError as e:
        log.warning("call %s not placed: %s", call_id, e)
        events = [{"event": "ended", "result": "failed"}]
    pump(db, prov, str(aid), events)
    a = q1(db, """select a.result, c.status from aftercare.call_attempt a join aftercare.scheduled_call c on c.id=a.scheduled_call_id
                  where a.id=:a""", a=aid)
    return {"call_id": call_id, "attempt_id": aid, "attempt": n, "result": a["result"], "status": "on_call" if a["result"] is None else a["status"]}


def run_due(db, org, *, call_ids: list | None = None, ignore_hours: bool = False, prov: tel.Provider | None = None) -> dict:
    prov = prov or tel.provider()
    stale = q(db, ATTEMPT_SQL + " where e.org_id=:o and a.result is null and a.started_at < :t for update of a skip locked",
              o=org, t=datetime.now(IST) - STALE)
    for att in stale:
        finish(db, att, "no_answer")  # the provider never reported back
    if not ignore_hours and not in_hours(_settings(db, org)):
        return {"provider": prov.name, "placed": 0, "calls": [], "skipped": "outside_calling_hours"}
    due = q(db, """select c.id from aftercare.scheduled_call c join aftercare.enrolment e on e.id=c.enrolment_id
                   where e.org_id=:o and e.status='active' and c.channel='call' and c.status in ('scheduled','retry') and c.due_at <= now()
                     and not exists (select 1 from aftercare.call_attempt a where a.scheduled_call_id=c.id and a.result is null)
                     and (cast(:ids as uuid[]) is null or c.id = any(cast(:ids as uuid[])))
                   order by c.due_at limit 50 for update of c skip locked""", o=org, ids=[str(i) for i in call_ids] if call_ids else None)
    calls = [place(db, r["id"], prov) for r in due]
    return {"provider": prov.name, "placed": len(calls), "calls": calls, "skipped": None}


# ------------------------------------------------------------------ endpoints

class RunDue(BaseModel):
    call_ids: list[UUID] | None = None
    ignore_hours: bool = False


@router.post("/calls/run-due")
def run_due_now(body: RunDue | None = None, user: CurrentUser = Depends(require("aftercare", "approve")),
                db: Connection = Depends(get_db)) -> dict:
    body = body or RunDue()
    out = run_due(db, user.org_id, call_ids=body.call_ids, ignore_hours=body.ignore_hours)
    audit(db, user, "aftercare", "calls.run_due", "aftercare.scheduled_call", None, after={"placed": out["placed"], "provider": out["provider"]})
    return out


@router.post("/calls/{call_id}/call-now")
def call_now(call_id: UUID, user: CurrentUser = Depends(require("aftercare", "edit")), db: Connection = Depends(get_db)) -> dict:
    """Web P04: place this call now, outside the schedule and calling hours."""
    if not scalar(db, """select 1 from aftercare.scheduled_call c join aftercare.enrolment e on e.id=c.enrolment_id
                         where c.id=:c and e.org_id=:o""", c=call_id, o=user.org_id):
        raise HTTPException(404, "Call not found")
    if scalar(db, "select 1 from aftercare.call_attempt where scheduled_call_id=:c and result is null", c=call_id):
        raise HTTPException(409, "This call is already on the line")
    out = place(db, call_id)
    audit(db, user, "aftercare", "call.start", "aftercare.scheduled_call", call_id, after={"result": out["result"]})
    return {"ok": True, "attempt_id": out["attempt_id"], "state": out["status"], "result": out["result"]}


@router.api_route("/telephony/webhook", methods=["GET", "POST"])
async def webhook(request: Request, x_telephony_secret: str = Header(default="")) -> dict:
    """Provider callbacks (ARI events via relay, Exotel passthru/status, or engine-shaped events). Shared-secret header."""
    secret = tel.cfg.telephony_webhook_secret
    if not secret or not hmac.compare_digest(x_telephony_secret.encode(), secret.encode()):
        raise HTTPException(401, "Bad telephony secret")
    raw: dict[str, Any] = dict(request.query_params)
    if "json" in request.headers.get("content-type", ""):
        raw |= await request.json()
    elif request.method == "POST":
        raw |= dict(await request.form())
    prov = tel.provider()
    ev = prov.normalize(raw)
    if not ev:
        return {"ok": True, "handled": False}
    await asyncio.to_thread(_apply, prov, ev)
    return {"ok": True, "handled": True, "event": ev["event"]}


def _apply(prov: tel.Provider, ev: dict) -> None:
    with engine.begin() as db:
        pump(db, prov, ev["attempt_id"], [ev])


@router.get("/telephony/status")
def telephony_status(user: CurrentUser = Depends(require("aftercare", "view")), db: Connection = Depends(get_db)) -> dict:
    counts = q1(db, """select count(*) filter (where c.status in ('scheduled','retry') and c.due_at <= now()) due_now,
                              count(*) filter (where exists (select 1 from aftercare.call_attempt a where a.scheduled_call_id=c.id and a.result is null)) on_call
                       from aftercare.scheduled_call c join aftercare.enrolment e on e.id=c.enrolment_id
                       where e.org_id=:o and e.status='active' and c.channel='call'""", o=user.org_id)
    return {**tel.provider().status(), **counts, "in_calling_hours": in_hours(_settings(db, user.org_id)),
            "scheduler": tel.cfg.call_scheduler == "on", "webhook_secret_set": bool(tel.cfg.telephony_webhook_secret),
            "speech": {"tts": speech.tts.backend != "stub", "stt": speech.stt.backend != "stub"}}


@router.get("/telephony/audio/{name}.wav")
def prompt_audio(name: str) -> FileResponse:
    """Synthesised question audio for the telephony provider (no sign-in: the provider fetches it; names are content hashes)."""
    path = Path(settings.media_dir, AUDIO_DIR, f"{name}.wav")
    if not AUDIO_NAME.match(name) or not path.is_file():
        raise HTTPException(404, "No such prompt")
    return FileResponse(path, media_type="audio/wav")


# ------------------------------------------------------------------ scheduler tick (run by app.worker when EH_CALL_SCHEDULER=on)

def run_all() -> int:
    """Place due calls for every organisation, one transaction each. Calls are claimed with SKIP LOCKED (see run_due),
    so several workers can tick at once. Returns the number of calls placed."""
    with engine.begin() as db:
        orgs = [r["org_id"] for r in q(db, "select org_id from aftercare.calling_setting")]
    placed = 0
    for org in orgs:
        try:
            with engine.begin() as db:
                out = run_due(db, org)
            placed += out["placed"]
            if out["placed"]:
                log.info("org %s: placed %s calls via %s", org, out["placed"], out["provider"])
        except Exception:
            log.exception("call scheduler failed for org %s", org)  # one org's failure must not stop the others
    return placed
