// Chen V5, using only the model, motion solver and GLTFLoader already shipped
// in the city. The explorer retains input, collision, transitions and cameras.
const options = new URLSearchParams(location.search)
const enabled = options.get('human') !== '0'
const state = {status: enabled ? 'waiting' : 'off', visible: false, pose: 'host', frames: 0}
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v))
let hero, attempts = 0, retryAt = 0

function finish(mesh) {
  mesh.castShadow = mesh.receiveShadow = true
  // One character. Skip stale bind-pose bounds in tight stairwells.
  mesh.frustumCulled = false
  const m = mesh.material
  const colors = mesh.geometry.getAttribute('color')
  if (!colors) return
  // Keep the sewn frond pattern, shading and warm skin. Tint in linear space.
  const tint = m.name.startsWith('Shirt') ? [0.113, 0.238, 0.19]
    : m.name.startsWith('Work trousers') ? [0.051, 0.052, 0.066]
    : m.name.startsWith('Shoe canvas') ? [0.79, 0.70, 0.55]
    : m.name.startsWith('Seam') ? [0.82, 0.73, 0.56] : null
  if (!tint) return
  const luminance = i => colors.getX(i)*.213 + colors.getY(i)*.715 + colors.getZ(i)*.072
  let mean = 0
  for (let i = 0; i < colors.count; i++) mean += luminance(i)
  mean = Math.max(.001, mean / colors.count)
  for (let i = 0; i < colors.count; i++) {
    const shade = clamp(luminance(i) / mean, .5, 1.2)
    colors.setXYZ(i, tint[0]*shade, tint[1]*shade, tint[2]*shade)
  }
  colors.needsUpdate = true
}

async function load() {
  state.status = 'loading'
  attempts++
  const [{GLTFLoader}, {rig}, {default: seats}] = await Promise.all([
    import('../../assets/GLTFLoader-6nDolQch.js'),
    import('../../native/actors.js'),
    import('../../native/seats.js')
  ])
  const url = new URL('../../native/v5.glb', import.meta.url)
  const {scene} = await new GLTFLoader().loadAsync(url.href)
  let triangles = 0
  const details = []
  scene.traverse(o => {
    if (!o.isMesh) return
    if (!o.isSkinnedMesh || o.skeleton.bones.length !== 54) throw Error('Chen skin')
    triangles += (o.geometry.index?.count ?? o.geometry.attributes.position.count) / 3
    finish(o)
    if (/^(Eyeball|Seam|Metal)/.test(o.material.name)) details.push(o)
  })
  if (triangles !== 50978) throw Error('Chen topology')
  scene.name = 'Hainan.Chen.V5'
  scene.rotation.y = Math.PI
  scene.visible = false
  const actor = rig(scene)
  // The pose solver locks feet in world space. The visible scene stays in the
  // avatar's local space so camera occlusion and boarding follow the host.
  const root = actor.root = new scene.constructor()
  root.userData.locomotion = {vy: 0, landing: 0}
  hero = {actor, scene, seats, details, masks: new Map(), target: scene.position.clone(),
    group: null, player: null, time: 0, seat: 0, last: null, yaw: null, far: false}
  const hit = {y: 0}
  actor.floor = p => {
    const y = hero.player.groundAt?.(p.x, p.z, root.position.y)
    hit.y = Number.isFinite(y) && Math.abs(y-root.position.y) < .36 ? y : root.position.y
    return hit
  }
  Object.assign(state, {status: 'ready', triangles, joints: 54, model: 'native/v5.glb'})
}

function restore(h) {
  h.scene.visible = false
  for (const [mesh, mask] of h.masks) if (!mesh.layers.mask) mesh.layers.mask = mask
  h.masks.clear()
  h.last = h.yaw = null
  state.visible = false
  state.pose = 'host'
}

function show(h) {
  // Suppress only the original skin. Never change group visibility, camera,
  // hand input or the host's player position. Recheck on wardrobe rebuild.
  if (!h.scene.visible || state.frames % 30 === 0) {
    for (const child of h.group.children) if (child !== h.scene) child.traverse(o => {
      if (o.isMesh && o.layers.mask) {
        h.masks.set(o, o.layers.mask)
        o.layers.disableAll()
      }
    })
  }
  h.scene.visible = state.visible = true
}

function pose(h, {explore: ex, camera, dt}) {
  const player = ex.player, group = player.avatar.group
  if (h.group !== group) {
    restore(h)
    group.add(h.scene)
    h.group = group
    h.player = player
  }
  const ride = !!ex.scooter?.riding
  const slot = globalThis.__ivMotor?.[ride ? 'bike' : 'car']
  const motor = slot && slot.model === (ride ? ex.scooter : ex.car)?.model ? slot : null
  const car = ex.driving && !!ex.car && (ex.car === ex.miniEV || !!motor)
  const seated = ride || car
  if (!group.visible || ex.firstPersonView || player.swimming || player.down ||
      player.isCrouched || (ex.driving && !car) || (ex.aboard && !seated) ||
      ex.showcase?.active || (!seated && player.avatar.animator?.action)) {
    if (h.scene.visible) restore(h)
    return
  }
  const {scene, actor, seats, target} = h
  const step = ex.simulationPaused ? 0 : clamp(dt || 0, 0, .1)
  const {x,y,z} = player.position
  const yaw = group.rotation.y
  const delta = yaw - (h.yaw ?? yaw)
  const turn = step ? clamp(Math.atan2(Math.sin(delta), Math.cos(delta))/(step*3), -1, 1) : 0
  const distance = h.last ? Math.hypot(x-h.last.x, z-h.last.z) : 0
  const speed = step && distance < 1.5 && !seated ? Math.min(7, distance/step) : 0
  h.time += step
  h.yaw = yaw
  h.last = seated ? null : (h.last ?? player.position.clone()).copy(player.position)
  actor.root.position.set(x,y,z)
  actor.root.rotation.y = yaw + Math.PI
  const motion = actor.root.userData.locomotion
  motion.vy = player.verticalVelocity || 0
  motion.landing = actor.air && player.grounded && !seated ? 1 : motion.landing*Math.exp(-step*12)
  actor.air = player.grounded === false && !seated

  const key = ride ? (motor?.id?.startsWith('m01') ? 'ebike' : 'scooter')
    : motor?.id?.startsWith('m03') ? 'rickshaw' : 'micro'
  const base = seats[key]
  const spec = motor?.anchors?.Seat && seated ? {...base, anchors: {...base.anchors, ...motor.anchors}} : base
  const steer = ride ? ex.scooter.steerAngle : ex.car?.model?.wheels?.[0]?.steer?.rotation.y
  h.seat += ((seated ? 1 : 0) - h.seat)*(1-Math.exp(-15*step))
  if (h.seat < .002) h.seat = 0
  if (seated) {
    const anchor = motor?.scene?.getObjectByName('A_Seat')
    if (anchor) anchor.getWorldPosition(target)
    else (motor?.scene ?? (ride ? ex.scooter : ex.car).group).localToWorld(target.fromArray(spec.anchors.Seat))
    group.worldToLocal(target)
    target.y -= .867
  } else target.set(0,0,0)
  scene.position.lerp(target, Math.min(1,step*16))
  actor.pose(step, h.time, speed, turn, {key, spec, steer: steer || 0}, h.seat)
  if (!Number.isFinite(actor.b.Head.quaternion.w)) throw Error('Chen pose')
  const far = camera?.position.distanceToSquared(player.position) > (h.far ? 144 : 225)
  if (h.far !== far) {
    h.far = far
    for (const part of h.details) part.visible = !far
  }
  state.frames++
  state.pose = seated ? key : actor.air ? 'air' : actor.gait > 3.3 ? 'run'
    : actor.gait > .1 ? 'walk' : Math.abs(turn) > .08 ? 'turn' : 'idle'
  state.vehicle = seated ? motor?.id ?? null : null
  state.speed = speed
  state.lod = +far
  show(h)
}

function fail(e) {
  if (hero) {
    restore(hero)
    hero.scene.removeFromParent()
  }
  state.status = !hero && attempts < 3 ? 'retry' : 'fallback'
  state.error = String(e)
  retryAt = performance.now()+3000*attempts
  console.warn('[HUMAN] 保留原角色', e)
}

function frame(ctx) {
  if (!enabled || state.status === 'fallback' || !ctx.explore?.player?.avatar?.group) return
  if (!hero) {
    if (state.status !== 'loading' && performance.now() >= retryAt) load().catch(fail)
    return
  }
  try { pose(hero,ctx) } catch (e) { fail(e) }
}

globalThis.__ivHuman = {frame,state}
