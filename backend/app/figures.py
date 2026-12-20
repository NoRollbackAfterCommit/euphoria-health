"""Animated exercise figures: keyframes of a 2D stick figure in a 120 x 120 box, played 0 -> 1 -> ... -> last -> 0 in a
loop with holds and easing.

The library figures (one per physio.exercise.drawing_key) come from ONE file, backend/library/figures.json. The web
portal and the phone app get generated copies of it (`python -m app.figures gen`; tests check the copies are current),
and recorded exercises (drawing_key "rec:<exercise id>") are stored in the same expanded format under
<media_dir>/figures/<id>.json. This module expands the source, works out the rig (which line hangs off which), plays a
figure at any time t, and renders it to an animated GIF (Pillow) for WhatsApp and printing.

Expanded figure: {"scene": {ground, chair, bed, box, arc}, "frames": [{head, body, move, prop, ball, face}],
"hold": [seconds per frame], "tween": seconds per transition, "rig": {order, pivot, pin, head}}.
The web (web/src/modules/physio/figure.ts) and the phone (mobile/lib/ui/core/widgets/figure_anim.dart) play figures with
the same maths as `pose_at` below: keep the three in step.
"""
import hashlib
import io
import json
import math
import sys
from functools import lru_cache
from pathlib import Path

from .config import settings

SOURCE = Path(__file__).resolve().parent.parent / "library" / "figures.json"
REPO = Path(__file__).resolve().parents[2]
WEB_OUT = REPO / "web" / "src" / "modules" / "physio" / "figures.gen.ts"
DART_OUT = REPO / "mobile" / "lib" / "ui" / "core" / "widgets" / "exercise_figures.g.dart"

JOIN = 3.0  # px: two line ends this close in every frame are joined (one moves with the other)
HEAD_REACH = 16.0  # px: the head follows the nearest line end within this distance
FRAME_KEYS = ("head", "body", "move", "prop", "ball", "face")


# ------------------------------------------------------------------ expand the source

def _num(v):
    v = round(float(v), 1)
    return int(v) if v == int(v) else v


def _seg(s):
    return [_num(x) for x in s]


def expand(src: dict) -> dict:
    """A source figure (scene, pose, keys, hold, tween) -> the expanded figure with full frames and the rig."""
    pose = src["pose"]
    first = {"head": [_num(x) for x in pose["head"]], "body": [_seg(s) for s in pose["body"]], "move": [_seg(s) for s in pose["move"]],
             "prop": [_seg(s) for s in pose.get("prop", [])], "ball": [_num(x) for x in pose["ball"]] if pose.get("ball") else None,
             "face": [_num(x) for x in pose["face"]] if pose.get("face") else None}
    frames = [first]
    for k in src.get("keys", []):
        f = {key: (json.loads(json.dumps(first[key])) if first[key] is not None else None) for key in FRAME_KEYS}
        for key, v in k.items():
            if key in ("body", "move", "prop"):
                f[key] = [_seg(s) for s in v]
            elif key in ("head", "ball", "face"):
                f[key] = [_num(x) for x in v]
        frames.append(f)
    n = len(frames)
    hold = [_num(h) for h in (src.get("hold") or [0.6] + [1.0] * (n - 1))]
    fig = {"scene": src.get("scene", {}), "frames": frames, "hold": hold, "tween": _num(src.get("tween", 1.0))}
    check(fig)
    fig["rig"] = build_rig(frames)
    return fig


def check(fig: dict) -> None:
    """Raise ValueError unless the figure is well formed (used for recorded figures sent by the phone)."""
    frames = fig.get("frames")
    if not isinstance(frames, list) or not 2 <= len(frames) <= 12:
        raise ValueError("A figure needs 2 to 12 keyframes")
    hold = fig.get("hold")
    if not isinstance(hold, list) or len(hold) != len(frames) or any(not isinstance(h, int | float) or not 0 <= h <= 5 for h in hold):
        raise ValueError("hold: one number (0-5 s) per keyframe")
    tween = fig.get("tween")
    if not isinstance(tween, int | float) or not 0.15 <= tween <= 4:
        raise ValueError("tween: 0.15-4 s")

    def nums(v, n):
        return isinstance(v, list) and len(v) == n and all(isinstance(x, int | float) and -20 <= x <= 140 for x in v)

    counts = None
    for f in frames:
        if not isinstance(f, dict) or not nums(f.get("head"), 2):
            raise ValueError("Each keyframe needs a head [x, y]")
        c = []
        for key in ("body", "move", "prop"):
            segs = f.get(key) or []
            if not isinstance(segs, list) or len(segs) > 30 or not all(nums(s, 4) for s in segs):
                raise ValueError(f"{key}: lines are [x1, y1, x2, y2] inside the 120 box")
            c.append(len(segs))
        if f.get("ball") is not None and not nums(f["ball"], 3):
            raise ValueError("ball: [x, y, r]")
        if f.get("face") is not None and not nums(f["face"], 2):
            raise ValueError("face: [dx, dy]")
        if counts is not None and c != counts:
            raise ValueError("Every keyframe needs the same number of lines")
        counts = c
    if not counts[1]:
        raise ValueError("A figure needs at least one moving line")


def normalise(fig: dict) -> dict:
    """A checked figure from outside (the phone), cleaned and with the server's rig."""
    check(fig)
    scene = fig.get("scene") or {}
    clean_scene = {}
    if isinstance(scene.get("ground"), int | float):
        clean_scene["ground"] = _num(min(max(scene["ground"], 20), 112))
    for b in ("chair", "bed"):
        if scene.get(b) is True:
            clean_scene[b] = True
    frames = [{"head": [_num(x) for x in f["head"]], "body": [_seg(s) for s in f.get("body") or []], "move": [_seg(s) for s in f["move"]],
               "prop": [_seg(s) for s in f.get("prop") or []], "ball": [_num(x) for x in f["ball"]] if f.get("ball") else None,
               "face": [_num(x) for x in f["face"]] if f.get("face") else None} for f in fig["frames"]]
    out = {"scene": clean_scene, "frames": frames, "hold": [_num(h) for h in fig["hold"]], "tween": _num(fig["tween"])}
    out["rig"] = build_rig(frames)
    return out


# ------------------------------------------------------------------ rig: which line end follows which

def _segs(f):
    return f["body"] + f["move"] + f["prop"]


def _pt(s, e):
    return (s[0], s[1]) if e == 0 else (s[2], s[3])


def _dist(p, q):
    dx, dy = p[0] - q[0], p[1] - q[1]
    return math.sqrt(dx * dx + dy * dy)


def build_rig(frames: list[dict]) -> dict:
    """For each line (body + move + prop, in that order): the line end its start follows (pivot [j, 0|1] or None),
    whether its end stays put in every frame (pin), the order to work them out in, and the line end the head follows.
    The phone has the same function (figure_anim.dart buildRig); tests compare the two on every library figure."""
    segs = [_segs(f) for f in frames]
    n = len(segs[0])

    def coincide(k, j, e):
        return all(_dist(_pt(s[k], 0), _pt(s[j], e)) <= JOIN for s in segs)

    def static(k, e):
        return all(_dist(_pt(s[k], e), _pt(segs[0][k], e)) <= 0.01 for s in segs)

    pivot: list = [None] * n
    order: list[int] = []
    done: set[int] = set()
    while len(order) < n:
        added = False
        for k in range(n):
            if k in done:
                continue
            for j in list(order):
                hit = next((e for e in (1, 0) if coincide(k, j, e)), None)
                if hit is not None:
                    pivot[k] = [j, hit]
                    order.append(k)
                    done.add(k)
                    added = True
                    break
        if added:
            continue
        rest = [k for k in range(n) if k not in done]
        root = next((k for k in rest if static(k, 0)), None)
        if root is None:
            root = next((k for k in rest if not any(coincide(k, j, e) for j in rest if j != k for e in (0, 1))), rest[0])
        order.append(root)
        done.add(root)
    pin = [static(k, 1) for k in range(n)]
    nlimb = len(frames[0]["body"]) + len(frames[0]["move"])
    head, best = None, None
    for k in range(nlimb):
        for e in (0, 1):
            ds = [_dist(f["head"], _pt(s[k], e)) for f, s in zip(frames, segs, strict=True)]
            if max(ds) > HEAD_REACH:
                continue
            mean = sum(ds) / len(ds)
            if best is None or mean < best:
                head, best = [k, e], mean
    return {"order": order, "pivot": pivot, "pin": pin, "head": head}


# ------------------------------------------------------------------ playback

def _lerp(a, b, f):
    return a + (b - a) * f


def interp(fig: dict, a: dict, b: dict, f: float) -> dict:
    """The pose a fraction f of the way from keyframe a to keyframe b: lines turn about the end they hang from
    (so limbs keep their length), props and pinned ends slide, the head follows its line end."""
    rig = fig["rig"]
    sa, sb = _segs(a), _segs(b)
    nlimb = len(a["body"]) + len(a["move"])
    out: list = [None] * len(sa)
    for k in rig["order"]:
        p, q = sa[k], sb[k]
        pv = rig["pivot"][k]
        if pv is not None:
            sx, sy = _pt(out[pv[0]], pv[1])
        else:
            sx, sy = _lerp(p[0], q[0], f), _lerp(p[1], q[1], f)
        if k >= nlimb or rig["pin"][k]:
            ex, ey = _lerp(p[2], q[2], f), _lerp(p[3], q[3], f)
        else:
            ax, ay, bx, by = p[2] - p[0], p[3] - p[1], q[2] - q[0], q[3] - q[1]
            la, lb = math.sqrt(ax * ax + ay * ay), math.sqrt(bx * bx + by * by)
            ta, tb = math.atan2(ay, ax), math.atan2(by, bx)
            d = tb - ta
            while d > math.pi:
                d -= 2 * math.pi
            while d < -math.pi:
                d += 2 * math.pi
            t, ln = ta + d * f, _lerp(la, lb, f)
            ex, ey = sx + math.cos(t) * ln, sy + math.sin(t) * ln
        out[k] = (sx, sy, ex, ey)
    if rig.get("head") is not None:
        j, e = rig["head"]
        bx, by = _pt(out[j], e)
        pa, pb = _pt(sa[j], e), _pt(sb[j], e)
        head = (bx + _lerp(a["head"][0] - pa[0], b["head"][0] - pb[0], f), by + _lerp(a["head"][1] - pa[1], b["head"][1] - pb[1], f))
    else:
        head = (_lerp(a["head"][0], b["head"][0], f), _lerp(a["head"][1], b["head"][1], f))
    nb, nm = len(a["body"]), len(a["move"])

    def mix(x, y):
        return [_lerp(u, v, f) for u, v in zip(x, y, strict=True)] if x and y else x

    return {"head": list(head), "body": out[:nb], "move": out[nb:nb + nm], "prop": out[nb + nm:], "ball": mix(a.get("ball"), b.get("ball")),
            "face": mix(a.get("face"), b.get("face"))}


def legs(fig: dict) -> list[tuple[int, int]]:
    """Stretches of the loop between keyframes that are held (hold > 0; keyframe 0 when none is): (start frame,
    number of transitions). Easing runs over a whole stretch, so the figure only slows down where it stops."""
    n, hold = len(fig["frames"]), fig["hold"]
    stops = [i for i in range(n) if hold[i] > 0] or [0]
    return [(s, (stops[(i + 1) % len(stops)] - s) % n or n) for i, s in enumerate(stops)]


def duration(fig: dict) -> float:
    return sum(fig["hold"][s] + m * fig["tween"] for s, m in legs(fig))


def ease(u: float) -> float:
    return 0.5 - 0.5 * math.cos(math.pi * u)


def pose_at(fig: dict, t: float) -> dict:
    frames, hold, tw = fig["frames"], fig["hold"], fig["tween"]
    n = len(frames)
    total = duration(fig)
    if n < 2 or total <= 0:
        return frames[0]
    tm = t % total
    ls = legs(fig)
    for i, (s, m) in enumerate(ls):
        if tm < hold[s]:
            return frames[s]
        tm -= hold[s]
        d = m * tw
        if tm < d or i == len(ls) - 1:
            x = ease(min(tm / d, 1.0)) * m
            k = min(int(x), m - 1)
            return interp(fig, frames[(s + k) % n], frames[(s + k + 1) % n], x - k)
        tm -= d
    return frames[0]


# ------------------------------------------------------------------ library figures

@lru_cache(maxsize=1)
def source() -> dict:
    return json.loads(SOURCE.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def library() -> dict[str, dict]:
    """drawing_key -> expanded figure."""
    return {k: expand(v) for k, v in source()["figures"].items()}


def library_figure(key: str | None) -> dict:
    figs = library()
    return figs.get(key or "generic") or figs["generic"]


# ------------------------------------------------------------------ recorded figures (media volume)

def recorded_path(exercise_id) -> Path:
    return Path(settings.media_dir, "figures", f"{exercise_id}.json")


def save_recorded(exercise_id, figure: dict, meta: dict) -> Path:
    path = recorded_path(exercise_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"figure": figure, "meta": meta}, ensure_ascii=False, default=str), encoding="utf-8")
    return path


def load_recorded(exercise_id) -> dict | None:
    path = recorded_path(exercise_id)
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ GIF

INK, BG, FLOOR, CHAIR, ACCENT, GREEN, WHITE = "#0E1633", "#E3F9EA", "#BFE8CD", "#9AD9B0", "#F59E0B", "#22C55E", "#FFFFFF"


def _draw(img, fr: dict, scene: dict, scale: float) -> None:
    from PIL import ImageDraw

    d = ImageDraw.Draw(img)

    def s(v):
        return v * scale

    def line(seg, color, w):
        x1, y1, x2, y2 = (s(v) for v in seg)
        r = s(w) / 2
        d.line([(x1, y1), (x2, y2)], fill=color, width=max(1, round(s(w))))
        d.ellipse([x1 - r, y1 - r, x1 + r, y1 + r], fill=color)
        d.ellipse([x2 - r, y2 - r, x2 + r, y2 + r], fill=color)

    d.rounded_rectangle([0, 0, s(120) - 1, s(120) - 1], radius=s(22), fill=BG)
    if scene.get("ground") is not None:
        g = scene["ground"] + 4
        line((8, g, 112, g), FLOOR, 3)
    if scene.get("chair"):
        for seg in ((30, 66, 66, 66), (34, 66, 34, 108), (62, 66, 62, 108), (30, 66, 30, 34)):
            line(seg, CHAIR, 4)
    if scene.get("bed"):
        d.rounded_rectangle([s(8), s(90), s(112), s(98)], radius=s(4), fill=FLOOR)
    if scene.get("box"):
        x, y, w, h = scene["box"]
        d.rounded_rectangle([s(x), s(y), s(x + w), s(y + h)], radius=s(3), fill=FLOOR)
    if scene.get("arc"):
        cx, cy, r, a0, a1 = scene["arc"]
        dash = math.degrees(4 / r)
        a = a0
        while a < a1:
            d.arc([s(cx - r), s(cy - r), s(cx + r), s(cy + r)], a, min(a + dash, a1), fill=ACCENT, width=max(1, round(s(3))))
            a += 2 * dash
    for seg in fr["prop"]:
        line(seg, ACCENT, 2.5)
    for seg in fr["body"]:
        line(seg, INK, 6)
    for seg in fr["move"]:
        line(seg, GREEN, 7)
    if fr.get("ball"):
        bx, by, br = fr["ball"]
        d.ellipse([s(bx - br), s(by - br), s(bx + br), s(by + br)], fill=ACCENT)
    hx, hy = fr["head"]
    d.ellipse([s(hx - 9), s(hy - 9), s(hx + 9), s(hy + 9)], fill=INK)
    if fr.get("face"):
        fx, fy = hx + fr["face"][0], hy + fr["face"][1]
        d.ellipse([s(fx - 2.5), s(fy - 2.5), s(fx + 2.5), s(fy + 2.5)], fill=WHITE)


def render_frames(fig: dict, size: int = 240, fps: int = 15):
    """(image, milliseconds) pairs for one loop."""
    from PIL import Image

    ss = 3  # draw large, shrink: smooth edges
    total = duration(fig)
    count = max(2, round(total * fps))
    out = []
    for i in range(count):
        big = Image.new("RGB", (size * ss, size * ss), "#FFFFFF")
        _draw(big, pose_at(fig, i * total / count), fig["scene"], size * ss / 120)
        out.append((big.resize((size, size), Image.LANCZOS), round(1000 * total / count)))
    return out


def gif_bytes(fig: dict, size: int = 240) -> bytes:
    from PIL import Image

    frames = render_frames(fig, size)
    pal = [im.quantize(colors=64, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for im, _ in frames]
    buf = io.BytesIO()
    pal[0].save(buf, format="GIF", save_all=True, append_images=pal[1:], duration=[ms for _, ms in frames], loop=0, optimize=False, disposal=1)
    return buf.getvalue()


def cached_gif(fig: dict, size: int = 240) -> Path:
    """The GIF for this exact figure, rendered once and kept under <media_dir>/figures/gif/."""
    size = max(96, min(size, 600))
    h = hashlib.sha256((json.dumps(fig, sort_keys=True) + f"|{size}|1").encode()).hexdigest()[:20]
    path = Path(settings.media_dir, "figures", "gif", f"{h}.gif")
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(gif_bytes(fig, size))
        tmp.replace(path)
    return path


# ------------------------------------------------------------------ generated copies for the web and the phone

def web_source() -> str:
    data = json.dumps(library(), separators=(",", ":"), ensure_ascii=False)
    return ("// Generated by `cd backend && python -m app.figures gen` from backend/library/figures.json. Do not edit.\n"
            "import type { Figure } from './figure'\n\n"
            f"export const FIGURES_VERSION = {json.dumps(source()['version'])}\n\n"
            f"export const FIGURES: Record<string, Figure> = {data}\n")


def _dart(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int | float):
        return repr(float(v)) if isinstance(v, float) else str(v)
    if isinstance(v, str):
        return json.dumps(v)
    if isinstance(v, list):
        return "[" + ", ".join(_dart(x) for x in v) + "]"
    raise TypeError(v)


def _dart_frame(f: dict) -> str:
    parts = [f"head: {_dart(f['head'])}", f"body: {_dart(f['body'])}", f"move: {_dart(f['move'])}"]
    if f["prop"]:
        parts.append(f"prop: {_dart(f['prop'])}")
    if f.get("ball"):
        parts.append(f"ball: {_dart(f['ball'])}")
    if f.get("face"):
        parts.append(f"face: {_dart(f['face'])}")
    return "FigureFrame(" + ", ".join(parts) + ")"


def _dart_figure(fig: dict) -> str:
    sc = fig["scene"]
    scene = [f"{k}: {_dart(sc[k])}" for k in ("ground", "chair", "bed", "box", "arc") if k in sc]
    rig = fig["rig"]
    pivots = "[" + ", ".join("null" if p is None else f"({p[0]}, {p[1]})" for p in rig["pivot"]) + "]"
    head = "null" if rig["head"] is None else f"({rig['head'][0]}, {rig['head'][1]})"
    return (f"Figure(\n    scene: FigureScene({', '.join(scene)}),\n    frames: [\n"
            + "".join(f"      {_dart_frame(f)},\n" for f in fig["frames"])
            + f"    ],\n    hold: {_dart([float(h) for h in fig['hold']])},\n    tween: {float(fig['tween'])},\n"
            f"    rig: FigureRig(order: {_dart(rig['order'])}, pivot: {pivots}, pin: {_dart(rig['pin'])}, head: {head}),\n  )")


def dart_source() -> str:
    body = "".join(f"  {json.dumps(k)}: {_dart_figure(f)},\n" for k, f in library().items())
    return ("// Generated by `cd backend && python -m app.figures gen` from backend/library/figures.json. Do not edit.\n"
            "// ignore_for_file: prefer_const_literals_to_create_immutables\n"
            "import 'figure_anim.dart';\n\n"
            f"const figuresVersion = {json.dumps(source()['version'])};\n\n"
            "/// Library figures by physio.exercise.drawing_key.\n"
            f"const libraryFigures = <String, Figure>{{\n{body}}};\n")


def main(argv: list[str]) -> int:
    if argv[:1] != ["gen"]:
        print("usage: python -m app.figures gen   (writes the web and phone copies of backend/library/figures.json)")
        return 2
    WEB_OUT.write_text(web_source(), encoding="utf-8")
    DART_OUT.write_text(dart_source(), encoding="utf-8")
    print(f"wrote {WEB_OUT}\nwrote {DART_OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
