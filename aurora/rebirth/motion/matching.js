// Compact motion matching. The database is built offline from cleaned mocap clips
// (one feature row per frame); at runtime the controller searches it every few frames
// and hands the chosen frame to the inertializer.
// Feature layout (all in the character's local ground frame, metres / m/s):
//   [0..5]   future trajectory positions x,z at +0.33, +0.67, +1.0 s
//   [6..11]  future facing directions x,z at the same times
//   [12..17] left/right foot positions (x,y,z each)
//   [18..23] left/right foot velocities
//   [24..26] hip velocity
export const FEATURE_SIZE = 27
export const GROUPS = [
  { name: 'trajectoryPos', from: 0, to: 6, weight: 1.0 },
  { name: 'trajectoryDir', from: 6, to: 12, weight: 1.5 },
  { name: 'footPos', from: 12, to: 18, weight: 0.75 },
  { name: 'footVel', from: 18, to: 24, weight: 1.0 },
  { name: 'hipVel', from: 24, to: 27, weight: 1.0 },
]
export class MotionDatabase {
  // features: Float32Array(frames * FEATURE_SIZE); ranges: [{clip, start, end}] (end exclusive)
  constructor(features, ranges, fps = 30) {
    this.raw = features; this.ranges = ranges; this.fps = fps
    this.frames = features.length / FEATURE_SIZE
    this.mean = new Float32Array(FEATURE_SIZE); this.scale = new Float32Array(FEATURE_SIZE)
    this.normalize()
  }
  normalize() {
    const n = this.frames, D = FEATURE_SIZE, f = this.raw
    for (let d = 0; d < D; d++) { let s = 0; for (let i = 0; i < n; i++) s += f[i * D + d]; this.mean[d] = s / n }
    // one standard deviation per group, so each group's weight means what it says
    for (const g of GROUPS) {
      let s = 0, c = 0
      for (let i = 0; i < n; i++) for (let d = g.from; d < g.to; d++) { const x = f[i * D + d] - this.mean[d]; s += x * x; c++ }
      const std = Math.sqrt(s / Math.max(1, c)) || 1
      for (let d = g.from; d < g.to; d++) this.scale[d] = g.weight / std
    }
    this.norm = new Float32Array(n * D)
    for (let i = 0; i < n; i++) for (let d = 0; d < D; d++) this.norm[i * D + d] = (f[i * D + d] - this.mean[d]) * this.scale[d]
    // frames too close to a clip end cannot be jumped to (need 1 s of future)
    this.valid = new Uint8Array(n)
    for (const r of this.ranges) for (let i = r.start; i < r.end - Math.ceil(this.fps); i++) this.valid[i] = 1
  }
  clipOf(frame) { return this.ranges.find((r) => frame >= r.start && frame < r.end) }
  // brute-force nearest neighbour; returns {frame, cost}
  search(query, current = -1, currentBias = 0.05) {
    const D = FEATURE_SIZE, q = new Float32Array(D)
    for (let d = 0; d < D; d++) q[d] = (query[d] - this.mean[d]) * this.scale[d]
    let best = -1, bestCost = Infinity
    const N = this.norm
    for (let i = 0; i < this.frames; i++) {
      if (!this.valid[i]) continue
      let c = 0, o = i * D
      for (let d = 0; d < D; d++) { const x = N[o + d] - q[d]; c += x * x; if (c >= bestCost) break }
      if (i === current) c -= currentBias
      if (c < bestCost) { bestCost = c; best = i }
    }
    return { frame: best, cost: bestCost }
  }
}
// The controller decides when to search: on a fixed interval, or at once when the player's
// intent changes sharply (stop, start, reversal). Keeps playing the current clip otherwise.
export class MatchingController {
  constructor(db, { interval = 0.1, forceAngle = 0.6 } = {}) {
    this.db = db; this.interval = interval; this.forceAngle = forceAngle
    this.frame = db.ranges[0].start; this.t = 0; this.timer = 0; this.lastGoal = [0, 0]
    this.onJump = null
  }
  step(dt, query, goalVel) {
    this.t += dt * this.db.fps
    while (this.t >= 1) { this.t -= 1; this.frame++ }
    const r = this.db.clipOf(this.frame)
    const end = !r || this.frame >= r.end - 1
    const a = Math.atan2(goalVel[1], goalVel[0]) - Math.atan2(this.lastGoal[1], this.lastGoal[0])
    const sharp = (Math.hypot(...goalVel) > 0.3) !== (Math.hypot(...this.lastGoal) > 0.3) || Math.abs(Math.atan2(Math.sin(a), Math.cos(a))) > this.forceAngle
    this.timer -= dt
    if (this.timer <= 0 || end || sharp) {
      this.timer = this.interval; this.lastGoal = goalVel.slice()
      const res = this.db.search(query, end ? -1 : this.frame)
      if (res.frame >= 0 && res.frame !== this.frame && Math.abs(res.frame - this.frame) > 2) {
        const from = this.frame; this.frame = res.frame; this.t = 0
        this.onJump?.(from, res.frame, res.cost)
      }
    }
    return this.frame
  }
}
