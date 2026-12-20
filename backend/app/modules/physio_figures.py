"""Physio: animated exercise figures and exercises recorded with the phone camera.

* GET  /physio/exercises/{id}/figure      keyframes JSON (library drawing keys and recorded "rec:<id>" figures alike)
* GET  /physio/exercises/{id}/figure.gif  animated GIF for WhatsApp and printing (signed link, or signed in)
* POST /physio/exercises/recorded         a new exercise from a camera recording: a draft (is_active false)
* POST /physio/exercises/{id}/approve     a physiotherapist approves a recorded draft for use

A recording sends keypoints only: the phone turns the camera frames into a stick figure on the device and
nothing of the video leaves it. The figure is kept as a file under <media_dir>/figures/<exercise id>.json.
Its own router (no router-wide sign-in) so a signed GIF link opens in WhatsApp or a browser without a session.
"""
import hashlib
import hmac
import re
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from sqlalchemy.engine import Connection

from .. import figures
from ..audit import audit
from ..auth import CurrentUser, bearer, check, current_user, require
from ..common import or_404, record_approval
from ..config import settings
from ..db import get_db, q1, run, scalar

router = APIRouter(prefix="/physio", tags=["Physio"])
MODULE = "physio"
REC = "rec:"


def gif_sig(eid) -> str:
    return hmac.new(settings.jwt_secret.encode(), f"figure-gif:{eid}".encode(), hashlib.sha256).hexdigest()[:24]


def gif_url(eid) -> str:
    """A link to the exercise's animated GIF that opens without signing in (it shows a stick figure only)."""
    return f"/api/physio/exercises/{eid}/figure.gif?s={gif_sig(eid)}"


def _exercise_for(db: Connection, user: CurrentUser, eid) -> dict:
    """Staff with Physio view see their organisation's exercises; patients and family the exercises in their programme."""
    if user.kind == "staff":
        check(user, MODULE, "view")
        return or_404(q1(db, "select id, org_id, key, name, drawing_key, is_active from physio.exercise where id=:e and org_id=:o",
                         e=eid, o=user.org_id), "Exercise not found")
    return or_404(q1(db, """select e.id, e.org_id, e.key, e.name, e.drawing_key, e.is_active from physio.exercise e
                            where e.id=:e and exists (select 1 from physio.programme_exercise pe join physio.programme p on p.id=pe.programme_id
                                                      join core.patient_app_link l on l.patient_id=p.patient_id
                                                      where pe.exercise_id=e.id and l.user_id=:u)""", e=eid, u=user.id), "Exercise not found")


def figure_for(e: dict) -> tuple[dict, dict | None]:
    """(figure, recording details) for an exercise row: the recorded figure for rec:* keys, else the library one."""
    key = e.get("drawing_key") or "generic"
    if key.startswith(REC):
        stored = figures.load_recorded(e["id"])
        if stored:
            return stored["figure"], stored.get("meta")
        key = "generic"
    return figures.library_figure(key), None


@router.get("/exercises/{eid}/figure")
def exercise_figure(eid: uuid.UUID, user: CurrentUser = Depends(current_user), db: Connection = Depends(get_db)):
    e = _exercise_for(db, user, eid)
    fig, meta = figure_for(e)
    return {"exercise_id": e["id"], "drawing_key": e["drawing_key"], "recorded": (e["drawing_key"] or "").startswith(REC),
            "figure": fig, "meta": meta, "gif_url": gif_url(e["id"])}


@router.get("/exercises/{eid}/figure.gif")
def exercise_gif(eid: uuid.UUID, s: str | None = None, size: int = 240, creds: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Connection = Depends(get_db)):
    if s and hmac.compare_digest(s, gif_sig(eid)):
        e = or_404(q1(db, "select id, drawing_key from physio.exercise where id=:e", e=eid), "Exercise not found")
    else:
        e = _exercise_for(db, current_user(creds, db), eid)
    fig, _ = figure_for(e)
    return FileResponse(figures.cached_gif(fig, size), media_type="image/gif", filename=f"exercise-{eid}.gif",
                        content_disposition_type="inline", headers={"Cache-Control": "private, max-age=3600"})


# ------------------------------------------------------------------ record a new exercise (phone camera)

JOINTS = Literal["knee", "hip", "shoulder", "elbow", "ankle", "wrist", "spine", "neck"]
CATEGORIES = Literal["rom", "strength", "stretch", "balance", "breathing", "functional", "neuro"]


class CueIn(BaseModel):
    cue_key: str = Field(min_length=1, max_length=40)
    text_en: str = Field(min_length=1, max_length=300)
    text_bn: str | None = None
    text_hi: str | None = None


class RecordingIn(BaseModel):
    """What was recorded, as numbers only: no picture is ever sent."""
    seconds: float | None = Field(default=None, ge=0, le=60)
    frames: int | None = Field(default=None, ge=0, le=2000)
    kept_frames: int | None = Field(default=None, ge=0, le=2000)
    view: str | None = Field(default=None, max_length=40)


class RecordedIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    name_bn: str | None = Field(default=None, max_length=120)
    name_hi: str | None = Field(default=None, max_length=120)
    body_region: str | None = Field(default=None, max_length=60)
    category: CATEGORIES | None = None
    joint: JOINTS | None = None
    angle_min: float | None = Field(default=None, ge=0, le=200)
    angle_max: float | None = Field(default=None, ge=0, le=200)
    hold_seconds: int | None = Field(default=None, ge=0, le=120)
    camera_position: str | None = Field(default=None, max_length=200)
    steps: dict[str, list[str]] = Field(default_factory=dict)  # {"en": [...], "bn": [...], "hi": [...]}
    cues: list[CueIn] = Field(default_factory=list, max_length=12)
    figure: dict
    recording: RecordingIn | None = None


@router.post("/exercises/recorded")
def add_recorded(body: RecordedIn, user: CurrentUser = Depends(require(MODULE, "edit")), db: Connection = Depends(get_db)):
    try:
        fig = figures.normalise(body.figure)
    except (ValueError, KeyError, TypeError) as err:
        raise HTTPException(422, f"The recorded figure is not usable: {err}") from None
    if body.angle_min is not None and body.angle_max is not None and body.angle_min >= body.angle_max:
        raise HTTPException(400, "The lower limit must be below the upper limit")
    eid = uuid.uuid4()
    slug = re.sub(r"[^a-z0-9]+", "_", body.name.lower()).strip("_")[:40] or "exercise"
    key = f"rec_{slug}_{eid.hex[:6]}"
    run(db, """insert into physio.exercise (id, org_id, key, name, name_bn, body_region, joints_measured, drawing_key, is_active)
               values (:id, :o, :k, :n, :bn, :r, :j, :d, false)""",
        id=eid, o=user.org_id, k=key, n=body.name.strip(), bn=(body.name_bn or "").strip() or None, r=body.body_region,
        j=[body.joint] if body.joint else [], d=f"{REC}{eid}")
    run(db, """insert into physio.exercise_setting (exercise_id, angle_min, angle_max, default_target_angle, default_hold_seconds, camera_position, updated_by_user_id)
               values (:e, :mn, :mx, :t, :h, :c, :u)""",
        e=eid, mn=body.angle_min, mx=body.angle_max, t=body.angle_max, h=body.hold_seconds, c=body.camera_position, u=user.id)
    for c in body.cues:
        run(db, """insert into physio.exercise_cue (exercise_id, cue_key, text_en, text_bn, text_hi) values (:e, :k, :en, :bn, :hi)
                   on conflict (exercise_id, cue_key) do nothing""", e=eid, k=c.cue_key, en=c.text_en, bn=c.text_bn or None, hi=c.text_hi or None)
    meta = {"source": "camera", "name_hi": body.name_hi, "category": body.category, "steps": body.steps,
            "recording": body.recording.model_dump() if body.recording else None, "recorded_by": user.full_name,
            "recorded_by_user_id": str(user.id), "recorded_at": scalar(db, "select now()").isoformat()}
    audit(db, user, MODULE, "exercise_recorded", "physio.exercise", eid,
          after={"name": body.name, "joint": body.joint, "angle_min": body.angle_min, "angle_max": body.angle_max,
                 "frames": len(fig["frames"]), "recording": meta["recording"]})
    figures.save_recorded(eid, fig, meta)  # last: if anything above fails, no file is left behind
    return {"id": eid, "key": key, "drawing_key": f"{REC}{eid}", "is_active": False, "gif_url": gif_url(eid)}


class ApproveIn(BaseModel):
    note: str | None = Field(default=None, max_length=500)


@router.post("/exercises/{eid}/approve")
def approve_recorded(eid: uuid.UUID, body: ApproveIn | None = None, user: CurrentUser = Depends(require(MODULE, "approve")),
                     db: Connection = Depends(get_db)):
    e = or_404(q1(db, "select id, name, drawing_key, is_active from physio.exercise where id=:e and org_id=:o", e=eid, o=user.org_id),
               "Exercise not found")
    if e["is_active"]:
        raise HTTPException(409, "This exercise is already in use")
    run(db, "update physio.exercise set is_active=true, updated_at=now() where id=:e", e=eid)
    record_approval(db, user, MODULE, "physio.exercise", eid, "approved", reason=body.note if body else None)
    audit(db, user, MODULE, "exercise_approved", "physio.exercise", eid, before={"is_active": False}, after={"is_active": True})
    return {"id": eid, "is_active": True, "approved_by": user.full_name}
