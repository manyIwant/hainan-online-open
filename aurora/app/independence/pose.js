import { Vector3 as V, Quaternion, MathUtils } from 'three'
const up = new V(0, 1, 0),
  right = new V(1, 0, 0),
  q = () => new Quaternion()
const pitch = (x) => q().setFromAxisAngle(right, x)
const vector = (a) => new V(...a)
const rest = pitch(Math.PI)
// Local +Y follows each limb in the exported bind pose. Solve elbow/knee in rig space.
function reach(first, last, tip, start, end, pole, length, lower) {
  const axis = end.clone().sub(start)
  const d = MathUtils.clamp(
    axis.length(),
    Math.abs(length - lower) + 0.001,
    length + lower - 0.001,
  )
  axis.normalize()
  const along = (length * length - lower * lower + d * d) / (2 * d)
  const bend = pole.addScaledVector(axis, -pole.dot(axis)).normalize()
  const upper = axis
    .clone()
    .multiplyScalar(along)
    .addScaledVector(bend, Math.sqrt(Math.max(0, length ** 2 - along ** 2)))
  const bottom = axis.multiplyScalar(d).sub(upper)
  const a = q()
    .setFromUnitVectors(up.clone().negate(), upper.normalize())
    .multiply(rest)
  const b = q()
    .setFromUnitVectors(up.clone().negate(), bottom.normalize())
    .multiply(rest)
  first.quaternion.copy(first.parent.quaternion).invert().multiply(a)
  last.quaternion.copy(a).invert().multiply(b)
  tip.quaternion.copy(b).invert().multiply(rest)
}
export class Actor {
  constructor(root) {
    this.root = root
    this.b = {}
    root.traverse((n) => {
      if (n.isBone) this.b[n.name] = n
    })
    this.stride = 0
  }
  pose(dt, time, speed, turn, car, amount = 0, guest = false, handle = 0) {
    const b = this.b,
      a = car.spec.anchors,
      seat = guest ? car.passenger : a.Seat
    const run = Math.abs(speed) > 2.3
    this.stride += dt * (Math.abs(speed) * (run ? 3 : 4.5) + Math.abs(turn) * 4)
    const moving =
      Math.min(1, Math.abs(speed) + Math.abs(turn) * 0.5) * (1 - amount)
    const lift =
      moving * Math.abs(Math.sin(this.stride)) * (run ? 0.074 : 0.031)
    const lean = guest
      ? -0.07
      : car.key === 'cycle'
        ? 0.48
        : car.key === 'scooter'
          ? 0.31
          : a.GripL || a.grips0
            ? 0.13
            : -0.08
    b.Pelvis.position.y = 0.94 + lift
    b.Chest.rotation.x = -(
      lean * amount +
      (1 - amount) * (run ? 0.2 * moving : 0.02 * Math.sin(time * 2))
    )
    b.Head.rotation.set(
      -b.Chest.rotation.x * 0.72,
      0.09 * Math.sin(time * 0.9) + turn * 0.2,
      0,
    )
    for (const [s, sig] of [
      ['L', -1],
      ['R', 1],
    ]) {
      const phase = this.stride + (sig < 0 ? Math.PI : 0)
      const stride = Math.cos(phase) * moving
      const step = Math.max(0, Math.sin(phase)) * moving
      const hip = b['Thigh' + s].position.clone().add(b.Pelvis.position)
      const shoulder = b['Arm' + s].position
        .clone()
        .applyQuaternion(b.Chest.quaternion)
        .add(b.Chest.position)
        .add(b.Pelvis.position)
      const foot = new V(
        sig * 0.11,
        0.093 + step * (run ? 0.33 : 0.13),
        stride * (run ? 0.37 : 0.26),
      )
      const hand = shoulder
        .clone()
        .add(
          new V(
            sig * 0.046,
            -0.55 + 0.13 * Math.abs(stride),
            -stride * (run ? 0.4 : 0.28) - 0.06,
          ),
        )
      const relative = (p) =>
        vector(p)
          .sub(vector(seat))
          .add(new V(0, 0.865, 0))
      const choose = (stem) =>
        [a[stem + '0'], a[stem + '1']].find((v) => v && sig * v[0] > 0)
      if (amount > 0) {
        let ankle = guest
          ? null
          : a['Foot' + s] || [a.ankles0, a.ankles1][sig > 0 ? 1 : 0]
        let target = ankle ? relative(ankle) : new V(sig * 0.16, 0.44, -0.38)
        if (guest)
          target = relative([seat[0] + sig * 0.135, 0.48, seat[2] - 0.465])
        if (!guest && car.key === 'scooter')
          target = relative([sig * 0.155, 0.355, -0.2])
        if (!guest && car.key === 'cycle')
          target = relative(car.pedals[s].position.toArray()).add(
            new V(0, 0.08, 0.046),
          )
        foot.lerp(target, amount)
        let grip = a['Grip' + s] || choose('grips')
        let reachTo = new V(sig * 0.19, 0.99, -0.29)
        if (!guest && grip) {
          const fork = vector(car.spec.pivots.Fork)
          reachTo = relative(
            vector(grip)
              .sub(fork)
              .applyAxisAngle(up, car.steer)
              .add(fork)
              .toArray(),
          )
        } else if (!guest && (a.Helm || a.wheel)) {
          reachTo = relative(a.Helm || a.wheel).add(
            new V(sig * car.spec.wheelRadius, 0, 0).applyAxisAngle(
              new V(0, 0, 1),
              -car.steer * 2,
            ),
          )
        }
        hand.lerp(reachTo.add(new V(0, 0.045, 0.062)), amount)
      }
      if (s === 'L' && handle) hand.lerp(new V(-0.48, 1.08, -0.24), handle)
      reach(
        b['Thigh' + s],
        b['Shin' + s],
        b['Foot' + s],
        hip,
        foot,
        new V(sig * 0.15, 0, -1),
        0.435,
        0.42,
      )
      reach(
        b['Arm' + s],
        b['Elbow' + s],
        b['Hand' + s],
        shoulder,
        hand,
        new V(sig * 0.43, -1, 0.45),
        0.301,
        0.259,
      )
      b['Hand' + s].quaternion.slerp(q(), 0.78)
    }
  }
}
