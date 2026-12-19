import * as T from 'three'
import R from './node_modules/@dimforge/rapier3d-compat/dist/rapier.mjs'
import { IVehicleController } from '../../engine/interfaces/contracts.js'
import { load, release } from './library.js'
export const initPhysics = () => R.init()
const Y = new T.Vector3(0, 1, 0),
  X = new T.Vector3(1, 0, 0)
const vec = (a) => new T.Vector3(...a)
export const yaw = Math.atan2(-334.51, 64.95)
export const street = (distance, lateral = 0) =>
  new T.Vector3(lateral, 0, -distance)
    .applyAxisAngle(Y, yaw)
    .add(new T.Vector3(-351, 0, 22.85))
export class Driver extends IVehicleController {
  constructor(scene, ground, library) {
    super()
    Object.assign(this, { scene, ground, library })
    this.world = new R.World({ x: 0, y: 0, z: 0 })
    this.world.timestep = 1 / 60
    this.obstacles = new Map()
  }
  async select(id) {
    const spec = this.library[id],
      root = await load(spec)
    if (this.root) {
      this.exitVehicle()
      this.world.removeRigidBody(this.body)
      release(this.root)
    }
    this.registerVehicle(id, spec)
    this.enterVehicle(id)
    this.key = id.slice(6)
    this.spec = spec
    this.root = root
    this.scene.add(root)
    this.parts = {}
    for (const k in spec.pivots) this.parts[k] = root.getObjectByName(k)
    this.pedals = { L: this.parts.Pedal1, R: this.parts.Pedal0 }
    this.passenger = Object.entries(spec.anchors).find(([k]) =>
      k.startsWith('Passenger'),
    )?.[1]
    this.lamps = []
    root.traverse((n) => {
      if (
        n.isMesh &&
        ['Head', 'Brake'].includes(n.material.name) &&
        !this.lamps.includes(n.material)
      )
        this.lamps.push(n.material)
    })
    const beam = new T.SpotLight(0xffefd1, 0, 32, 0.52, 0.48)
    beam.position.set(0, 0.87, spec.bounds[0][2] - 0.05)
    beam.target.position.set(0, 0, -11)
    root.add(beam, beam.target)
    this.beam = beam
    const p = spec.pivots
    this.base = (p.Wheel2 || p.Wheel1)[2] - p.Wheel0[2]
    this.body = this.world.createRigidBody(
      R.RigidBodyDesc.dynamic()
        .enabledTranslations(true, false, true)
        .enabledRotations(false, false, false)
        .setCcdEnabled(true),
    )
    const { circlesXZ, massKg } = spec.collision
    for (const [x, z, r] of circlesXZ) {
      this.world.createCollider(
        R.ColliderDesc.cylinder(0.5, r)
          .setTranslation(x, 0, z)
          .setMass((massKg || 190) / circlesXZ.length),
        this.body,
      )
    }
    this.reset()
  }
  reset() {
    this.speed = this.steer = this.distance = this.clock = this.door = 0
    this.lights = false
    this.heading = yaw
    this.root.position.copy(street(0))
    this.root.rotation.y = yaw
    this.body.setTranslation({ ...street(0) }, true)
    this.body.setRotation(this.root.quaternion, true)
    this.align()
  }
  align() {
    const p = this.root.position
    this.groundAt(p)
  }
  traffic(instances) {
    const live = new Set()
    for (const v of instances.values()) {
      if (
        !v.assetId.startsWith('fleet_') ||
        Math.hypot(v.x - this.root.position.x, v.z - this.root.position.z) > 25
      )
        continue
      live.add(v.id)
      if (!this.obstacles.has(v.id)) {
        const [lo, hi] = this.library[v.assetId].bounds
        const proxy = this.world.createRigidBody(
          R.RigidBodyDesc.kinematicPositionBased().setTranslation(v.x, 0, v.z),
        )
        this.world.createCollider(
          R.ColliderDesc.cuboid(
            (hi[0] - lo[0]) * 0.46,
            0.5,
            (hi[2] - lo[2]) * 0.47,
          ),
          proxy,
        )
        this.obstacles.set(v.id, proxy)
      }
      const rigid = this.obstacles.get(v.id)
      rigid.setTranslation({ x: v.x, y: 0, z: v.z }, true)
      rigid.setRotation(new T.Quaternion().setFromAxisAngle(Y, v.yaw), true)
    }
    for (const [id, b] of this.obstacles)
      if (!live.has(id)) {
        this.world.removeRigidBody(b)
        this.obstacles.delete(id)
      }
  }
  step(input) {
    const dt = this.world.timestep
    const max = this.key === 'cycle' ? 6 : 16
    const decel = input.stop ? 12 : input.drive ? 0.16 : 1.5
    const s = this.speed
    this.speed = T.MathUtils.clamp(
      s +
        (input.stop ? 0 : input.drive * 4.4 * dt) -
        Math.sign(s) * Math.min(Math.abs(s), decel * dt),
      -4,
      max,
    )
    this.steer = T.MathUtils.damp(
      this.steer,
      (input.turn * 0.53) / (1 + 0.014 * s * s),
      9,
      dt,
    )
    const next =
      this.heading + (this.speed * Math.tan(this.steer) * dt) / this.base
    const forward = new T.Vector3(-Math.sin(next), 0, -Math.cos(next))
    this.body.setRotation(new T.Quaternion().setFromAxisAngle(Y, next), true)
    this.body.setLinvel(forward.multiplyScalar(this.speed), true)
    this.world.step()
    const p = this.body.translation()
    const blocked = this.spec.collision.circlesXZ.some(([x, z, r]) => {
      const point = new T.Vector3(x, 0, z).applyAxisAngle(Y, next).add(p)
      const c = this.ground.resolveCapsule(point, r)
      return c.collided || Math.hypot(c.x - point.x, c.z - point.z) > 0.01
    })
    if (blocked) {
      const { x, z } = this.root.position
      this.body.setTranslation({ x, y: 0, z }, true)
      this.speed = 0
      return
    }
    const travel =
      (p.x - this.root.position.x) * -Math.sin(next) +
      (p.z - this.root.position.z) * -Math.cos(next)
    this.distance += travel
    this.speed =
      Math.sign(this.speed) *
      Math.min(
        Math.abs(this.speed),
        Math.max(0, (travel * Math.sign(this.speed)) / dt),
      )
    this.root.position.set(p.x, 0, p.z)
    this.root.rotation.y = this.heading = next
    this.align()
  }
  update(dt, input) {
    this.clock += dt
    while (this.clock >= 1 / 60) {
      this.step(input)
      this.clock -= 1 / 60
    }
    const p = this.parts,
      piv = this.spec.pivots
    for (const [k, n] of Object.entries(p)) {
      if (!n) continue
      if (k.startsWith('Wheel') || k === 'side_wheel') {
        const [x, r, z] = piv[k]
        n.rotation.order = 'YXZ'
        n.rotation.x = -this.distance / r
        if (z < 0)
          n.rotation.y = Math.atan(
            Math.tan(this.steer) / (1 + (x * Math.tan(this.steer)) / this.base),
          )
      }
      if (k === 'Fork') n.rotation.y = this.steer
      if (k === 'Helm') n.rotation.z = -this.steer * 2
      if (/^(DoorL|DriverA|Front)/.test(k))
        n.rotation.y =
          this.door *
          (k === 'DoorL' || k === 'DriverA' || k.endsWith('B') ? -1 : 1) *
          1.05
      if (k === 'ShuttleDoor0') {
        n.position.z = piv[k][2] + this.door * (k.endsWith('0') ? -0.58 : 0.58)
        n.position.x = piv[k][0] + this.door * 0.09
      }
    }
    if (p.Crank) {
      p.Crank.rotation.x = -this.distance / 0.82
      for (const k of ['Pedal0', 'Pedal1'])
        p[k].position.copy(
          vec(piv[k])
            .sub(p.Crank.position)
            .applyAxisAngle(X, p.Crank.rotation.x)
            .add(p.Crank.position),
        )
    }
    this.beam.intensity = this.lights ? 46 : 0
    for (const m of this.lamps) {
      m.emissive.setHex(m.name === 'Head' ? 0xffe9b8 : 0xff1805)
      m.emissiveIntensity =
        m.name === 'Head'
          ? this.lights
            ? 2
            : 0
          : input.stop
            ? 1.7
            : this.lights
              ? 0.48
              : 0
    }
  }
}
