/**
 * Animated exercise figures: keyframes of a stick figure in a 120×120 box, played 0 → 1 → … → last → 0 in a loop
 * with holds and easing. Library figures come from figures.gen.ts (generated from backend/library/figures.json, the
 * one source the phone app and the GIF endpoint use too); recorded exercises ("rec:<id>") are fetched from
 * GET /physio/exercises/{id}/figure. Same maths as backend/app/figures.py `pose_at` and the phone's figure_anim.dart.
 */
export type Seg = [number, number, number, number]
export type FigureFrame = {
  head: number[]
  body: Seg[]
  move: Seg[]
  prop: Seg[]
  /** A ball or weight: cx, cy, r. */
  ball?: number[] | null
  /** A light dot on the head (which way the face looks): dx, dy from the head centre. */
  face?: number[] | null
}
export type FigureScene = { ground?: number; chair?: boolean; bed?: boolean; box?: number[]; arc?: number[] }
export type FigureRig = { order: number[]; pivot: ([number, number] | null)[]; pin: boolean[]; head: [number, number] | null }
export type Figure = { scene: FigureScene; frames: FigureFrame[]; hold: number[]; tween: number; rig: FigureRig }

const segs = (f: FigureFrame) => [...f.body, ...f.move, ...f.prop]
const pt = (s: Seg | number[], e: number): [number, number] => (e === 0 ? [s[0], s[1]] : [s[2], s[3]])
const lerp = (a: number, b: number, f: number) => a + (b - a) * f

/** The pose a fraction f of the way from a to b: lines turn about the end they hang from, so limbs keep their length. */
export function interp(fig: Figure, a: FigureFrame, b: FigureFrame, f: number): FigureFrame {
  const rig = fig.rig
  const sa = segs(a), sb = segs(b)
  const nlimb = a.body.length + a.move.length
  const out: Seg[] = new Array(sa.length)
  for (const k of rig.order) {
    const p = sa[k], q = sb[k], pv = rig.pivot[k]
    const [sx, sy] = pv ? pt(out[pv[0]], pv[1]) : [lerp(p[0], q[0], f), lerp(p[1], q[1], f)]
    let ex: number, ey: number
    if (k >= nlimb || rig.pin[k]) {
      ex = lerp(p[2], q[2], f)
      ey = lerp(p[3], q[3], f)
    } else {
      const ax = p[2] - p[0], ay = p[3] - p[1], bx = q[2] - q[0], by = q[3] - q[1]
      const ta = Math.atan2(ay, ax), tb = Math.atan2(by, bx)
      let d = tb - ta
      while (d > Math.PI) d -= 2 * Math.PI
      while (d < -Math.PI) d += 2 * Math.PI
      const t = ta + d * f, len = lerp(Math.sqrt(ax * ax + ay * ay), Math.sqrt(bx * bx + by * by), f)
      ex = sx + Math.cos(t) * len
      ey = sy + Math.sin(t) * len
    }
    out[k] = [sx, sy, ex, ey]
  }
  let head: number[]
  if (rig.head) {
    const [j, e] = rig.head
    const [bx, by] = pt(out[j], e), pa = pt(sa[j], e), pb = pt(sb[j], e)
    head = [bx + lerp(a.head[0] - pa[0], b.head[0] - pb[0], f), by + lerp(a.head[1] - pa[1], b.head[1] - pb[1], f)]
  } else head = [lerp(a.head[0], b.head[0], f), lerp(a.head[1], b.head[1], f)]
  const mix = (x?: number[] | null, y?: number[] | null) => (x && y ? x.map((v, i) => lerp(v, y[i], f)) : x)
  const nb = a.body.length, nm = a.move.length
  return { head, body: out.slice(0, nb), move: out.slice(nb, nb + nm), prop: out.slice(nb + nm), ball: mix(a.ball, b.ball), face: mix(a.face, b.face) }
}

/** Stretches between held keyframes: [start frame, number of transitions]. Easing runs over a whole stretch. */
export function legs(fig: Figure): [number, number][] {
  const n = fig.frames.length
  const stops = fig.hold.map((h, i) => (h > 0 ? i : -1)).filter((i) => i >= 0)
  if (!stops.length) stops.push(0)
  return stops.map((s, i) => [s, ((stops[(i + 1) % stops.length] - s) % n + n) % n || n])
}

export const duration = (fig: Figure) => legs(fig).reduce((t, [s, m]) => t + fig.hold[s] + m * fig.tween, 0)
const ease = (u: number) => 0.5 - 0.5 * Math.cos(Math.PI * u)

/** The figure at time t (seconds). */
export function poseAt(fig: Figure, t: number): FigureFrame {
  const { frames, hold, tween } = fig
  const n = frames.length, total = duration(fig)
  if (n < 2 || total <= 0) return frames[0]
  let tm = ((t % total) + total) % total
  const ls = legs(fig)
  for (let i = 0; i < ls.length; i++) {
    const [s, m] = ls[i]
    if (tm < hold[s]) return frames[s]
    tm -= hold[s]
    const d = m * tween
    if (tm < d || i === ls.length - 1) {
      const x = ease(Math.min(tm / d, 1)) * m
      const k = Math.min(Math.floor(x), m - 1)
      return interp(fig, frames[(s + k) % n], frames[(s + k + 1) % n], x - k)
    }
    tm -= d
  }
  return frames[0]
}

// One clock for every animated figure on the page (one requestAnimationFrame loop, ~30 frames a second).
const listeners = new Set<(now: number) => void>()
let raf = 0, last = 0
function tick(now: number) {
  raf = listeners.size ? requestAnimationFrame(tick) : 0
  if (now - last < 32) return
  last = now
  listeners.forEach((l) => l(now))
}
export function onFrame(l: (now: number) => void): () => void {
  listeners.add(l)
  if (!raf) raf = requestAnimationFrame(tick)
  return () => {
    listeners.delete(l)
  }
}
