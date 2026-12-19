// node --test aurora/rebirth/motion/tests/core.test.mjs
import test from 'node:test'
import assert from 'node:assert/strict'
import { qFromAxisAngle, qAngle, qMul, qToVec, vecToQ, len, sub } from '../quat.js'
import { decaySpring, velocitySpring, predictTrajectory } from '../spring.js'
import { Inertializer } from '../inertialize.js'
import { MotionDatabase, MatchingController, FEATURE_SIZE } from '../matching.js'
import { strideWarp, orientationWarp } from '../warp.js'
import { twoBone, pelvisOffset, footAlign } from '../ik.js'

test('rotation vector round trip', () => {
  const q = qFromAxisAngle([0, 1, 0], 1.2)
  assert.ok(qAngle(q, vecToQ(qToVec(q))) < 1e-9)
})
test('decay spring reaches zero without overshoot', () => {
  let x = 1, v = 0
  for (let i = 0; i < 120; i++) { [x, v] = decaySpring(x, v, 0.1, 1 / 60); assert.ok(x > -1e-6) }
  assert.ok(Math.abs(x) < 1e-3)
})
test('velocity spring converges to goal speed', () => {
  let p = 0, v = 0, a = 0
  for (let i = 0; i < 120; i++) [p, v, a] = velocitySpring(p, v, a, 3, 0.2, 1 / 60)
  assert.ok(Math.abs(v - 3) < 0.01)
  const traj = predictTrajectory([0, 0], [0, 0], [0, 0], [1.4, 0], 0.2, [0.33, 0.67, 1.0])
  assert.ok(traj[2][0] > traj[1][0] && traj[1][0] > traj[0][0] && traj[2][0] < 1.4)
})
test('inertialization: no pop at the switch, converges to the new clip', () => {
  const n = 3, dt = 1 / 60
  const A = Array.from({ length: n }, (_, i) => qFromAxisAngle([1, 0, 0], 0.2 * i))
  const B = Array.from({ length: n }, (_, i) => qFromAxisAngle([0, 0, 1], 0.9 - 0.1 * i))
  const zero = Array.from({ length: n }, () => [0, 0, 0])
  const iz = new Inertializer(n, 0.1)
  const before = iz.update(dt, A)
  iz.transition(A, zero, B, zero)
  const after = iz.update(0, B)
  for (let i = 0; i < n; i++) assert.ok(qAngle(before[i], after[i]) < 1e-6, 'pose continuous at transition')
  let out
  for (let k = 0; k < 90; k++) out = iz.update(dt, B)
  for (let i = 0; i < n; i++) assert.ok(qAngle(out[i], B[i]) < 0.01, 'converged')
})
test('motion matching finds the frame whose future fits the query', () => {
  const frames = 300, D = FEATURE_SIZE, f = new Float32Array(frames * D)
  // clip 0: walking forward at 1.4 m/s, clip 1: standing, clip 2: turning left
  for (let i = 0; i < frames; i++) {
    const clip = Math.floor(i / 100), o = i * D
    const sp = clip === 0 ? 1.4 : clip === 1 ? 0 : 1.0
    for (let k = 0; k < 3; k++) {
      const t = (k + 1) / 3
      f[o + 2 * k] = clip === 2 ? -Math.sin(t) * sp : 0
      f[o + 2 * k + 1] = -sp * t * (clip === 2 ? Math.cos(t) : 1)
      f[o + 6 + 2 * k] = clip === 2 ? -Math.sin(t * 1.5) : 0
      f[o + 6 + 2 * k + 1] = clip === 2 ? -Math.cos(t * 1.5) : -1
    }
    f[o + 26] = -sp
  }
  const db = new MotionDatabase(f, [{ clip: 'walk', start: 0, end: 100 }, { clip: 'idle', start: 100, end: 200 }, { clip: 'turn', start: 200, end: 300 }])
  const q = Array.from(f.slice(150 * D, 151 * D))
  const r = db.search(q)
  assert.ok(r.frame >= 100 && r.frame < 200, 'idle query lands in idle clip, got ' + r.frame)
  const ctl = new MatchingController(db); let jumps = 0; ctl.onJump = () => jumps++
  ctl.frame = 10
  for (let k = 0; k < 30; k++) ctl.step(1 / 60, q, [0, 0])
  assert.ok(ctl.frame >= 100 && ctl.frame < 200 && jumps >= 1)
})
test('stride warping keeps rate within limits and scales the rest into the stride', () => {
  const w = strideWarp(1.4, 2.0)
  assert.ok(w.rate <= 1.25 && Math.abs(w.rate * w.stride * 1.4 - 2.0) < 1e-9)
  const o = orientationWarp(Math.PI / 2, 0)
  assert.ok(Math.abs(o.hip) <= 0.75 && Math.abs(o.spine.reduce((a, b) => a + b, 0) + o.hip) < 1e-9)
  assert.ok(Math.abs(orientationWarp(Math.PI, 0).hip) < 1e-9, 'backpedal does not twist the hips')
})
test('two-bone IK reaches reachable targets and keeps bone lengths', () => {
  const root = [0, 0.9, 0], target = [0.05, 0.12, -0.15]
  const { joint, tip } = twoBone(root, target, 0.43, 0.42, [0, 0, -1])
  assert.ok(Math.abs(len(sub(joint, root)) - 0.43) < 1e-6)
  assert.ok(Math.abs(len(sub(tip, joint)) - 0.42) < 1e-6)
  assert.ok(len(sub(tip, target)) < 1e-6)
  assert.ok(joint[2] < 0, 'knee bends forward toward the pole')
  assert.equal(pelvisOffset([[0, 0.9, 0]], [[0, -0.1, 0]], 0.85), -0.15000000000000002)
  assert.ok(footAlign([0, 1, 0]).pitch === 0)
})
