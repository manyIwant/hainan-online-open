// Two-bone analytic IK and ground adaptation for legs and arms.
import { sub, add, scale, len, normalize, dot, cross } from './quat.js'
// returns joint (knee/elbow) position for a chain root->joint->tip reaching target with pole hint
export function twoBone(root, target, l1, l2, pole) {
  let d = sub(target, root); let dist = len(d)
  dist = Math.min(Math.max(dist, Math.abs(l1 - l2) + 1e-4), l1 + l2 - 1e-4)
  const dir = normalize(d)
  const a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
  const h = Math.sqrt(Math.max(0, l1 * l1 - a * a))
  let p = sub(pole, scale(dir, dot(pole, dir)))
  if (len(p) < 1e-6) p = [0, 0, -1]
  p = normalize(p)
  const joint = add(add(root, scale(dir, a)), scale(p, h))
  const tip = add(root, scale(dir, dist))
  return { joint, tip, reached: Math.abs(len(d) - dist) < 1e-3 }
}
// pelvis drop so that both feet can reach their ground targets
export function pelvisOffset(hips, feetTargets, legLength) {
  let drop = 0
  for (let i = 0; i < hips.length; i++) {
    const d = len(sub(feetTargets[i], hips[i]))
    if (d > legLength) drop = Math.max(drop, d - legLength)
  }
  return -drop
}
// foot pitch/roll from ground normal (character local, +Y up, -Z forward)
export function footAlign(normal) {
  const n = normalize(normal)
  return { pitch: Math.atan2(-n[2], n[1]), roll: Math.atan2(n[0], n[1]) }
}
