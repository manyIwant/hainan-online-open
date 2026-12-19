// Per-bone inertialization: when the source animation changes, the difference between the old
// and new pose (and velocity) is stored as an offset that decays to zero with a critically damped
// spring. No cross-fade, no double pose evaluation, no ghosting. Root offsets decay the same way.
import { qMul, qInv, qToVec, vecToQ, sub } from './quat.js'
import { decaySpring } from './spring.js'
export class Inertializer {
  constructor(boneCount, halflife = 0.12) {
    this.n = boneCount; this.halflife = halflife
    this.rotOff = Array.from({ length: boneCount }, () => [0, 0, 0])
    this.rotVel = Array.from({ length: boneCount }, () => [0, 0, 0])
    this.posOff = [0, 0, 0]; this.posVel = [0, 0, 0]
  }
  // srcRot/dstRot: arrays of quaternions; srcAng/dstAng: angular velocities (rad/s, rotation vectors)
  transition(srcRot, srcAng, dstRot, dstAng, srcRootPos = null, dstRootPos = null, srcRootVel = null, dstRootVel = null) {
    for (let i = 0; i < this.n; i++) {
      // current visible pose = offset applied on top of the source; keep it continuous
      const vis = qMul(vecToQ(this.rotOff[i]), srcRot[i])
      this.rotOff[i] = qToVec(qMul(vis, qInv(dstRot[i])))
      this.rotVel[i] = this.rotVel[i].map((x, k) => x + (srcAng[i][k] - dstAng[i][k]))
    }
    if (srcRootPos && dstRootPos) {
      this.posOff = this.posOff.map((x, k) => x + srcRootPos[k] - dstRootPos[k])
      this.posVel = this.posVel.map((x, k) => x + (srcRootVel?.[k] ?? 0) - (dstRootVel?.[k] ?? 0))
    }
  }
  // returns the displayed pose for the current target animation pose
  update(dt, rot, out = []) {
    for (let i = 0; i < this.n; i++) {
      for (let k = 0; k < 3; k++) {
        const [x, v] = decaySpring(this.rotOff[i][k], this.rotVel[i][k], this.halflife, dt)
        this.rotOff[i][k] = x; this.rotVel[i][k] = v
      }
      out[i] = qMul(vecToQ(this.rotOff[i]), rot[i])
    }
    for (let k = 0; k < 3; k++) {
      const [x, v] = decaySpring(this.posOff[k], this.posVel[k], this.halflife, dt)
      this.posOff[k] = x; this.posVel[k] = v
    }
    return out
  }
  get magnitude() { return Math.max(...this.rotOff.map((v) => Math.hypot(...v))) }
}
