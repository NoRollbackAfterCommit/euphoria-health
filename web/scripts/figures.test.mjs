// The web copy of the exercise figures must match backend/library/figures.json (the one source the phone app and
// the GIF endpoint use too). Regenerate with: cd backend && python -m app.figures gen
// Run: npm test   (node --experimental-strip-types --test scripts/)
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'

const source = JSON.parse(readFileSync(new URL('../../backend/library/figures.json', import.meta.url), 'utf8'))
const { FIGURES, FIGURES_VERSION } = await import('../src/modules/physio/figures.gen.ts')
const { duration, poseAt } = await import('../src/modules/physio/figure.ts')

test('the web figures have the same drawing keys and keyframes as the source', () => {
  assert.deepEqual(Object.keys(FIGURES).sort(), Object.keys(source.figures).sort())
  assert.equal(FIGURES_VERSION, source.version)
  for (const [key, src] of Object.entries(source.figures)) {
    const fig = FIGURES[key]
    assert.equal(fig.frames.length, 1 + (src.keys?.length ?? 0), key)
    assert.deepEqual(fig.frames[0].head, src.pose.head, key)
    assert.equal(fig.rig.order.length, fig.frames[0].body.length + fig.frames[0].move.length + fig.frames[0].prop.length, key)
  }
})

test('playback starts on the still drawing, loops, and keeps limbs whole', () => {
  for (const [key, fig] of Object.entries(FIGURES)) {
    if (fig.hold[0] > 0) assert.deepEqual(poseAt(fig, 0), fig.frames[0], key)
    const total = duration(fig)
    assert.ok(total > 1 && total < 7, key)
    for (let i = 1; i < 12; i++) {
      const p = poseAt(fig, (i * total) / 12)
      for (const s of [...p.body, ...p.move]) assert.ok(s.every((v) => Number.isFinite(v) && v > -25 && v < 145), key)
    }
  }
  const k = FIGURES.knee_bend, a = k.frames[0].move[0], b = k.frames[1].move[0]
  const len = (s) => Math.hypot(s[2] - s[0], s[3] - s[1])
  const mid = poseAt(k, k.hold[0] + k.tween / 2).move[0]
  assert.ok(Math.abs(len(mid) - (len(a) + len(b)) / 2) < 0.01)
})
