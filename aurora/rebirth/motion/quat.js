// Minimal quaternion / vector maths for the Hainan Motion Engine core.
// Arrays are [x, y, z, w]; no engine dependency so the core runs in Node tests and in the browser.
export const qIdentity = () => [0, 0, 0, 1]
export function qMul(a, b, o = [0, 0, 0, 1]) {
  const [ax, ay, az, aw] = a, [bx, by, bz, bw] = b
  o[0] = aw * bx + ax * bw + ay * bz - az * by
  o[1] = aw * by - ax * bz + ay * bw + az * bx
  o[2] = aw * bz + ax * by - ay * bx + az * bw
  o[3] = aw * bw - ax * bx - ay * by - az * bz
  return o
}
export const qInv = (q) => [-q[0], -q[1], -q[2], q[3]]
export function qNorm(q) { const l = Math.hypot(...q) || 1; return [q[0] / l, q[1] / l, q[2] / l, q[3] / l] }
export function qAbs(q) { return q[3] < 0 ? [-q[0], -q[1], -q[2], -q[3]] : q }
// scaled-angle-axis (rotation vector) <-> quaternion
export function qToVec(q) {
  q = qAbs(q); const s = Math.hypot(q[0], q[1], q[2])
  if (s < 1e-9) return [2 * q[0], 2 * q[1], 2 * q[2]]
  const a = 2 * Math.atan2(s, q[3]) / s
  return [q[0] * a, q[1] * a, q[2] * a]
}
export function vecToQ(v) {
  const a = Math.hypot(v[0], v[1], v[2])
  if (a < 1e-9) return qNorm([v[0] / 2, v[1] / 2, v[2] / 2, 1])
  const s = Math.sin(a / 2) / a
  return [v[0] * s, v[1] * s, v[2] * s, Math.cos(a / 2)]
}
export function qFromAxisAngle(axis, ang) {
  const s = Math.sin(ang / 2); return [axis[0] * s, axis[1] * s, axis[2] * s, Math.cos(ang / 2)]
}
export function qSlerp(a, b, t) {
  let d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3]
  if (d < 0) { b = [-b[0], -b[1], -b[2], -b[3]]; d = -d }
  if (d > 0.9995) return qNorm(a.map((x, i) => x + (b[i] - x) * t))
  const th = Math.acos(d), s = Math.sin(th)
  const wa = Math.sin((1 - t) * th) / s, wb = Math.sin(t * th) / s
  return a.map((x, i) => x * wa + b[i] * wb)
}
export function qRotate(q, v) {
  const p = qMul(qMul(q, [v[0], v[1], v[2], 0]), qInv(q)); return [p[0], p[1], p[2]]
}
export const qAngle = (a, b) => { const v = qToVec(qMul(qInv(a), b)); return Math.hypot(...v) }
export const add = (a, b) => a.map((x, i) => x + b[i])
export const sub = (a, b) => a.map((x, i) => x - b[i])
export const scale = (a, s) => a.map((x) => x * s)
export const dot = (a, b) => a.reduce((s, x, i) => s + x * b[i], 0)
export const len = (a) => Math.hypot(...a)
export const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
export const normalize = (a) => { const l = len(a) || 1; return a.map((x) => x / l) }
