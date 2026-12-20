/**
 * Turning a camera recording into an animated stick figure (a physiotherapist records a new exercise on the portal).
 * A TypeScript port of the phone app's mobile/lib/device/recording.dart and the joint maths of pose.dart: the same
 * steps and thresholds, so a recording made on the web and one made on the phone come out alike. Pure functions,
 * tested in web/scripts/recording.test.mjs (the same cases as mobile/test/recording_test.dart).
 *
 * Only landmarks are kept, frame by frame (normalised 0..1, as the pose model gives them): the camera picture is
 * never stored or sent. Steps: drop frames without a person, smooth (moving average), find the joint that moves most,
 * trim the still start and end, pick keyframes (start, half way, the peak of the movement, half way back), and draw
 * them in the 120×120 figure box.
 *
 * Type-only imports: Node runs this file directly in the tests (--experimental-strip-types).
 */
import type { Figure, FigureFrame, FigureRig, Seg } from './figure'

// ------------------------------------------------------------------ body points (pose.dart)

/** Body points used by Physio: a subset of the 33 BlazePose landmarks (MediaPipe and ML Kit number them alike). */
export const BODY_POINTS = [
  'nose',
  'leftShoulder', 'rightShoulder', 'leftElbow', 'rightElbow', 'leftWrist', 'rightWrist',
  'leftHip', 'rightHip', 'leftKnee', 'rightKnee', 'leftAnkle', 'rightAnkle', 'leftFootIndex', 'rightFootIndex',
] as const
export type BodyPoint = (typeof BODY_POINTS)[number]

/** Index of each point in MediaPipe's 33-landmark pose (BlazePose topology; ML Kit uses the same numbering). */
export const BLAZEPOSE_INDEX: Record<BodyPoint, number> = {
  nose: 0, leftShoulder: 11, rightShoulder: 12, leftElbow: 13, rightElbow: 14, leftWrist: 15, rightWrist: 16,
  leftHip: 23, rightHip: 24, leftKnee: 25, rightKnee: 26, leftAnkle: 27, rightAnkle: 28, leftFootIndex: 31, rightFootIndex: 32,
}

/** One landmark, normalised to the camera image as shown (0..1), with the model's confidence. */
export type Landmark = { x: number; y: number; likelihood: number }

/** One frame of landmarks. aspect is image width / height, so angles are measured in real proportions. */
export type BodyPose = { points: Partial<Record<BodyPoint, Landmark>>; aspect: number }

/** One recorded frame: milliseconds since recording started, and the landmarks. */
export type TimedPose = { at: number; pose: BodyPose }

/** A pose from the model's 33 landmarks (MediaPipe NormalizedLandmark: x, y, visibility). mirror: as a selfie view shows it. */
export function poseFromLandmarks(lms: readonly { x: number; y: number; visibility?: number }[], aspect: number, mirror = false): BodyPose | null {
  if (lms.length < 33) return null
  const points: Partial<Record<BodyPoint, Landmark>> = {}
  for (const p of BODY_POINTS) {
    const l = lms[BLAZEPOSE_INDEX[p]]
    points[p] = { x: mirror ? 1 - l.x : l.x, y: l.y, likelihood: l.visibility ?? 1 }
  }
  return { points, aspect }
}

/** Interior angle at b in degrees (0..180). */
export function angleAt(a: [number, number], b: [number, number], c: [number, number]): number {
  const v1x = a[0] - b[0], v1y = a[1] - b[1], v2x = c[0] - b[0], v2y = c[1] - b[1]
  const d = Math.hypot(v1x, v1y) * Math.hypot(v2x, v2y)
  if (d === 0) return 0
  const cos = Math.min(1, Math.max(-1, (v1x * v2x + v1y * v2y) / d))
  return (Math.acos(cos) * 180) / Math.PI
}

/** Interior angle at b between b→a and b→c, in real proportions; null when a point is missing. */
export function poseAngle(pose: BodyPose, a: BodyPoint, b: BodyPoint, c: BodyPoint): number | null {
  const pa = pose.points[a], pb = pose.points[b], pc = pose.points[c]
  if (!pa || !pb || !pc) return null
  const k = pose.aspect
  return angleAt([pa.x * k, pa.y], [pb.x * k, pb.y], [pc.x * k, pc.y])
}

/** Joints the camera measures, in the phone's order (ties in suggestJoint go to the first). */
export const MEASURED_JOINTS = ['knee', 'hip', 'shoulder', 'elbow', 'ankle'] as const
export type Joint = (typeof MEASURED_JOINTS)[number]
export const isMeasuredJoint = (j: string): j is Joint => (MEASURED_JOINTS as readonly string[]).includes(j)

/** The three landmarks of a joint on one side (outer, joint, outer). */
export function jointPoints(joint: Joint, left: boolean): [BodyPoint, BodyPoint, BodyPoint] {
  const s = left ? 'left' : 'right'
  switch (joint) {
    case 'knee': return [`${s}Hip`, `${s}Knee`, `${s}Ankle`]
    case 'hip': return [`${s}Shoulder`, `${s}Hip`, `${s}Knee`]
    case 'shoulder': return [`${s}Hip`, `${s}Shoulder`, `${s}Elbow`]
    case 'elbow': return [`${s}Shoulder`, `${s}Elbow`, `${s}Wrist`]
    case 'ankle': return [`${s}Knee`, `${s}Ankle`, `${s}FootIndex`]
  }
}

/** The side to measure: the given side, or for "both" the side the camera sees best. */
export function leftSide(joint: Joint, pose: BodyPose, side: 'left' | 'right' | 'both' = 'both'): boolean {
  if (side !== 'both') return side === 'left'
  const seen = (l: boolean) => jointPoints(joint, l).reduce((s, p) => s + (pose.points[p]?.likelihood ?? 0), 0)
  return seen(true) >= seen(false)
}

/**
 * The movement angle (degrees from rest, 0 = rest), as the exercise screen measures it: knee/hip/elbow 180 − the
 * landmark angle, shoulder the angle itself (0 arm by the side), ankle |angle − 90|. Null when points are missing.
 */
export function measure(joint: Joint, pose: BodyPose, side: 'left' | 'right' | 'both' = 'both'): number | null {
  const [a, b, c] = jointPoints(joint, leftSide(joint, pose, side))
  const v = poseAngle(pose, a, b, c)
  if (v == null) return null
  return joint === 'shoulder' ? v : joint === 'ankle' ? Math.abs(v - 90) : 180 - v
}

/** Is the person in view? ok when every needed point is seen with confidence and inside the frame. */
export type ViewState = 'ok' | 'nobody' | 'feetOut' | 'partOut'

/** Points that must be seen for "whole body in view". */
export const WHOLE_BODY: BodyPoint[] = ['leftShoulder', 'rightShoulder', 'leftHip', 'rightHip', 'leftKnee', 'rightKnee', 'leftAnkle', 'rightAnkle']

export function viewState(pose: BodyPose | null, needed: readonly BodyPoint[] = WHOLE_BODY, minLikelihood = 0.5, margin = 0.02): ViewState {
  if (!pose || Object.keys(pose.points).length === 0) return 'nobody'
  const seen = (p: BodyPoint) => {
    const l = pose.points[p]
    return !!l && l.likelihood >= minLikelihood && l.x >= margin && l.x <= 1 - margin && l.y >= margin && l.y <= 1 - margin
  }
  const missing = needed.filter((p) => !seen(p))
  if (missing.length === 0) return 'ok'
  if (missing.length === needed.length) return 'nobody'
  const feet = new Set<BodyPoint>(['leftAnkle', 'rightAnkle', 'leftFootIndex', 'rightFootIndex'])
  return missing.every((p) => feet.has(p)) ? 'feetOut' : 'partOut'
}

// ------------------------------------------------------------------ the recording pipeline (recording.dart)

const sum = (v: number[]) => v.reduce((a, b) => a + b, 0)
const maxOf = (v: number[]) => v.reduce((a, b) => Math.max(a, b), -Infinity)
const minOf = (v: number[]) => v.reduce((a, b) => Math.min(a, b), Infinity)
const indexWhere = (v: number[], f: (x: number) => boolean, start = 0) => {
  for (let i = Math.max(0, start); i < v.length; i++) if (f(v[i])) return i
  return -1
}
const lastIndexWhere = (v: number[], f: (x: number) => boolean) => {
  for (let i = v.length - 1; i >= 0; i--) if (f(v[i])) return i
  return -1
}
/** Dart's round(): halves away from zero. */
const dartRound = (v: number) => Math.sign(v) * Math.round(Math.abs(v))
const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v))

/**
 * Keeps frames that found a person; a point missing in one frame is filled in from the frame before (frames before
 * every point has been seen once are dropped).
 */
export function cleanFrames(raw: readonly (TimedPose | null)[], minLikelihood = 0.3): TimedPose[] {
  const out: TimedPose[] = []
  let last: Partial<Record<BodyPoint, Landmark>> | null = null
  for (const f of raw) {
    if (!f || Object.keys(f.pose.points).length === 0) continue
    const pts: Partial<Record<BodyPoint, Landmark>> = {}
    for (const p of BODY_POINTS) {
      const l = f.pose.points[p]
      if (l && l.likelihood >= minLikelihood) pts[p] = l
      else if (last?.[p]) pts[p] = last[p]
    }
    if (Object.keys(pts).length < BODY_POINTS.length) {
      // Not every point seen yet.
      if (Object.keys(pts).length) last = { ...(last ?? {}), ...pts }
      continue
    }
    last = pts
    out.push({ at: f.at, pose: { points: pts, aspect: f.pose.aspect } })
  }
  return out
}

/** Centred moving average of every point over `window` frames (odd; the ends use what there is). */
export function smoothFrames(frames: readonly TimedPose[], window = 5): TimedPose[] {
  const h = Math.floor(window / 2)
  return frames.map((f, i) => {
    const lo = Math.max(0, i - h), hi = Math.min(frames.length - 1, i + h), n = hi - lo + 1
    const points: Partial<Record<BodyPoint, Landmark>> = {}
    for (const p of BODY_POINTS) {
      let x = 0, y = 0
      for (let k = lo; k <= hi; k++) {
        x += frames[k].pose.points[p]!.x
        y += frames[k].pose.points[p]!.y
      }
      points[p] = { x: x / n, y: y / n, likelihood: f.pose.points[p]!.likelihood }
    }
    return { at: f.at, pose: { points, aspect: f.pose.aspect } }
  })
}

/** Moving average of a plain series (same rule as smoothFrames). */
export function smoothSeries(v: readonly number[], window = 5): number[] {
  const h = Math.floor(window / 2)
  return v.map((_, i) => {
    const lo = Math.max(0, i - h), hi = Math.min(v.length - 1, i + h)
    return sum(v.slice(lo, hi + 1)) / (hi - lo + 1)
  })
}

/** The joint angle (degrees from rest) in every frame. */
export const angleSeries = (frames: readonly TimedPose[], joint: Joint, left: boolean) =>
  frames.map((f) => measure(joint, f.pose, left ? 'left' : 'right') ?? 0)

/** The joint and side that move most, with the angle range seen. */
export type JointSuggestion = { joint: Joint; left: boolean; range: number }

export function suggestJoint(frames: readonly TimedPose[]): JointSuggestion {
  let best: JointSuggestion = { joint: 'knee', left: true, range: 0 }
  for (const joint of MEASURED_JOINTS) {
    for (const left of [true, false]) {
      const s = angleSeries(frames, joint, left)
      if (!s.length) continue
      const range = maxOf(s) - minOf(s)
      if (range > best.range + 0.01) best = { joint, left, range }
    }
  }
  return best
}

/**
 * Trims the still start and end: the first and last frames where the angle has moved more than minMove degrees (or
 * 12 % of its range, if larger) from where it started / ended, widened by margin frames. Returns [first, last], inclusive.
 */
export function trimIdle(angles: readonly number[], minMove = 5, margin = 3): [number, number] {
  if (angles.length < 3) return [0, angles.length - 1]
  const range = maxOf([...angles]) - minOf([...angles])
  const th = Math.max(minMove, 0.12 * range)
  const a0 = angles[0], a1 = angles[angles.length - 1]
  let first = indexWhere([...angles], (v) => Math.abs(v - a0) > th)
  let last = lastIndexWhere([...angles], (v) => Math.abs(v - a1) > th)
  if (first < 0 || last < 0 || last < first) return [0, angles.length - 1]
  first = Math.max(0, first - margin)
  last = Math.min(angles.length - 1, last + margin)
  return [first, last]
}

/** Keyframe positions (frame indexes) in a trimmed recording; holdFrames: frames the peak was held (within 8 %). */
export type Keyframes = { start: number; up: number; peak: number; down: number; back: number; holdFrames: number }
export const figureFrames = (k: Keyframes) => [k.start, k.up, k.peak, k.down]

/** Start, the peak of the first repetition, the way back, and the half-way points between them, on the main joint's angle. */
export function pickKeyframes(angles: readonly number[]): Keyframes {
  const n = angles.length
  if (n < 4) return { start: 0, up: Math.min(1, n - 1), peak: Math.min(2, n - 1), down: Math.min(2, n - 1), back: n - 1, holdFrames: 0 }
  const a0 = angles[0]
  const exc = angles.map((v) => Math.abs(v - a0))
  const maxExc = maxOf(exc)
  if (maxExc <= 0) return { start: 0, up: Math.floor(n / 3), peak: Math.floor(n / 2), down: Math.floor((2 * n) / 3), back: n - 1, holdFrames: 0 }
  // The first repetition: from where it first gets 80 % of the way, to where it drops below half again.
  const i80 = indexWhere(exc, (e) => e >= 0.8 * maxExc)
  let j = indexWhere(exc, (e) => e < 0.5 * maxExc, i80)
  if (j < 0) j = n
  let peak = i80
  for (let i = i80; i < j; i++) if (exc[i] > exc[peak]) peak = i
  const th = Math.max(3, 0.12 * maxExc)
  let back = indexWhere(exc, (e) => e <= th, peak)
  if (back < 0) back = n - 1
  const nearest = (from: number, to: number, value: number) => {
    let k = from
    for (let i = from; i <= to; i++) if (Math.abs(exc[i] - value) < Math.abs(exc[k] - value)) k = i
    return k
  }
  const up = peak > 0 ? nearest(0, peak, exc[peak] / 2) : 0
  const down = back > peak ? nearest(peak, back, exc[peak] / 2) : peak
  let hold = 0
  for (let i = peak; i < n && exc[i] >= 0.92 * exc[peak]; i++) hold++
  for (let i = peak - 1; i >= 0 && exc[i] >= 0.92 * exc[peak]; i--) hold++
  return { start: 0, up, peak, down, back, holdFrames: hold }
}

/** Bones of the recorded figure, as point pairs; "shoulderMid"/"hipMid" are the middle of left and right. */
type FigPoint = BodyPoint | 'shoulderMid' | 'hipMid'
const BONES: [FigPoint, FigPoint][] = [
  ['hipMid', 'shoulderMid'],
  ['leftShoulder', 'rightShoulder'],
  ['leftHip', 'rightHip'],
  ['leftShoulder', 'leftElbow'], ['leftElbow', 'leftWrist'],
  ['rightShoulder', 'rightElbow'], ['rightElbow', 'rightWrist'],
  ['leftHip', 'leftKnee'], ['leftKnee', 'leftAnkle'], ['leftAnkle', 'leftFootIndex'],
  ['rightHip', 'rightKnee'], ['rightKnee', 'rightAnkle'], ['rightAnkle', 'rightFootIndex'],
]
/** Skeleton lines for drawing landmarks over the camera picture. */
export const SKELETON: [BodyPoint, BodyPoint][] = BONES.filter((b): b is [BodyPoint, BodyPoint] => b[0] !== 'hipMid')
  .concat([['leftShoulder', 'leftHip'], ['rightShoulder', 'rightHip']])

/** A point in real proportions (x scaled by the image aspect, y as is). */
function real(p: BodyPose, point: FigPoint): [number, number] {
  const at = (b: BodyPoint): [number, number] => [p.points[b]!.x * p.aspect, p.points[b]!.y]
  const mid = (a: BodyPoint, b: BodyPoint): [number, number] => [(at(a)[0] + at(b)[0]) / 2, (at(a)[1] + at(b)[1]) / 2]
  if (point === 'shoulderMid') return mid('leftShoulder', 'rightShoulder')
  if (point === 'hipMid') return mid('leftHip', 'rightHip')
  return at(point)
}

/**
 * Draws the keyframe poses in the 120×120 box: scaled to the body's size, centred, feet on the floor line. Bones that
 * turn more than moveDegrees between keyframes are the green "moving" lines.
 */
export function figureFromPoses(poses: readonly BodyPose[], holdSeconds = 1, tweenSeconds = 0.9, moveDegrees = 15): Figure {
  if (poses.length < 2) throw new Error('A figure needs at least two poses')
  const pts = poses.map((p) => BONES.map(([a, b]) => [real(p, a), real(p, b)] as const))
  const heads = poses.map((p) => real(p, 'nose'))
  const xs = [...pts.flatMap((f) => f.flatMap(([a, b]) => [a[0], b[0]])), ...heads.map((h) => h[0])]
  const ys = [...pts.flatMap((f) => f.flatMap(([a, b]) => [a[1], b[1]])), ...heads.map((h) => h[1])]
  const minX = minOf(xs), maxX = maxOf(xs), minY = minOf(ys), maxY = maxOf(ys)
  const w = Math.max(maxX - minX, 1e-6), h = Math.max(maxY - minY, 1e-6)
  // Leave room for the head circle (radius 9) above and the floor below.
  const s = Math.min(84 / h, 100 / w)
  const floor = 104
  const cx = (minX + maxX) / 2
  const fx = (x: number) => clamp(60 + (x - cx) * s, -15, 135)
  const fy = (y: number) => clamp(floor - (maxY - y) * s, -15, 135)
  const r1 = (v: number) => dartRound(v * 10) / 10
  const line = ([a, b]: readonly [[number, number], [number, number]]): Seg => [r1(fx(a[0])), r1(fy(a[1])), r1(fx(b[0])), r1(fy(b[1]))]

  // Which bones move: the largest change of direction across the keyframes.
  const moving = new Set<number>()
  for (let k = 0; k < BONES.length; k++) {
    const dir = (f: number) => Math.atan2(pts[f][k][1][1] - pts[f][k][0][1], pts[f][k][1][0] - pts[f][k][0][0])
    let turn = 0
    for (let f = 1; f < poses.length; f++) {
      let d = Math.abs(dir(f) - dir(0))
      if (d > Math.PI) d = 2 * Math.PI - d
      turn = Math.max(turn, (d * 180) / Math.PI)
    }
    if (turn >= moveDegrees) moving.add(k)
  }
  if (moving.size === 0) moving.add(BONES.length - 4) // right shin: something is always green
  const frames: FigureFrame[] = poses.map((_, f) => ({
    head: [r1(fx(heads[f][0])), r1(fy(heads[f][1]) - 2)],
    body: BONES.flatMap((_b, k) => (moving.has(k) ? [] : [line(pts[f][k])])),
    move: BONES.flatMap((_b, k) => (moving.has(k) ? [line(pts[f][k])] : [])),
    prop: [],
    ball: null,
    face: null,
  }))
  const hold: number[] = frames.map((_, i) => (i === 0 ? 0.6 : 0))
  if (frames.length >= 3) hold[Math.floor(frames.length / 2)] = clamp(holdSeconds, 0.3, 2.5)
  if (frames.length === 2) hold[1] = clamp(holdSeconds, 0.3, 2.5)
  return { scene: { ground: floor }, frames, hold, tween: clamp(tweenSeconds, 0.35, 2.0), rig: buildRig(frames) }
}

// ------------------------------------------------------------------ rig (figure_anim.dart buildRig, backend figures.build_rig)

const JOIN_PX = 3, HEAD_REACH_PX = 16
const segEnd = (s: Seg, e: number): [number, number] => (e === 0 ? [s[0], s[1]] : [s[2], s[3]])
const dist = (p: [number, number], q: [number, number]) => Math.hypot(p[0] - q[0], p[1] - q[1])

/**
 * Which line end each line follows when the figure is played (the server works the rig out again on save; this one
 * is for the preview). Same rules as the phone's buildRig and backend/app/figures.py build_rig.
 */
export function buildRig(frames: readonly FigureFrame[]): FigureRig {
  const segs = frames.map((f) => [...f.body, ...f.move, ...f.prop])
  const n = segs[0].length
  const coincide = (k: number, j: number, e: number) => segs.every((s) => dist(segEnd(s[k], 0), segEnd(s[j], e)) <= JOIN_PX)
  const still = (k: number, e: number) => segs.every((s) => dist(segEnd(s[k], e), segEnd(segs[0][k], e)) <= 0.01)
  const pivot: ([number, number] | null)[] = new Array(n).fill(null)
  const order: number[] = []
  const done = new Set<number>()
  while (order.length < n) {
    let added = false
    for (let k = 0; k < n; k++) {
      if (done.has(k)) continue
      for (const j of [...order]) {
        const hit = coincide(k, j, 1) ? 1 : coincide(k, j, 0) ? 0 : null
        if (hit != null) {
          pivot[k] = [j, hit]
          order.push(k)
          done.add(k)
          added = true
          break
        }
      }
    }
    if (added) continue
    const rest = [...Array(n).keys()].filter((k) => !done.has(k))
    const root = rest.find((k) => still(k, 0)) ?? rest.find((k) => !rest.some((j) => j !== k && (coincide(k, j, 0) || coincide(k, j, 1)))) ?? rest[0]
    order.push(root)
    done.add(root)
  }
  const pin = [...Array(n).keys()].map((k) => still(k, 1))
  const nlimb = frames[0].body.length + frames[0].move.length
  let head: [number, number] | null = null
  let best: number | null = null
  for (let k = 0; k < nlimb; k++) {
    for (const e of [0, 1]) {
      const ds = frames.map((f, i) => dist([f.head[0], f.head[1]], segEnd(segs[i][k], e)))
      if (maxOf(ds) > HEAD_REACH_PX) continue
      const mean = sum(ds) / ds.length
      if (best == null || mean < best) {
        head = [k, e]
        best = mean
      }
    }
  }
  return { order, pivot, pin, head }
}

// ------------------------------------------------------------------ whole recording

/** Everything worked out from one recording, for the review form. */
export type RecordedExercise = {
  figure: Figure
  joint: Joint
  left: boolean
  angleMin: number
  angleMax: number
  holdSeconds: number
  seconds: number
  framesSeen: number
  framesKept: number
  /** "side" or "front", from how wide the shoulders look against the trunk. */
  view: 'side' | 'front'
  /** The trimmed, smoothed frames (kept so the limits can be worked out again for another joint). */
  frames: TimedPose[]
}

/** Angle limits [lowest, highest] for a joint from the recorded frames. */
export function angleLimits(frames: readonly TimedPose[], joint: Joint, left: boolean): [number, number] {
  const s = angleSeries(frames, joint, left)
  if (!s.length) return [0, 0]
  return [Math.max(0, dartRound(minOf(s))), dartRound(maxOf(s))]
}

/** Why a recording cannot be used. */
export type RecordingProblemReason = 'too_short' | 'nobody' | 'no_movement'
export class RecordingProblem extends Error {
  readonly reason: RecordingProblemReason
  constructor(reason: RecordingProblemReason) {
    super(`RecordingProblem(${reason})`)
    this.reason = reason
  }
}

/** The whole pipeline: raw frames → figure, joint, limits. Throws RecordingProblem. */
export function processRecording(raw: readonly (TimedPose | null)[], minSeconds = 3): RecordedExercise {
  const seen = raw.filter((f): f is TimedPose => f != null)
  if (!seen.length) throw new RecordingProblem('nobody')
  const secs = (seen[seen.length - 1].at - seen[0].at) / 1000
  if (secs < minSeconds - 0.25) throw new RecordingProblem('too_short')
  const clean = cleanFrames(raw)
  if (clean.length < 8) throw new RecordingProblem('nobody')
  const smooth = smoothFrames(clean)
  const sug = suggestJoint(smooth)
  if (sug.range < 8) throw new RecordingProblem('no_movement')
  const angles = smoothSeries(angleSeries(smooth, sug.joint, sug.left))
  const [a, b] = trimIdle(angles)
  const kept = smooth.slice(a, b + 1)
  const ka = angles.slice(a, b + 1)
  const k = pickKeyframes(ka)
  const dt = kept.length > 1 ? Math.trunc(kept[kept.length - 1].at - kept[0].at) / 1000 / (kept.length - 1) : 1 / 15
  const hold = k.holdFrames * dt
  const figure = figureFromPoses(figureFrames(k).map((i) => kept[i].pose), hold < 0.3 ? 0.8 : hold, (Math.max(1, k.peak - k.start) * dt) / 2)
  const [lo, hi] = angleLimits(kept, sug.joint, sug.left)
  const p = kept[k.start].pose
  const shoulders = Math.abs((p.points.leftShoulder!.x - p.points.rightShoulder!.x) * p.aspect)
  const trunk = Math.abs(real(p, 'shoulderMid')[1] - real(p, 'hipMid')[1])
  return {
    figure, joint: sug.joint, left: sug.left, angleMin: lo, angleMax: hi, holdSeconds: dartRound(hold), seconds: secs,
    framesSeen: raw.length, framesKept: kept.length, view: trunk > 0 && shoulders < 0.4 * trunk ? 'side' : 'front', frames: kept,
  }
}

// ------------------------------------------------------------------ a synthetic person (pose.dart syntheticPose)

/**
 * A side-view seated figure with the given joint at `value` degrees from rest. Drives the unit tests (and the
 * development-only simulated camera) through the same angle maths as the real camera.
 */
export function syntheticPose(joint: Joint, value: number, aspect = 0.75, likelihood = 0.95): BodyPose {
  const rad = (d: number) => (d * Math.PI) / 180
  const step = (from: [number, number], deg: number, len: number): [number, number] => [from[0] + Math.cos(rad(deg)) * len, from[1] + Math.sin(rad(deg)) * len]
  const hip: [number, number] = [aspect * 0.38, 0.55]
  const shoulder = step(hip, -90, 0.27)
  const nose = step(shoulder, -90, 0.1)
  // Angles: 0° points right, 90° down. Seated: thigh forward, shin down.
  const hipFlex = joint === 'hip' ? value : 90
  const thigh = 90 - hipFlex
  const knee = step(hip, thigh, 0.2)
  const kneeFlex = joint === 'knee' ? value : 90
  const ankle = step(knee, thigh + kneeFlex, 0.2)
  const toe = step(ankle, thigh + kneeFlex - 90 - (joint === 'ankle' ? value : 0), 0.06)
  const shoulderFlex = joint === 'shoulder' ? value : 20
  const elbow = step(shoulder, 90 - shoulderFlex, 0.13)
  const elbowFlex = joint === 'elbow' ? value : 20
  const wrist = step(elbow, 90 - shoulderFlex - elbowFlex, 0.12)
  const l = (o: [number, number]): Landmark => ({ x: o[0] / aspect, y: o[1], likelihood })
  const points: Partial<Record<BodyPoint, Landmark>> = { nose: l(nose) }
  for (const s of ['left', 'right'] as const) {
    points[`${s}Shoulder`] = l(shoulder)
    points[`${s}Elbow`] = l(elbow)
    points[`${s}Wrist`] = l(wrist)
    points[`${s}Hip`] = l(hip)
    points[`${s}Knee`] = l(knee)
    points[`${s}Ankle`] = l(ankle)
    points[`${s}FootIndex`] = l(toe)
  }
  return { points, aspect }
}
