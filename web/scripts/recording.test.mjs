// The web port of the phone's recording pipeline (mobile/lib/device/recording.dart): the same cases as
// mobile/test/recording_test.dart, so a recording made on the portal comes out like one made on the phone.
// Run: npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'

const R = await import('../src/modules/physio/recording.ts')
const { duration } = await import('../src/modules/physio/figure.ts')
const { cleanFrames, measure, pickKeyframes, processRecording, smoothFrames, smoothSeries, suggestJoint, syntheticPose, trimIdle, figureFrames, angleLimits, RecordingProblem } = R

const close = (actual, expected, tol, msg) => assert.ok(Math.abs(actual - expected) <= tol, `${msg ?? ''} expected ${expected} ± ${tol}, got ${actual}`)
const within = (v, lo, hi, msg) => assert.ok(v >= lo && v <= hi, `${msg ?? ''} expected ${lo}..${hi}, got ${v}`)

/**
 * A recording at 15 frames a second of a joint moving between rest and peak: still for `idle` seconds, then `reps`
 * repetitions of `repSeconds`, then still again (milliseconds rounded, like the Dart Duration).
 */
function kneeRecording({ rest = 10, peak = 90, idle = 1, reps = 2, repSeconds = 2, joint = 'knee' } = {}) {
  const fps = 15
  const out = []
  let t = 0
  const add = (v) => out.push({ at: Math.round((t++ * 1000) / fps), pose: syntheticPose(joint, v) })
  for (let i = 0; i < idle * fps; i++) add(rest)
  for (let r = 0; r < reps; r++) {
    const n = Math.round(repSeconds * fps)
    for (let i = 0; i < n; i++) add(rest + (peak - rest) * (0.5 - 0.5 * Math.cos((2 * Math.PI * i) / n)))
  }
  for (let i = 0; i < idle * fps; i++) add(rest)
  return out
}

test('moving average smooths jitter and keeps the ends', () => {
  const s = smoothSeries([0, 10, 0, 10, 0], 3)
  ;[5, 10 / 3, 20 / 3, 10 / 3, 5].forEach((v, i) => close(s[i], v, 1e-9))
  assert.deepEqual(smoothSeries([4, 4, 4]), [4, 4, 4])
  const frames = kneeRecording()
  const sm = smoothFrames(frames)
  assert.equal(sm.length, frames.length)
  close(measure('knee', sm[0].pose), 10, 0.5)
})

test('idle start and end are trimmed', () => {
  const angles = [...Array(10).fill(10), ...Array.from({ length: 20 }, (_, i) => 10 + 80 * Math.sin((Math.PI * i) / 20)), ...Array(10).fill(10)]
  const [a, b] = trimIdle(angles, 5, 2)
  within(a, 8, 11)
  within(b, 28, 32)
  // Nothing moves: nothing to trim.
  assert.deepEqual(trimIdle([5, 5, 5, 5]), [0, 3])
})

test('keyframes: start, half way, the first peak, half way back', () => {
  const angles = []
  for (let r = 0; r < 2; r++) for (let i = 0; i < 30; i++) angles.push(80 * (0.5 - 0.5 * Math.cos((2 * Math.PI * i) / 30)) * (r === 0 ? 1 : 1.05))
  const k = pickKeyframes(angles)
  assert.equal(k.start, 0)
  assert.equal(k.peak, 15, 'the first repetition, not the slightly bigger second one')
  close(angles[k.up], 40, 10)
  close(angles[k.down], 40, 10)
  assert.ok(k.up < k.peak)
  assert.ok(k.down > k.peak)
  within(k.back, 26, 32)
  assert.deepEqual(figureFrames(k), [k.start, k.up, k.peak, k.down])
})

test('the joint that moves most is suggested', () => {
  for (const j of ['knee', 'hip', 'shoulder', 'elbow']) {
    const frames = smoothFrames(cleanFrames(kneeRecording({ joint: j, rest: 10, peak: 80 })))
    const s = suggestJoint(frames)
    assert.equal(s.joint, j)
    close(s.range, 70, 6, j)
  }
})

test('missing points are filled from the frame before; frames without a person are dropped', () => {
  const raw = kneeRecording()
  const p = raw[5].pose
  const pts = { ...p.points }
  delete pts.leftWrist
  raw[5] = { at: raw[5].at, pose: { points: pts, aspect: p.aspect } }
  raw[6] = null
  const clean = cleanFrames(raw)
  assert.equal(clean.length, raw.length - 1)
  assert.equal(clean[5].pose.points.leftWrist.x, raw[4].pose.points.leftWrist.x)
})

test('a recording becomes a looping figure in the 120 box, with joint and limits', () => {
  const r = processRecording(kneeRecording())
  assert.equal(r.joint, 'knee')
  within(r.angleMin, 8, 16)
  within(r.angleMax, 84, 91)
  assert.equal(r.figure.frames.length, 4)
  assert.ok(r.framesKept < r.framesSeen, 'still start and end trimmed')
  assert.equal(r.view, 'side')
  const f = r.figure
  assert.ok(f.frames[0].move.length > 0, 'the shins are the moving lines')
  const lines = (fr) => [...fr.body, ...fr.move, ...fr.prop]
  assert.equal(f.rig.order.length, lines(f.frames[0]).length)
  const all = [...f.frames.flatMap((fr) => lines(fr).flat()), ...f.frames.flatMap((fr) => fr.head)]
  assert.ok(all.every((v) => v >= -15 && v <= 135))
  const ys = f.frames.flatMap((fr) => lines(fr).flatMap((s) => [s[1], s[3]]))
  close(Math.max(...ys), 104, 0.2, 'feet on the floor line')
  const xs = f.frames.flatMap((fr) => lines(fr).flatMap((s) => [s[0], s[2]]))
  assert.ok(Math.max(Math.max(...ys) - Math.min(...ys), Math.max(...xs) - Math.min(...xs)) > 60, 'scaled up to the box')
  within(duration(f), 1.5, 8)
  // The peak keyframe is held; the half-way ones pass through.
  assert.ok(f.hold[2] > 0)
  assert.equal(f.hold[1], 0)
  // Limits for another joint from the same frames.
  close(angleLimits(r.frames, 'hip', r.left)[1], 90, 2)
  // What the API stores: plain JSON with the shape backend figures.normalise expects.
  const json = JSON.parse(JSON.stringify(f))
  assert.deepEqual(Object.keys(json).sort(), ['frames', 'hold', 'rig', 'scene', 'tween'])
  assert.equal(json.hold.length, json.frames.length)
})

test('unusable recordings say why', () => {
  const reason = (raw) => {
    try {
      processRecording(raw)
    } catch (e) {
      assert.ok(e instanceof RecordingProblem)
      return e.reason
    }
    return 'ok'
  }
  assert.equal(reason(kneeRecording({ idle: 0.5, reps: 1, repSeconds: 1 })), 'too_short')
  assert.equal(reason(kneeRecording({ peak: 12 })), 'no_movement')
  assert.equal(reason(Array(60).fill(null)), 'nobody')
})

test('MediaPipe landmarks map to the same body points (BlazePose numbering), mirrored for a selfie view', () => {
  const lms = Array.from({ length: 33 }, (_, i) => ({ x: i / 100, y: i / 50, visibility: 0.9 }))
  const p = R.poseFromLandmarks(lms, 4 / 3)
  assert.equal(p.points.leftKnee.x, 0.25)
  assert.equal(p.points.rightFootIndex.y, 32 / 50)
  assert.equal(p.points.nose.likelihood, 0.9)
  close(R.poseFromLandmarks(lms, 4 / 3, true).points.leftShoulder.x, 0.89, 1e-9)
  assert.equal(R.poseFromLandmarks(lms.slice(0, 20), 1), null)
  assert.equal(R.viewState(null), 'nobody')
  assert.equal(R.viewState(syntheticPose('knee', 45)), 'ok')
})
