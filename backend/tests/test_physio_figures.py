"""Animated exercise figures (app/figures.py) and exercises recorded with the phone camera (app/modules/physio_figures.py)."""
import io
import json
import math
from pathlib import Path

import pytest
from PIL import Image

from app import figures
from app.config import settings
from app.db import engine, q, run

from .conftest import login

PACK = Path(__file__).resolve().parents[1] / "library" / "packs" / "exercises.json"
PHYSIO, EDITOR, VIEWER, PATIENT = "9000000014", "9000000011", "9000000010", "9100000001"


@pytest.fixture(scope="module", autouse=True)
def media(tmp_path_factory):
    old = settings.media_dir
    settings.media_dir = str(tmp_path_factory.mktemp("media"))
    yield Path(settings.media_dir)
    settings.media_dir = old
    with engine.begin() as db:
        run(db, "delete from physio.exercise where drawing_key like 'rec:%' and name like 'Test recorded%'")


def recorded_figure(**extra) -> dict:
    """What the phone sends: a seated knee straightening, three keyframes."""
    def frame(shin):
        return {"head": [44, 22], "body": [[46, 64, 46, 30], [46, 64, 72, 66]], "move": [shin], "prop": []}
    return {"scene": {"ground": 108, "chair": True}, "frames": [frame([72, 66, 90, 94]), frame([72, 66, 104, 68]), frame([72, 66, 90, 94])],
            "hold": [0.5, 1.0, 0], "tween": 0.9, **extra}


# ------------------------------------------------------------------ library figures

def test_every_library_drawing_key_has_an_animated_figure():
    keys = {i["properties"]["drawing_key"] for i in json.loads(PACK.read_text())["items"]}
    lib = figures.library()
    assert keys <= set(lib), keys - set(lib)
    assert len(lib) == 44
    for key, fig in lib.items():
        assert len(fig["frames"]) >= 2 and len(fig["hold"]) == len(fig["frames"]), key
        assert 1.5 <= figures.duration(fig) <= 6, key
        assert sorted(fig["rig"]["order"]) == list(range(len(figures._segs(fig["frames"][0])))), key
        # Something visibly moves between the still drawing and the next keyframe.
        a, b = fig["frames"][0], fig["frames"][1]
        assert a != b, key


def test_generated_web_and_phone_copies_are_current():
    """web/src/modules/physio/figures.gen.ts and mobile/.../exercise_figures.g.dart come from backend/library/figures.json.
    If this fails: cd backend && python -m app.figures gen"""
    assert figures.WEB_OUT.read_text(encoding="utf-8") == figures.web_source()
    assert figures.DART_OUT.read_text(encoding="utf-8") == figures.dart_source()


def test_playback_starts_on_the_still_drawing_and_keeps_limbs_whole():
    fig = figures.library()["knee_bend"]
    assert figures.pose_at(fig, 0) == fig["frames"][0]
    a, b = fig["frames"][0]["move"][0], fig["frames"][1]["move"][0]
    la, lb = math.dist(a[:2], a[2:]), math.dist(b[:2], b[2:])
    hold0 = fig["hold"][0]
    mid = figures.pose_at(fig, hold0 + fig["tween"] / 2)["move"][0]
    assert mid[:2] == pytest.approx(a[:2])  # the knee stays where it is
    assert math.dist(mid[:2], mid[2:]) == pytest.approx((la + lb) / 2, abs=0.01)  # the shin turns, it does not shrink
    # A whole loop comes back to the start.
    assert figures.pose_at(fig, figures.duration(fig)) == fig["frames"][0]


def test_library_figure_endpoints_are_public(client):
    r = client.get("/api/library/figures/knee_bend")
    assert r.status_code == 200 and r.json()["figure"]["frames"][0]["move"]
    assert client.get("/api/library/figures/not_a_key").status_code == 404
    r = client.get("/api/library/figures/squat.gif")
    assert r.status_code == 200 and r.headers["content-type"] == "image/gif"
    im = Image.open(io.BytesIO(r.content))
    assert im.format == "GIF" and im.n_frames > 1 and im.size == (240, 240)
    assert set(client.get("/api/library/figures").json()["figures"]) == set(figures.library())


# ------------------------------------------------------------------ recorded exercises

def test_record_approve_and_play_a_new_exercise(client, media):
    h = login(client, PHYSIO)
    body = {"name": "Test recorded knee straightening", "name_bn": "হাঁটু সোজা করা", "name_hi": "घुटना सीधा करना", "body_region": "Knee",
            "category": "rom", "joint": "knee", "angle_min": 0, "angle_max": 82, "hold_seconds": 3, "camera_position": "Side, hip height",
            "steps": {"en": ["Sit tall.", "Straighten the knee."]}, "cues": [{"cue_key": "hold", "text_en": "Hold it there."}],
            "figure": recorded_figure(), "recording": {"seconds": 6.2, "frames": 120, "kept_frames": 80, "view": "side"}}
    r = client.post("/api/physio/exercises/recorded", json=body, headers=h)
    assert r.status_code == 200, r.text
    d = r.json()
    eid = d["id"]
    assert d["drawing_key"] == f"rec:{eid}" and d["is_active"] is False
    assert (media / "figures" / f"{eid}.json").is_file()

    # A draft until approved; its settings come from the recording.
    e = client.get(f"/api/physio/exercises/{eid}", headers=h).json()
    assert e["is_active"] is False and e["recorded"] and float(e["angle_max"]) == 82 and e["joints_measured"] == ["knee"]
    assert e["cues"][0]["cue_key"] == "hold"
    lst = client.get("/api/physio/exercises", headers=h).json()["items"]
    assert any(x["id"] == eid and x["recorded"] and x["gif_url"] for x in lst)

    # Keyframes JSON for web and phone, with the server's rig.
    f = client.get(f"/api/physio/exercises/{eid}/figure", headers=h).json()
    assert f["recorded"] and len(f["figure"]["frames"]) == 3 and f["figure"]["rig"]["order"]
    assert f["meta"]["category"] == "rom" and f["meta"]["name_hi"] == "घुटना सीधा करना" and f["meta"]["recorded_by"]

    # Animated GIF: by signed link without signing in, or signed in; nothing without either.
    r = client.get(e["gif_url"])
    assert r.status_code == 200 and Image.open(io.BytesIO(r.content)).n_frames > 1
    assert client.get(f"/api/physio/exercises/{eid}/figure.gif", headers=h).status_code == 200
    assert client.get(f"/api/physio/exercises/{eid}/figure.gif").status_code == 401
    assert client.get(f"/api/physio/exercises/{eid}/figure.gif?s=wrong").status_code == 401

    # Approval: physio approve permission only, once.
    assert client.post(f"/api/physio/exercises/{eid}/approve", json={}, headers=login(client, EDITOR)).status_code == 403
    # Nor can an editor switch a recorded draft on through the settings form.
    put = client.put(f"/api/physio/exercises/{eid}", json={"angle_min": 0, "angle_max": 90, "is_active": True}, headers=login(client, EDITOR))
    assert put.status_code == 403
    r = client.post(f"/api/physio/exercises/{eid}/approve", json={"note": "Checked"}, headers=h)
    assert r.status_code == 200 and r.json()["is_active"] is True
    assert client.post(f"/api/physio/exercises/{eid}/approve", json={}, headers=h).status_code == 409
    assert client.get(f"/api/physio/exercises/{eid}", headers=h).json()["is_active"] is True
    with engine.begin() as db:
        assert q(db, "select 1 from core.approval where subject_id=:e and decision='approved'", e=eid)
        acts = {a["action"] for a in q(db, "select action from core.audit_log where subject_id=:e", e=eid)}
    assert {"exercise_recorded", "exercise_approved"} <= acts


def test_recording_permissions_and_checks(client):
    body = {"name": "Test recorded nothing", "figure": recorded_figure()}
    assert client.post("/api/physio/exercises/recorded", json=body, headers=login(client, VIEWER)).status_code == 403
    assert client.post("/api/physio/exercises/recorded", json=body, headers=login(client, PATIENT)).status_code == 403
    assert client.post("/api/physio/exercises/recorded", json=body).status_code == 401
    h = login(client, EDITOR)
    bad = recorded_figure(frames=[recorded_figure()["frames"][0]], hold=[1])
    assert client.post("/api/physio/exercises/recorded", json={**body, "figure": bad}, headers=h).status_code == 422
    uneven = recorded_figure()
    uneven["frames"][1]["move"].append([0, 0, 10, 10])
    assert client.post("/api/physio/exercises/recorded", json={**body, "figure": uneven}, headers=h).status_code == 422
    assert client.post("/api/physio/exercises/recorded", json={**body, "angle_min": 90, "angle_max": 10}, headers=h).status_code == 400
    # An editor may record (a draft) but not approve.
    r = client.post("/api/physio/exercises/recorded", json=body, headers=h)
    assert r.status_code == 200 and r.json()["is_active"] is False


def test_library_exercise_figure_and_patient_access(client):
    h = login(client, PHYSIO)
    items = client.get("/api/physio/exercises", headers=h).json()["items"]
    lib = next(x for x in items if not x["recorded"] and x["drawing_key"])
    f = client.get(f"/api/physio/exercises/{lib['id']}/figure", headers=h).json()
    assert f["figure"] == figures.library_figure(lib["drawing_key"]) and f["recorded"] is False
    # The patient sees the figures of the exercises in their own programme, not others.
    p = login(client, PATIENT)
    today = client.get("/api/physio/me/today", headers=p).json()
    if today["exercises"]:
        mine = today["exercises"][0]
        assert mine["gif_url"]
        assert client.get(f"/api/physio/exercises/{mine['exercise_id']}/figure", headers=p).status_code == 200
    with engine.begin() as db:
        mine_ids = {r["exercise_id"] for r in q(db, """select pe.exercise_id from physio.programme_exercise pe join physio.programme pr on pr.id=pe.programme_id
                                                     join core.patient pt on pt.id=pr.patient_id where pt.full_name='Mitali Das'""")}
    other = next(x for x in items if x["id"] not in mine_ids)
    assert client.get(f"/api/physio/exercises/{other['id']}/figure", headers=p).status_code == 404
